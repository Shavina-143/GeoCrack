"""GeoCrack - the pipeline that connects everything (owner: Haritha).

analyze_report(...) takes one photo and returns one full report:
    1. ai.check_signs            what Gemini sees in the photo
    2. storage.last_photo_for_spot  is there an earlier photo of this spot?
       ai.compare_crack          if yes: has the crack changed?
    3. rainfall                  rain in the last 24h / 72h (or Ditwah replay in demo mode)
    4. rules.decide_level        green / amber / red, with reasons
    5. messages.resident_message what the resident is told, in their language
    6. ai.summarise              2 sentences for the GN officer
    7. followups.next_check_due  when a new photo of this spot is due (Amber/Red)
       alerts.raise_gn_alert     RED -> urgent alert for the GN officer
                                 (residents are alerted only after the GN confirms)

Teammates' files that aren't written yet are replaced by STAND-INS below,
so the whole chain runs today. When the real file exists, it is used
automatically - no change needed here.

Try it:
    python -m core.pipeline eval/photos/sign_01.jpg
    python -m core.pipeline eval/photos/crack_day2.jpg --before eval/photos/crack_day1.jpg --demo --lang ta
"""

import argparse
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from core import ai
from core.alerts import raise_gn_alert
from core.followups import next_check_due
from core.spots import get_spot

STAND_INS = []  # names of stand-ins in use, shown in the report


_here = threading.local()  # .progress: set by analyze_report(progress=...) so the app can show each step of that photo


def step(message: str) -> None:
    """Show progress in the terminal (and in the app's step box), so you can see it is working."""
    print(f"  ... {message}", flush=True)
    progress = getattr(_here, "progress", None)
    if progress:
        try:
            progress(message)
        except Exception:
            pass

# ---------- Heashalla: rainfall.py ----------
try:
    from core.rainfall import get_ditwah_rainfall, get_rainfall
except ImportError:
    STAND_INS.append("rainfall")

    def get_rainfall(lat, lng):
        return {"rain_24h": 40.0, "rain_72h": 95.0, "source": "STAND-IN (fixed numbers)"}

    def get_ditwah_rainfall(lat, lng):
        return {"rain_24h": 160.0, "rain_72h": 310.0, "source": "STAND-IN (fixed Ditwah numbers)"}

# ---------- Heashalla: rules.py ----------
try:
    from core.rules import decide_level
except ImportError:
    STAND_INS.append("rules")

    def decide_level(signs, crack_change, rain_24h, image_usable):
        # Very simple stand-in. Heashalla's real rules.py replaces this.
        # Red is always checked first, then amber, then green.
        strong = [s for s in signs if s["severity"] in ("medium", "high")]
        if not image_usable:
            return {"level": "amber", "reasons": ["STAND-IN: photo unusable, please retake"]}
        if strong or crack_change == "wider":
            return {"level": "amber", "reasons": ["STAND-IN: warning sign or widening crack"]}
        return {"level": "green", "reasons": ["STAND-IN: no warning sign found"]}

# ---------- Heashalla: messages.py ----------
try:
    from core.messages import resident_message
except ImportError:
    STAND_INS.append("messages")

    def resident_message(level, language, place):
        return f"STAND-IN ({language}): level {level.upper()} at {place}."

# ---------- Imara: storage.py ----------
try:
    from core.storage import last_photo_for_spot
except ImportError:
    STAND_INS.append("storage")

    def last_photo_for_spot(spot_id, exclude_id=None):
        return None  # no earlier photo until Imara's storage.py exists


def analyze_report(image_bytes: bytes, spot_id: str, lat: float, lng: float,
                   language: str, demo_mode: bool, place: str | None = None,
                   officer_language: str = "si", mime_type: str = "image/jpeg",
                   before: tuple[bytes, str] | None = None,
                   create_alerts: bool = True, note: str | None = None,
                   user: dict | None = None, gn: dict | None = None, progress=None,
                   report_id: str | None = None, summary_later: bool = False,
                   compare_later: bool = False) -> dict:
    """Run the full GeoCrack check on one photo and return the report dict.

    report_id: the id of the report that was ALREADY saved (with its photo) before this check.
            The result belongs to that report; it is never saved as a second one.

    before: optional (earlier_photo_bytes, earlier_date). If not given,
            the earlier photo is looked up with storage.last_photo_for_spot.
    create_alerts: set False when running the evaluation, so test photos
            don't create GN alerts.
    language: the resident's chosen language ("si", "ta" or "en").
    note: optional text the resident typed, in their own language. It is stored
            as written; views.officer_view() shows it translated for the GN.
    user: the signed-in resident (users.py), if any - stored as reported_by.
    gn: geo.find_gn(lat, lng) result; looked up here if not given. The report goes
            to the GN of the place where the sign IS, not the reporter's home GN.
    progress: optional function called with each step's message ("1/5 ...") - the app
            uses it to tick off steps in its "Checking your report" box.
    summary_later: the app writes the officer's Gemini summary after the resident has the result
            (write_officer_summary), so the resident does not wait for a second Gemini call.
    compare_later: same idea for the crack comparison with the spot's earlier photo. The resident's
            level is decided from this photo and the rain; finish_crack_compare() runs the comparison
            right after and can only RAISE the level (never lower it), for the officer.
    """
    _here.progress = progress
    try:
        return _analyze(image_bytes, spot_id, lat, lng, language, demo_mode, place,
                        officer_language, mime_type, before, create_alerts, note, user, gn, report_id,
                        summary_later, compare_later)
    finally:
        _here.progress = None


FALLBACK_REASON = ("AI analysis could not be completed. This report has been temporarily assigned Level 2 "
                   "(Amber) to ensure it is not overlooked. This is not an AI-confirmed risk assessment. "
                   "Manual verification by the relevant GN officer is required.")


def _forecast(lat, lng, demo_mode):
    if demo_mode:
        return 90.0
    from core.rainfall import get_forecast_24h
    return get_forecast_24h(lat, lng)


def _decide(signs, crack, rain, nbro) -> dict:
    """The fixed rules: level and reasons from the photo check, the crack comparison, rain and NBRI."""
    crack_change = crack["change"] if crack and crack.get("same_spot") != "no" else None
    # A close-up of a crack can look "not relevant" on its own, but if Gemini is
    # confident it matches the earlier photo, it is usable for tracking change.
    tracked = bool(crack and crack.get("same_spot") == "yes"
                   and crack.get("change") != "cannot_tell"
                   and crack.get("confidence", 0) >= 0.7)
    image_usable = signs["image_usable"] or tracked
    try:
        return decide_level(signs["signs"], crack_change, rain["rain_24h"], image_usable,
                            nbro_level=nbro["level"])
    except TypeError:   # stand-in rules without nbro_level
        return decide_level(signs["signs"], crack_change, rain["rain_24h"], image_usable)


def _timed(timings, key, fn, *a):
    t0 = time.monotonic()
    try:
        return fn(*a)
    finally:
        timings[key] = round(time.monotonic() - t0, 1)


def _analyze(image_bytes, spot_id, lat, lng, language, demo_mode, place, officer_language,
             mime_type, before, create_alerts, note, user, gn, report_id=None, summary_later=False,
             compare_later=False) -> dict:
    now = datetime.now().isoformat(timespec="seconds")
    place = place or get_spot(spot_id)["place"]
    t_start, timings = time.monotonic(), {}
    # Speed: rain and forecast are fetched while Gemini looks at the photo, not after it.
    pool = ThreadPoolExecutor(max_workers=2)
    rain_job = pool.submit(_timed, timings, "rain", get_ditwah_rainfall if demo_mode else get_rainfall, lat, lng)
    forecast_job = pool.submit(_timed, timings, "forecast", _forecast, lat, lng, demo_mode)
    pool.shutdown(wait=False)

    # 1. What does Gemini see?
    step("1/5 Gemini is checking the photo for warning signs")
    try:
        signs = _timed(timings, "photo_check", ai.check_signs, image_bytes, mime_type)
    except Exception as e:
        # Gemini unreachable (quota, network). Never drop the report and never imply "no danger":
        # the photo counts as not checked, which the fixed rules treat as Level 2 for the GN to look at.
        signs = {"image_usable": False, "quality_issue": "ai_unavailable", "signs": [],
                 "scale_reference_visible": False, "ai_unavailable": True, "ai_error": str(e)[:200]}

    # 2. Has the crack changed since the last photo of this spot?
    crack = None
    # The new photo is already saved, so never compare it with itself.
    earlier = before if before is not None else last_photo_for_spot(spot_id, exclude_id=report_id)
    compare_pending = bool(earlier and compare_later and not signs.get("ai_unavailable"))
    if compare_pending:
        earlier = None      # done after the resident has the result (finish_crack_compare)
    if earlier:
        earlier_bytes, earlier_date = earlier
        step("2/5 Gemini is comparing with the earlier photo (can take up to a minute)")
        try:
            crack = _timed(timings, "crack_compare", ai.compare_crack, earlier_bytes, image_bytes, earlier_date, now, mime_type)
        except Exception:
            crack = None    # comparison not available; the GN compares the photos on the board

    # 3. Rainfall
    step("3/5 Getting rainfall")
    rain = rain_job.result()

    # 3b. Where is it, and has NBRI issued a warning for that DS division?
    if gn is None:
        try:
            from core.geo import find_gn
            gn = find_gn(lat, lng)
        except Exception:
            gn = {}
    try:
        from core.nbro_feed import load_bulletin, nbro_level
        bulletin = load_bulletin()
        nbro = {"level": nbro_level(gn.get("district", ""), gn.get("ds", ""), bulletin),
                "message_id": (bulletin or {}).get("message_id")}
    except Exception:
        nbro = {"level": 0, "message_id": None}

    # 4. Level 3 / 2 / 1 / no warning signs
    step("4/5 Deciding the alert level")
    decision = _decide(signs, crack, rain, nbro)

    from core import assessment as A
    if signs.get("ai_unavailable"):
        # Fallback: always Level 2, marked as NOT an AI assessment. The GN decides.
        status = A.fallback(signs.get("ai_error", ""))
        decision = {"level": status.pop("level"), "reasons": [FALLBACK_REASON]}
    else:
        status = A.from_ai()

    report = {
        "id": report_id or "r-" + uuid.uuid4().hex[:6],
        "spot_id": spot_id,
        "place": place,
        "lat": lat,
        "lng": lng,
        "taken_at": now,
        "language": language,
        "note": {"text": note.strip(), "language": language} if note and note.strip() else None,
        "signs": signs,
        "crack": crack,
        "rain": rain,
        "level": decision["level"],
        "reasons": decision["reasons"],
        **({"growth_check": True} if decision.get("check_growth") else {}),
        "status": "new",
        "gn": gn.get("gn"), "ds": gn.get("ds"), "district": gn.get("district"),
        "names_local": {k: gn.get(k) for k in ("gn_si", "gn_ta", "ds_si", "ds_ta", "district_si", "district_ta")
                        if gn.get(k)},
        "gn_source": gn.get("source"),
        "nbro": nbro,
        "reported_by": (user or {}).get("id"),
        "reporter_home_gn": (user or {}).get("home_gn"),
        "demo_mode": demo_mode,
        "stand_ins": list(STAND_INS),
        **status,
    }
    report["level_history"] = A.first_history(report)
    if compare_pending:
        report["compare_pending"] = True

    # 5. What the resident is told
    report["resident_message"] = resident_message(decision["level"], language, place)

    # 6. Summary for the officer (if Gemini is unavailable, fall back to plain reasons)
    step("5/5 Gemini is writing the officer summary")
    if signs.get("ai_unavailable"):
        report["officer_summary"] = A.STATUS_TEXT + ". " + FALLBACK_REASON
        report["officer_summary_by_lang"] = {}
    elif summary_later:
        # The resident does not wait for this: the app asks Gemini for it right after (write_officer_summary).
        report["officer_summary"] = "; ".join(decision["reasons"])
        report["officer_summary_by_lang"] = {}
        report["summary_pending"] = True
    else:
      # Written in officer_language now; views.officer_view() makes other languages on demand.
      try:
        report["officer_summary"] = ai.summarise(report, officer_language)
        report["officer_summary_by_lang"] = {officer_language: report["officer_summary"]}
      except Exception as e:  # keep the report even if the summary fails
        report["officer_summary"] = "; ".join(decision["reasons"])
        report["officer_summary_by_lang"] = {}
        report["summary_error"] = str(e)

    # 7. Follow-up and GN alert. Heavy rain forecast for tomorrow -> ask for the next photo sooner.
    try:
        report["forecast_24h"] = forecast_job.result()
    except Exception:
        report["forecast_24h"] = None
    report["follow_up_due_at"] = next_check_due(report)
    if create_alerts:
        try:
            alert = raise_gn_alert(report)
            report["gn_alert_id"] = alert["id"] if alert else None
        except Exception as e:
            # The alert could not be written: queue it and retry. The report and its level stay.
            report["gn_alert_id"] = None
            report["gn_alert_pending"] = True
            A.queue_red_alert(report, str(e))

    timings["total"] = round(time.monotonic() - t_start, 1)
    report["timings"] = timings
    print(f"  ... report {report['id']} checked in {timings['total']} s {timings}", flush=True)
    return report


def write_officer_summary(report: dict, officer_language: str = "si") -> dict:
    """The officer's two-sentence Gemini summary, written after the resident already has the result."""
    try:
        text = ai.summarise(report, officer_language)
        return {"officer_summary": text, "officer_summary_by_lang": {officer_language: text}, "summary_pending": False}
    except Exception as e:
        return {"summary_pending": False, "summary_error": str(e)[:200]}


_RANK = {"green": 0, "yellow": 1, "amber": 2, "red": 3}


def finish_crack_compare(report: dict, image_bytes: bytes, mime_type: str = "image/jpeg",
                         create_alerts: bool = True) -> dict:
    """Compare the new photo with the spot's earlier one, after the resident already has the result.

    Returns the fields to save. The level can only go UP (e.g. from Level 1 to Level 2 when the crack
    looks wider), never down: the resident was already told the first level. A level the GN set by hand
    is never touched (the caller checks that)."""
    out = {"compare_pending": False}
    earlier = last_photo_for_spot(report.get("spot_id"), exclude_id=report.get("id"))
    if not earlier:
        return out
    earlier_bytes, earlier_date = earlier
    t0 = time.monotonic()
    try:
        crack = ai.compare_crack(earlier_bytes, image_bytes, earlier_date,
                                 report.get("taken_at") or datetime.now().isoformat(timespec="seconds"), mime_type)
    except Exception as e:
        return {**out, "compare_error": str(e)[:200]}   # the GN compares the photos on the board
    timings = dict(report.get("timings") or {})
    timings["crack_compare_after"] = round(time.monotonic() - t0, 1)
    out.update(crack=crack, timings=timings)
    decision = _decide(report["signs"], crack, report["rain"], report.get("nbro") or {"level": 0})
    old = report.get("level") or "green"
    if decision.get("check_growth"):       # the level may stay the same, but the officer must see this one soon
        out["growth_check"] = True
        if decision["level"] == old:
            out["reasons"] = decision["reasons"]
    if _RANK.get(decision["level"], 0) > _RANK.get(old, 0):
        from core import assessment as A
        entry = {"at": datetime.now().isoformat(timespec="seconds"), "by": "system",
                 "note": "crack comparison with the earlier photo", "from_level": old,
                 "to_level": decision["level"], "from_source": report.get("assessment_source"),
                 "to_source": report.get("assessment_source"),
                 "from_status": report.get("verification_status"), "to_status": report.get("verification_status")}
        out.update(level=decision["level"], reasons=decision["reasons"],
                   resident_message=resident_message(decision["level"], report.get("language") or "si",
                                                     report.get("place") or ""),
                   level_history=(report.get("level_history") or []) + [entry])
        if create_alerts and decision["level"] == "red":
            try:
                alert = raise_gn_alert({**report, **out})
                out["gn_alert_id"] = alert["id"] if alert else None
            except Exception as e:
                out["gn_alert_pending"] = True
                A.queue_red_alert({**report, **out}, str(e))
    print(f"  ... report {report.get('id')} crack compared in {timings['crack_compare_after']} s, "
          f"level {old} -> {out.get('level', old)}", flush=True)
    return out


# ---------- Run from the terminal ----------
if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Run the GeoCrack pipeline on one photo.")
    p.add_argument("photo", help="the new photo")
    p.add_argument("--before", help="an earlier photo of the same spot (optional)")
    p.add_argument("--demo", action="store_true", help="use Ditwah rainfall instead of live")
    p.add_argument("--lang", default="ta", choices=["si", "ta"], help="resident's language")
    p.add_argument("--officer-lang", default="si", choices=["si", "ta", "en"],
                   help="language of the officer summary")
    p.add_argument("--spot", default="badulla-01")
    p.add_argument("--place", default=None)
    p.add_argument("--no-alerts", action="store_true", help="don't create a GN alert")
    p.add_argument("--note", default=None, help="the resident's note, in their language")
    args = p.parse_args()

    mime = ai._mime(args.photo)
    with open(args.photo, "rb") as f:
        photo = f.read()
    before = None
    if args.before:
        with open(args.before, "rb") as f:
            before = (f.read(), "earlier photo")

    spot = get_spot(args.spot)
    result = analyze_report(photo, args.spot, spot["lat"], spot["lng"], args.lang, args.demo,
                            place=args.place or spot["place"], officer_language=args.officer_lang,
                            mime_type=mime, before=before, create_alerts=not args.no_alerts,
                            note=args.note, summary_later=True)   # timed the way the app does it

    if STAND_INS:
        print("Using stand-ins for:", ", ".join(STAND_INS), "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"\n>>> LEVEL: {result['level'].upper()}  |  " + " / ".join(result["reasons"]))
    if result.get("gn_alert_id"):
        print(f">>> URGENT GN ALERT created: {result['gn_alert_id']} (residents alerted only after GN confirms)")
    if result.get("note"):
        from core.views import note_for
        n = note_for(result, args.officer_lang)
        print(f">>> Resident's note ({result['language']}): {n['original']}")
        print(f">>> Shown to the GN ({args.officer_lang}): {n['text']}")
    if result.get("follow_up_due_at"):
        print(f">>> Next photo of this spot due by: {result['follow_up_due_at']}")
