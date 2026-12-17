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
    "fills most of the picture. Something of known size next to the crack, such as a pen or a slipper, "
    "helps show how wide it is. For a follow-up photo, stand in the same place and use the same angle."
)

RULES = (
    "Rules you must follow:\n"
    "- Answer ONLY from the tool results. Call the tools you need; never guess numbers, places or times.\n"
    "- NEVER say a place or person is safe, even if asked. The lowest result is 'no warning signs seen - keep "
    "watching'. If someone is in danger, tell them to move to a safe place and call 117.\n"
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
        the latest GeoCrack report level near it, and rain in the last 24 hours."""
        from core.geo import distance_km
        from core.rainfall import get_rainfall
        near = [r for r in load_reports() if r.get("lat") is not None and lat is not None
                and distance_km(lat, lng, r["lat"], r["lng"]) <= 1.0]
        near.sort(key=lambda r: r.get("taken_at", ""))
        rain = get_rainfall(lat, lng) if lat is not None else {}
        return {"place": gn, "nbri": _bulletin_rows(gn.get("district", ""), gn.get("ds", "")),
                "latest_report_within_1km": _short(near[-1]) if near else None,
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


def _ask_adk(role: str, question: str, lang: str, ctx: dict, history: list[dict]) -> str:
    """The same assistant as a Google ADK agent: Agent(model, instruction, tools) + InMemoryRunner."""
    from google.adk.agents import Agent
    from google.adk.runners import InMemoryRunner

    tools = _officer_tools(ctx) if role == "officer" else _resident_tools(ctx)
    agent = Agent(name=f"geocrack_{role}", model=ai._active_model or ai.MODEL,
                  description="GeoCrack landslide assistant", instruction=_system(role, lang, ctx), tools=tools)
    runner = InMemoryRunner(agent=agent, app_name="geocrack")
    user_id, session_id = "user", uuid.uuid4().hex
    import asyncio
    asyncio.run(runner.session_service.create_session(app_name="geocrack", user_id=user_id, session_id=session_id))
    earlier = "\n".join(f"{'User' if h['role'] == 'user' else 'Assistant'}: {h['text']}" for h in history[-6:])
    text = (f"Earlier in this chat:\n{earlier}\n\nNew question: {question}" if earlier else question)
    answer = ""
    for event in runner.run(user_id=user_id, session_id=session_id,
                            new_message=types.Content(role="user", parts=[types.Part(text=text)])):
        if event.is_final_response() and event.content and event.content.parts:
            answer = "".join(p.text or "" for p in event.content.parts).strip()
    if not answer:
        raise RuntimeError("ADK agent gave no answer")
    return answer


def ask(role: str, question: str, lang: str = "en", context: dict | None = None,
        history: list[dict] | None = None) -> str:
    """One answer from the assistant. Never raises: errors become a short apology + 117."""
    ctx = context or {}
    if USE_ADK:
        try:
            return _ask_adk(role, question, lang, ctx, history or [])
        except ImportError:
            pass                                    # google-adk not installed: plain Gemini below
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
        reply = ai._call_gemini(contents, config=config)
        text = (reply.text or "").strip()
        return text or "Sorry, I could not answer that. In an emergency call 117."
    except Exception as e:
        print(f"assistant: {type(e).__name__}: {e}", file=sys.stderr)
        return {"si": "කණගාටුයි, දැන් පිළිතුරු දිය නොහැක. හදිසි අවස්ථාවකදී 117 අමතන්න.",
                "ta": "மன்னிக்கவும், இப்போது பதிலளிக்க முடியவில்லை. அவசர நிலையில் 117 ஐ அழைக்கவும்.",
                }.get(lang, "Sorry, I can't answer right now. In an emergency call 117.")


if __name__ == "__main__":
    role = sys.argv[1] if len(sys.argv) > 1 else "officer"
    q = sys.argv[2] if len(sys.argv) > 2 else "What needs my attention right now?"
    ctx = {"officer_gn": "__all__"} if role == "officer" else \
        {"lat": 6.98, "lng": 81.05, "gn": {"gn": "Badulla GN (demo)", "ds": "Badulla", "district": "Badulla"}}
    print(ask(role, q, "en", ctx))
