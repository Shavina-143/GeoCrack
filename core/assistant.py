"""core/assistant.py — the GeoCrack assistant (owner: Haritha).

Two assistants, each answering only its own kind of question:

    ask("resident", question, lang, context, history)   R1-R10: my area, my reports, roads, rain, ...
    ask("officer",  question, lang, context, history)   G1-G10: what needs action, summaries, NBRI, ...

How it works: a Google ADK agent (Agent Development Kit) with Gemini; if ADK is not installed it
falls back to plain Gemini function calling - same tools, same rules. Gemini can only answer from the small read-only
functions below (our own reports, the NBRI bulletin, Open-Meteo rain, road hazards), so it
cannot invent facts. It can never confirm, dismiss or send anything: those stay buttons.
It never tells anyone they are safe.

context
    resident: {"user": users.py record or None, "lat", "lng", "gn": geo.find_gn(...) dict}
    officer:  {"officer_name", "officer_gn": GN name or "__all__"}
history: [{"role": "user"|"model", "text": "..."}] (earlier turns of this chat)

Try it:  python -m core.assistant officer "What needs my attention now?"
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import datetime

from google.genai import types

from core import ai

LANGUAGE_NAMES = {"si": "Sinhala", "ta": "Tamil", "en": "English"}

RESIDENT_QUESTIONS = [
    ("R1", "What is the warning level in my area right now?"),
    ("R2", "What should I do now?"),
    ("R3", "What happened to my report? Has the GN seen it?"),
    ("R4", "When do I need to send a new photo?"),
    ("R5", "Are there road blocks near me?"),
    ("R6", "How much rain has fallen here, and how much is expected?"),
    ("R7", "Where is the safe place for my area?"),
    ("R8", "What warning signs should I look out for?"),
    ("R9", "How do I take a good photo of a crack?"),
    ("R10", "Who do I call in an emergency?"),
]

OFFICER_QUESTIONS = [
    ("G1", "What needs my attention right now?"),
    ("G2", "Summarise today's reports for my division"),
    ("G3", "Which spots are overdue for a new photo?"),
    ("G4", "Which Level 3 and Level 2 reports have not been visited yet?"),
    ("G5", "What does the latest NBRI bulletin say?"),
    ("G6", "Which spots expect heavy rain in the next 24 hours?"),
    ("G7", "Which roads are blocked, and since when?"),
    ("G8", "Has a spot got worse over time?"),
    ("G9", "If I confirm the open alert, how many households get it, and in which languages?"),
    ("G10", "Draft a short note to the DS office about today's situation"),
]

LEVEL_NAMES = {"red": "Level 3 - Evacuate now", "amber": "Level 2 - Be ready",
               "yellow": "Level 1 - Watch", "green": "No warning signs (keep watching)"}

WARNING_SIGNS = (
    "NBRI warning signs of a possible landslide: new cracks in the ground or in walls and floors; "
    "cracks that get wider; trees, posts, fences or walls that start to lean; new springs or water "
    "coming out of the ground; spring or well water turning muddy; springs or wells that suddenly "
    "dry up; the slope bulging or slumping; small falls of rocks or soil; doors and windows that "
    "suddenly stick; unusual sounds from the ground. After heavy rain, watch for these and report them."
)

PHOTO_TIPS = (
    "Only take photos where it is safe. Never go near a slope that is moving, and never go back to a "
    "place you were told to leave (Level 3). Take the photo in daylight, close enough that the crack "
    "fills most of the picture. A coin next to the crack "
    "(only if it can be reached safely) helps show how wide it is. For a follow-up photo, stand in the same place and use the same angle."
)

RULES = (
    "Rules you must follow:\n"
    "- Answer ONLY from the tool results. Call the tools you need; never guess numbers, places or times.\n"
    "- NEVER say a place or person is safe, even if asked. The lowest result is 'no warning signs seen - keep "
    "watching'. If someone is in danger, tell them to move to a safe place and call 117.\n"
    "- A report that no officer has checked is NOT a warning. Never give its level or tell people to leave because of it; "
    "you may only say that a report near them is waiting for the officer.\n"
    "- If the person describes a landslide warning sign at their own place, tell them first to keep away from that slope "
    "and go to a safe place, then to report it with a photo and call 117 if they are in danger.\n"
    "- You cannot confirm, dismiss, send or change anything. Point people to the app's buttons instead.\n"
    "- If the question is not about landslides, warning signs, reports, rain, roads or safety contacts, "
    "say politely that you can only help with landslide reporting.\n"
    "- Keep answers short: 1-5 sentences or a short list. Plain words.\n"
    "- Write level names exactly as: Level 3 - Evacuate now, Level 2 - Be ready, Level 1 - Watch, "
    "No warning signs (translated into the reply language).\n"
)


# ---------- shared helpers ----------

def _short(r: dict) -> dict:
    return {"place": r.get("place"), "gn": r.get("gn"), "level": LEVEL_NAMES.get(r.get("level"), r.get("level")),
            "status": r.get("status", "new"), "taken_at": r.get("taken_at"),
            "rain_24h_mm": (r.get("rain") or {}).get("rain_24h"),
            "crack_change": (r.get("crack") or {}).get("change"),
            "signs": [s.get("type") for s in (r.get("signs") or {}).get("signs", [])],
            "follow_up_due_at": r.get("follow_up_due_at"), "gn_alert_id": r.get("gn_alert_id")}


def _bulletin_rows(district: str = "", ds: str = "") -> dict:
    from core.nbro_feed import bulletin_status, nbro_level
    b = bulletin_status()
    if not b.get("available"):
        return {"bulletin": "No NBRI bulletin has been loaded into GeoCrack."}
    out = {"message_id": b.get("message_id"), "valid": b.get("valid"),
           "valid_from": b.get("valid_from"), "valid_to": b.get("valid_to")}
    if ds or district:
        lvl = nbro_level(district, ds) if b.get("valid") else 0
        out["level_for_this_area"] = {3: LEVEL_NAMES["red"], 2: LEVEL_NAMES["amber"],
                                      1: LEVEL_NAMES["yellow"]}.get(lvl, "No NBRI warning")
    out["all_levels"] = [{"district": r.get("district"), "level": r.get("level"), "ds": r.get("ds")}
                         for r in b.get("levels", [])]
    return out


# ---------- resident tools ----------

def _resident_tools(ctx: dict) -> list:
    from core.storage import load_reports
    user = ctx.get("user") or {}
    gn = ctx.get("gn") or {}
    lat, lng = ctx.get("lat"), ctx.get("lng")

    def area_status() -> dict:
        """Warning level for the place the resident chose: the official NBRI level for its DS division,
        the latest report near it that a GN officer has checked, how many reports still wait for the officer,
        and rain in the last 24 hours."""
        from core.alerts import list_alerts
        from core.geo import distance_km
        from core.rainfall import get_rainfall
        near = [r for r in load_reports() if r.get("lat") is not None and lat is not None
                and distance_km(lat, lng, r["lat"], r["lng"]) <= 1.0]
        near.sort(key=lambda r: r.get("taken_at", ""))
        decided = {a["id"]: a.get("status") for a in list_alerts()}
        over = ("dismissed", "closed", "fixed")
        near = [r for r in near if r.get("status") not in over and not r.get("dismissed")
                and r.get("verification_status") != "rejected" and decided.get(r.get("gn_alert_id")) != "dismissed"]
        checked = [r for r in near if r.get("status") in ("visited", "monitoring") or decided.get(r.get("gn_alert_id")) == "confirmed"]
        rain = get_rainfall(lat, lng) if lat is not None else {}
        return {"place": gn, "nbri": _bulletin_rows(gn.get("district", ""), gn.get("ds", "")),
                "latest_checked_report_within_1km": _short(checked[-1]) if checked else None,
                "reports_waiting_for_the_officer_within_1km": len(near) - len(checked),
                "rain_last_24h_mm": rain.get("rain_24h"), "rain_source": rain.get("source")}

    def advice_for_level(level: str) -> dict:
        """The fixed, checked advice for a level: red, amber, yellow or green."""
        from core.messages import resident_message
        return {"level": LEVEL_NAMES.get(level, level),
                "advice": resident_message(level, "en", gn.get("gn") or "your area")}

    def my_reports() -> dict:
        """The signed-in resident's own reports (newest first), with level, status, GN alert and next photo time."""
        from core.alerts import list_alerts
        mine = [r for r in load_reports() if user.get("id") and r.get("reported_by") == user.get("id")]
        mine.sort(key=lambda r: r.get("taken_at", ""), reverse=True)
        alerts = {a["id"]: a for a in list_alerts()}
        out = []
        for r in mine[:5]:
            item = _short(r)
            a = alerts.get(r.get("gn_alert_id"))
            if a:
                item["gn_alert_status"] = a.get("status")
                item["gn_decided_by"] = a.get("decided_by")
            out.append(item)
        return {"reports": out, "signed_in": bool(user)}

    def road_alerts(road: str = "") -> dict:
        """Road hazards checked by a GN officer within 30 km (optionally only on a road name such as 'A5')."""
        from core.hazards import hazards_near, public_hazards
        items = hazards_near(lat, lng, km=30) if lat is not None else public_hazards()
        if road:
            items = [h for h in items if road.lower() in (h.get("road") or "").lower()]
        return {"road_alerts": [{"type": h.get("hazard_type"), "road": h.get("road"), "blockage": h.get("blockage"),
                                 "status": h.get("status"), "gn": h.get("gn"), "distance_km": h.get("distance_km"),
                                 "updated_at": h.get("updated_at"), "note": h.get("gn_note")} for h in items[:8]]}

    def rain_here() -> dict:
        """Rain in the last 24 and 72 hours and the forecast for the next 24 hours at this place (Open-Meteo)."""
        from core.rainfall import get_forecast_24h, get_rainfall
        if lat is None:
            return {"error": "no place chosen"}
        rain = get_rainfall(lat, lng)
        return {"last_24h_mm": rain.get("rain_24h"), "last_72h_mm": rain.get("rain_72h"),
                "next_24h_forecast_mm": get_forecast_24h(lat, lng), "source": rain.get("source"),
                "nbri_thresholds_mm": {"Level 1": 75, "Level 2": 100, "Level 3": 150}}

    def safe_place() -> dict:
        """The safe place named by the GN officer in a confirmed alert for this GN division, if any."""
        from core.alerts import list_alerts
        mine = [a for a in list_alerts("confirmed") if a.get("gn_division") == gn.get("gn") and a.get("safe_place")]
        if mine:
            return {"safe_place": mine[0]["safe_place"], "named_by": mine[0].get("decided_by"),
                    "at": mine[0].get("updated_at")}
        return {"safe_place": None, "advice": "No safe place has been named for this GN division yet. "
                "Ask your Grama Niladhari, or call 117."}

    def emergency_contacts() -> dict:
        """Emergency phone numbers and a Google Maps link to the nearest hospitals."""
        from core.emergency import EMERGENCY_NUMBERS, hospitals_link
        return {"numbers": EMERGENCY_NUMBERS,
                "hospitals_map": hospitals_link(lat, lng) if lat is not None else None}

    def warning_signs_guide() -> str:
        """NBRI's list of landslide warning signs to look out for."""
        return WARNING_SIGNS

    def photo_tips() -> str:
        """How to take a useful photo of a crack, and a follow-up photo of the same crack."""
        return PHOTO_TIPS

    return [area_status, advice_for_level, my_reports, road_alerts, rain_here, safe_place,
            emergency_contacts, warning_signs_guide, photo_tips]


# ---------- officer tools ----------

def _officer_tools(ctx: dict) -> list:
    from core.storage import load_reports
    my_gn = ctx.get("officer_gn") or "__all__"

    def mine(item: dict) -> bool:
        if my_gn == "__all__":
            return True
        return (item.get("gn") or item.get("gn_division")) == my_gn

    def reports() -> list:
        return [r for r in load_reports() if mine(r)]

    def todo_now() -> dict:
        """Everything waiting for the GN: open Level 3 alerts, road hazards to check, overdue follow-up photos."""
        from core.alerts import list_alerts
        from core.followups import spots_needing_update
        from core.hazards import list_hazards
        alerts = [a for a in list_alerts("awaiting_gn") if mine(a)]
        roads = [h for h in list_hazards("reported") if mine(h)]
        overdue = spots_needing_update(reports())
        return {"open_level3_alerts": [{"place": a.get("place"), "created_at": a.get("created_at"),
                                        "reasons": a.get("reasons")} for a in alerts],
                "road_hazards_to_check": [{"type": h.get("hazard_type"), "road": h.get("road"),
                                           "blockage": h.get("blockage"), "reported_at": h.get("created_at")}
                                          for h in roads],
                "overdue_photos": overdue}

    def reports_today() -> dict:
        """All reports made today in the officer's division, newest first."""
        today = datetime.now().date().isoformat()
        rs = [_short(r) for r in reports() if (r.get("taken_at") or "").startswith(today)]
        return {"date": today, "count": len(rs), "reports": sorted(rs, key=lambda r: r["taken_at"] or "", reverse=True)}

    def overdue_photos() -> dict:
        """Spots whose follow-up photo is overdue (Level 3 after 12 h, Level 2 after 24 h)."""
        from core.followups import spots_needing_update
        return {"overdue": spots_needing_update(reports())}

    def not_visited(levels: str = "red,amber") -> dict:
        """Reports still marked 'new' (not visited). levels: comma list from red, amber, yellow, green."""
        want = {x.strip() for x in levels.split(",")}
        rs = [_short(r) for r in reports() if r.get("status", "new") == "new" and r.get("level") in want]
        return {"not_visited": rs}

    def nbri_bulletin(district: str = "", ds: str = "") -> dict:
        """The latest NBRI landslide early-warning bulletin loaded into GeoCrack, optionally for one DS division."""
        return _bulletin_rows(district, ds)

    def heavy_rain_forecast() -> dict:
        """Open spots in the division that expect 75 mm or more of rain in the next 24 hours."""
        from core.rainfall import rain_watch
        latest = {}
        for r in sorted(reports(), key=lambda r: r.get("taken_at", "")):
            if r.get("status", "new") not in ("closed", "fixed") and r.get("lat") is not None:
                latest[r.get("spot_id")] = r
        places = [{"place": r.get("place"), "lat": r["lat"], "lng": r["lng"], "level": r.get("level")}
                  for r in latest.values()]
        return {"heavy_rain": rain_watch(places), "checked_spots": len(places)}

    def blocked_roads() -> dict:
        """Road hazards in the division that are reported, verified or being cleared, with times."""
        from core.hazards import list_hazards
        return {"roads": [{"type": h.get("hazard_type"), "road": h.get("road"), "blockage": h.get("blockage"),
                           "status": h.get("status"), "reported_at": h.get("created_at"),
                           "updated_at": h.get("updated_at")}
                          for h in list_hazards() if mine(h) and h["status"] in ("reported", "verified", "clearing")]}

    def spot_history(place: str) -> dict:
        """All reports for one place (name or part of it), oldest first, to see whether it got worse."""
        rs = [r for r in reports() if place.lower() in (r.get("place") or "").lower()
              or place.lower() in (r.get("spot_id") or "").lower()]
        return {"history": [_short(r) for r in sorted(rs, key=lambda r: r.get("taken_at", ""))]}

    def alert_reach() -> dict:
        """For each open Level 3 alert: how many households would be warned, and in which languages."""
        from collections import Counter
        from core.alerts import list_alerts, residents_in
        out = []
        for a in list_alerts("awaiting_gn"):
            if not mine(a):
                continue
            people = residents_in(a.get("gn_division", ""))
            out.append({"place": a.get("place"), "households": len(people),
                        "languages": dict(Counter(LANGUAGE_NAMES.get(p.get("language"), p.get("language"))
                                                  for p in people))})
        return {"open_alerts": out}

    return [todo_now, reports_today, overdue_photos, not_visited, nbri_bulletin, heavy_rain_forecast,
            blocked_roads, spot_history, alert_reach]


# ---------- ask ----------

def _system(role: str, lang: str, ctx: dict) -> str:
    language = LANGUAGE_NAMES.get(lang, "English")
    today = datetime.now().strftime("%Y-%m-%d %H:%M")
    if role == "officer":
        who = (f"You are the GeoCrack assistant for a Grama Niladhari (GN) officer in Sri Lanka "
               f"({ctx.get('officer_name') or 'GN officer'}, division: "
               f"{'all divisions (demo)' if ctx.get('officer_gn') in (None, '', '__all__') else ctx['officer_gn']}). "
               f"Help them see what needs action, summarise reports, NBRI warnings, rain and roads. "
               f"When asked to draft a note, write a short factual note from tool data only and say it is a draft "
               f"they must check and send themselves.")
    else:
        gn = ctx.get("gn") or {}
        who = (f"You are the GeoCrack assistant for a resident in Sri Lanka. Their chosen place is "
               f"{gn.get('gn', '')}, {gn.get('ds', '')}, {gn.get('district', '')}. Help them understand the "
               f"warning level, their reports, roads, rain, safe places and emergency contacts.")
    try:
        from core.labels import tr
        levels = ", ".join(tr(k, lang) for k in ("level_red", "level_amber", "level_yellow", "level_green"))
    except Exception:
        levels = ""
    local = (f"\nIn {language}, write the level names exactly as: {levels}. Write place names in {language} "
             f"script when you know them. Do not leave English words in the reply except SMS, NBRI, GN, DS and numbers."
             if lang != "en" and levels else "")
    return f"{who}\nToday is {today}. Reply in {language} only.\n{RULES}{local}"


USE_ADK = os.getenv("BIMSANNA_USE_ADK", "1") == "1"
THINKING = os.getenv("GEMINI_CHAT_THINKING", "LOW")           # the answers come from the tools, so little thinking is enough
_login = None
CHAT_SLOW_S, CHAT_LIMIT_S = 7, 22       # no answer after 7 s: a second, faster model is asked too; after 22 s the app answers from its own data


def _model(name: str | None = None):
    """ADK makes a new Google client for every question. Sharing one sign-in saves it from signing in again each time."""
    global _login
    name = name or ai._active_model or ai.MODEL
    if not ai.USE_VERTEX:
        return name
    from google.adk.models.google_llm import Gemini
    if _login is None:
        import google.auth
        _login = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])[0]
    return Gemini(model=name, client_kwargs={"credentials": _login})


def warm_up() -> None:
    """Loads ADK and signs in before the first question (loading takes about half a minute on a small server)."""
    try:
        import google.adk.runners  # noqa: F401
        from google.auth.transport.requests import Request
        _model()
        if _login is not None and not _login.valid:
            _login.refresh(Request())
    except Exception as e:
        print(f"assistant warm-up: {type(e).__name__}: {e}", file=sys.stderr)


def _ask_adk(role: str, question: str, lang: str, ctx: dict, history: list[dict], model: str | None = None) -> str:
    """The same assistant as a Google ADK agent: Agent(model, instruction, tools) + InMemoryRunner."""
    from google.adk.agents import Agent
    from google.adk.runners import InMemoryRunner

    t0 = time.monotonic()
    tools = _officer_tools(ctx) if role == "officer" else _resident_tools(ctx)
    ai.spend("chat")
    agent = Agent(name=f"geocrack_{role}", model=_model(model), description="GeoCrack landslide assistant",
                  instruction=_system(role, lang, ctx), tools=tools,
                  generate_content_config=types.GenerateContentConfig(
                      thinking_config=types.ThinkingConfig(thinking_level=THINKING)) if THINKING else None)
    runner = InMemoryRunner(agent=agent, app_name="geocrack")
    user_id, session_id = "user", uuid.uuid4().hex
    import asyncio
    asyncio.run(runner.session_service.create_session(app_name="geocrack", user_id=user_id, session_id=session_id))
    earlier = "\n".join(f"{'User' if h['role'] == 'user' else 'Assistant'}: {h['text']}" for h in history[-6:])
    text = (f"Earlier in this chat:\n{earlier}\n\nNew question: {question}" if earlier else question)
    answer, looked_up = "", 0
    for event in runner.run(user_id=user_id, session_id=session_id,
                            new_message=types.Content(role="user", parts=[types.Part(text=text)])):
        looked_up += len(event.get_function_calls() or [])
        if event.is_final_response() and event.content and event.content.parts:
            answer = "".join(p.text or "" for p in event.content.parts).strip()
    if not answer:
        raise RuntimeError("ADK agent gave no answer")
    print(f"assistant: {model or 'model'} answered in {time.monotonic() - t0:.1f}s, {looked_up} facts looked up", flush=True)
    return answer


# ---------- answers without AI (used when Gemini is down) ----------
# Fixed text plus the app's own data, so the suggested questions still work on stage and in a storm.
# Sinhala and Tamil are drafts like the rest of the app's messages (see core/messages.py CHECKED).

FIXED = {
    "busy": ("The AI helper is busy right now, so here is the answer from the app's own data.",
             "AI සහායකයා දැන් කාර්යබහුලයි. මෙන්න යෙදුමේම දත්ත අනුව පිළිතුර.",
             "AI உதவியாளர் இப்போது பணியில் உள்ளது. செயலியின் சொந்தத் தரவின்படி பதில் இதோ."),
    "nbri_level": ("Official NBRI level for {ds}: {lvl}.", "{ds} සඳහා නිල NBRI මට්ටම: {lvl}.",
                   "{ds} க்கான அதிகாரபூர்வ NBRI நிலை: {lvl}."),
    "no_nbri": ("no NBRI warning", "NBRI අනතුරු ඇඟවීමක් නැත", "NBRI எச்சரிக்கை இல்லை"),
    "near_report": ("Latest report within 1 km: {lvl}.", "කි.මී. 1ක් ඇතුළත නවතම වාර්තාව: {lvl}.",
                    "1 கி.மீ.க்குள் சமீபத்திய அறிக்கை: {lvl}."),
    "no_near_report": ("No report within 1 km.", "කි.මී. 1ක් ඇතුළත වාර්තා නැත.", "1 கி.மீ.க்குள் அறிக்கை இல்லை."),
    "rain": ("Rain here: {past} mm in the last 24 hours, about {next} mm expected in the next 24 hours.",
             "මෙහි වැසි: පසුගිය පැය 24 තුළ මි.මී. {past}, ඉදිරි පැය 24 තුළ මි.මී. {next} පමණ අපේක්ෂිතයි.",
             "இங்கு மழை: கடந்த 24 மணி நேரத்தில் {past} மி.மீ., அடுத்த 24 மணி நேரத்தில் சுமார் {next} மி.மீ. எதிர்பார்க்கப்படுகிறது."),
    "keep_watching": ("Never treat this as safe. Keep watching for new cracks, and call 117 if you are in danger.",
                      "මෙය ආරක්ෂිත යැයි නොසිතන්න. නව ඉරිතැලීම් ගැන අවධානයෙන් සිටින්න. අනතුරක නම් 117 අමතන්න.",
                      "இதைப் பாதுகாப்பானது என்று கருத வேண்டாம். புதிய வெடிப்புகளைக் கவனியுங்கள், ஆபத்தில் இருந்தால் 117 ஐ அழைக்கவும்."),
    "my_report": ("Your latest report: {lvl}, status: {status}.", "ඔබේ නවතම වාර්තාව: {lvl}, තත්ත්වය: {status}.",
                  "உங்கள் சமீபத்திய அறிக்கை: {lvl}, நிலை: {status}."),
    "no_my_report": ("You have not sent a report yet.", "ඔබ තවම වාර්තාවක් යවා නැත.", "நீங்கள் இன்னும் அறிக்கை அனுப்பவில்லை."),
    "roads": ("Road problems checked by a GN officer within 30 km: {n}.",
              "කි.මී. 30ක් ඇතුළත ග්‍රාම නිලධාරී පරීක්ෂා කළ මාර්ග ගැටලු: {n}.",
              "30 கி.மீ.க்குள் கிராம உத்தியோகத்தர் சரிபார்த்த வீதிப் பிரச்சினைகள்: {n}."),
    "numbers": ("Emergency numbers: 117 Disaster Management Centre, 1990 Suwa Seriya ambulance, 119 Police.",
                "හදිසි අංක: 117 ආපදා කළමනාකරණ මධ්‍යස්ථානය, 1990 සුවසැරිය ගිලන් රථ, 119 පොලිසිය.",
                "அவசர எண்கள்: 117 அனர்த்த முகாமைத்துவ நிலையம், 1990 சுவசெரிய அம்புலன்ஸ், 119 பொலிஸ்."),
    "safe_place": ("Safe place named by your GN officer: {p}.", "ඔබේ ග්‍රාම නිලධාරී නම් කළ ආරක්ෂිත ස්ථානය: {p}.",
                   "உங்கள் கிராம உத்தியோகத்தர் குறிப்பிட்ட பாதுகாப்பான இடம்: {p}."),
    "no_safe_place": ("No safe place has been named for your area yet. Ask your GN officer, or call 117.",
                      "ඔබේ ප්‍රදේශයට තවම ආරක්ෂිත ස්ථානයක් නම් කර නැත. ග්‍රාම නිලධාරීගෙන් අසන්න, නැතහොත් 117 අමතන්න.",
                      "உங்கள் பகுதிக்கு இன்னும் பாதுகாப்பான இடம் குறிப்பிடப்படவில்லை. கிராம உத்தியோகத்தரிடம் கேளுங்கள், அல்லது 117 ஐ அழைக்கவும்."),
    "photo": ("Stay off the slope and don't stand below it. If the ground is moving, leave and call 117. "
              "If you can reach it safely, put a coin beside the crack. "
              "Take the photo in daylight, close enough that the crack fills most of the picture.",
              "බෑවුම මත හෝ ඊට පහළින් නොසිටින්න. පොළොව චලනය වේ නම්, ඉවත් වී 117 අමතන්න. "
              "ආරක්ෂිතව ළඟා විය හැකි නම්, ඉරිතැලීම අසලින් කාසියක් තබන්න. "
              "දිවා ආලෝකයේ, ඉරිතැලීම පින්තූරයෙන් වැඩි කොටසක් පිරෙන තරම් ළඟින් ඡායාරූපය ගන්න.",
              "சரிவின் மீதோ அதற்குக் கீழோ நிற்காதீர்கள். நிலம் நகர்ந்தால், வெளியேறி 117 ஐ அழைக்கவும். "
              "பாதுகாப்பாக அணுக முடிந்தால், வெடிப்பின் அருகில் ஒரு நாணயத்தை வையுங்கள். "
              "பகல் வெளிச்சத்தில், வெடிப்பு படத்தின் பெரும்பகுதியை நிரப்பும் அளவுக்கு அருகில் புகைப்படம் எடுங்கள்."),
    "officer": ("The AI helper is busy right now. The lists on this page are up to date: start with Level 3 and Level 2 reports.",
                "AI සහායකයා දැන් කාර්යබහුලයි. මෙම පිටුවේ ලැයිස්තු යාවත්කාලීනයි: 3 සහ 2 මට්ටමේ වාර්තාවලින් අරඹන්න.",
                "AI உதவியாளர் இப்போது பணியில் உள்ளது. இந்தப் பக்கத்தில் உள்ள பட்டியல்கள் புதுப்பிக்கப்பட்டவை: நிலை 3 மற்றும் நிலை 2 அறிக்கைகளுடன் தொடங்குங்கள்."),
}


def _fx(key: str, lang: str, **v) -> str:
    en, si, ta = FIXED[key]
    text = {"si": si, "ta": ta}.get(lang, en)
    return text.format(**v)


def fixed_answer(role: str, key: str | None, lang: str, ctx: dict) -> str | None:
    """An answer to a suggested question built without AI, or None if there is none for that question."""
    from core.labels import tr
    if role == "officer":
        return _fx("officer", lang)
    if not key:
        return None
    tools = {f.__name__: f for f in _resident_tools(ctx)}
    lvl_name = lambda lv: tr(f"level_{lv}", lang) if lv in ("red", "amber", "yellow", "green") else str(lv)
    gn = ctx.get("gn") or {}
    try:
        if key in ("R1", "R2"):
            st = tools["area_status"]()
            nb = st.get("nbri") or {}
            lvl = nb.get("level_for_this_area")
            lvl = lvl if lvl and lvl != "No NBRI warning" else _fx("no_nbri", lang)
            rep = st.get("latest_checked_report_within_1km")
            raw = next((r.get("level") for r in [rep] if rep), None)
            parts = [_fx("nbri_level", lang, ds=gn.get("ds") or gn.get("gn") or "-", lvl=lvl),
                     _fx("near_report", lang, lvl=next((lvl_name(k) for k, v in LEVEL_NAMES.items() if v == raw), raw))
                     if rep else _fx("no_near_report", lang)]
            rh = tools["rain_here"]()
            if rh.get("last_24h_mm") is not None:
                parts.append(_fx("rain", lang, past=round(rh["last_24h_mm"]), next=round(rh.get("next_24h_forecast_mm") or 0)))
            return " ".join(parts + [_fx("keep_watching", lang)])
        if key in ("R3", "R4"):
            mine = tools["my_reports"]().get("reports") or []
            if not mine:
                return _fx("no_my_report", lang)
            r = mine[0]
            lv = next((k for k, v in LEVEL_NAMES.items() if v == r.get("level")), r.get("level"))
            return _fx("my_report", lang, lvl=lvl_name(lv), status=tr(f"status_{r.get('status')}", lang)
                       if tr(f"status_{r.get('status')}", lang) != f"status_{r.get('status')}" else r.get("status"))
        if key == "R5":
            return _fx("roads", lang, n=len(tools["road_alerts"]().get("road_alerts") or []))
        if key == "R6":
            rh = tools["rain_here"]()
            if rh.get("error"):
                return None
            return _fx("rain", lang, past=round(rh.get("last_24h_mm") or 0), next=round(rh.get("next_24h_forecast_mm") or 0))
        if key == "R7":
            sp = tools["safe_place"]()
            return _fx("safe_place", lang, p=sp["safe_place"]) if sp.get("safe_place") else _fx("no_safe_place", lang)
        if key == "R8":
            names = ["ground_crack", "wall_or_floor_crack", "leaning_tree_post_or_fence", "new_spring_or_seepage",
                     "muddy_water", "spring_blocked_or_gone", "slope_bulge_or_slump", "fallen_rocks_or_soil"]
            return "• " + "\n• ".join(tr("sg_" + x, lang) for x in names)
        if key == "R9":
            return _fx("photo", lang)
        if key == "R10":
            return _fx("numbers", lang)
    except Exception as e:
        print(f"assistant fixed answer {key}: {type(e).__name__}: {e}", file=sys.stderr)
    return None


def ask(role: str, question: str, lang: str = "en", context: dict | None = None,
        history: list[dict] | None = None, question_key: str | None = None) -> str:
    """One answer from the assistant. Never raises: errors become a fixed answer, or a short apology + 117."""
    ctx = context or {}
    if USE_ADK:
        try:
            return ai.first_answer(lambda m: _ask_adk(role, question, lang, ctx, history or [], m),
                                   [ai.MODEL, *ai.FALLBACK_MODELS], CHAT_SLOW_S, CHAT_LIMIT_S,
                                   stop=lambda e: isinstance(e, (ImportError, ai.BudgetStop)))
        except ImportError:
            pass                                    # google-adk not installed: plain Gemini below
        except (TimeoutError, ai.BudgetStop) as e:  # a person is waiting: no second round
            print(f"assistant: {type(e).__name__} - answering without AI", file=sys.stderr)
            return without_ai(role, lang, ctx, question_key)
        except Exception as e:
            print(f"assistant (ADK): {type(e).__name__}: {e} - trying plain Gemini", file=sys.stderr)
    tools = _officer_tools(ctx) if role == "officer" else _resident_tools(ctx)
    contents = [types.Content(role=h["role"], parts=[types.Part(text=h["text"])])
                for h in (history or [])[-8:]]
    contents.append(types.Content(role="user", parts=[types.Part(text=question)]))
    config = types.GenerateContentConfig(
        system_instruction=_system(role, lang, ctx), tools=tools,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(maximum_remote_calls=6))
    try:
        reply = ai._call_gemini(contents, config=config, kind="chat")
        text = (reply.text or "").strip()
        return text or "Sorry, I could not answer that. In an emergency call 117."
    except Exception as e:
        print(f"assistant: {type(e).__name__}: {e}", file=sys.stderr)
        return without_ai(role, lang, ctx, question_key)


def without_ai(role: str, lang: str, ctx: dict, question_key: str | None = None) -> str:
    """The answer when Gemini is down, today's money is used up, or one phone asks too much."""
    fixed = fixed_answer(role, question_key, lang, ctx)
    if fixed:
        return f"{_fx('busy', lang)}\n\n{fixed}" if role != "officer" else fixed
    return {"si": "කණගාටුයි, දැන් පිළිතුරු දිය නොහැක. හදිසි අවස්ථාවකදී 117 අමතන්න.",
            "ta": "மன்னிக்கவும், இப்போது பதிலளிக்க முடியவில்லை. அவசர நிலையில் 117 ஐ அழைக்கவும்.",
            }.get(lang, "Sorry, I can't answer right now. In an emergency call 117.")


if __name__ == "__main__":
    role = sys.argv[1] if len(sys.argv) > 1 else "officer"
    q = sys.argv[2] if len(sys.argv) > 2 else "What needs my attention right now?"
    ctx = {"officer_gn": "__all__"} if role == "officer" else \
        {"lat": 6.98, "lng": 81.05, "gn": {"gn": "Badulla GN (demo)", "ds": "Badulla", "district": "Badulla"}}
    print(ask(role, q, "en", ctx))
