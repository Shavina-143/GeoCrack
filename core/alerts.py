"""GeoCrack - urgent alerts to the Grama Niladhari and the area (owner: Haritha).

Feature 4, with a human in the loop:
    1. A RED report automatically creates an urgent alert for the GN officer.
    2. Residents in the area are alerted ONLY after the GN officer confirms.
       The officer can also dismiss it as a false alarm, with a reason.
One AI-checked photo never warns a whole village by itself.

In the prototype, messages to residents are simulated (shown on screen, not
sent). Real SMS is listed under "What's next".

For Imara (Officer page):
    from core.alerts import list_alerts, confirm_alert, dismiss_alert
    for a in list_alerts(status="awaiting_gn"): ... show it in red at the top
    confirm_alert(alert_id, officer_name)  -> returns the resident notifications
    dismiss_alert(alert_id, officer_name, reason)
"""

import json

from core.safe_json import one_at_a_time, read_json, write_json
import uuid
from datetime import datetime
from pathlib import Path

from core.spots import get_spot

DATA_DIR = Path("data")
ALERTS_FILE = DATA_DIR / "alerts.json"

# Demo residents (no real people or phone numbers). Each one is linked to a spot's
# GN division and has a preferred language. Edit freely for the demo.
DEMO_RESIDENTS = [
    {"id": "res-01", "label": "Household 1", "gn_division": "Mahawattagama", "language": "ta"},
    {"id": "res-02", "label": "Household 2", "gn_division": "Mahawattagama", "language": "si"},
    {"id": "res-03", "label": "Household 3", "gn_division": "Mahawattagama", "language": "ta"},
    {"id": "res-04", "label": "Household 4", "gn_division": "Mahawattagama", "language": "en"},
    {"id": "res-05", "label": "Household 5", "gn_division": "Nuwara Eliya Central", "language": "ta"},
    {"id": "res-06", "label": "Household 6", "gn_division": "Nuwara Eliya Central", "language": "si"},
    {"id": "res-07", "label": "Household 7", "gn_division": "Katukele", "language": "si"},
    {"id": "res-08", "label": "Household 8", "gn_division": "Katukele", "language": "ta"},
]

# Heashalla's messages.py writes the checked Sinhala/Tamil text. Until it exists,
# an English stand-in is used and clearly marked.
try:
    from core.messages import area_alert_message
except ImportError:
    def area_alert_message(language: str, place: str) -> str:
        return (f"[STAND-IN, {language}] Landslide warning confirmed by your Grama Niladhari "
                f"near {place}. Be ready to move to the safe centre and follow your GN's instructions.")


def _load() -> list[dict]:
    if ALERTS_FILE.exists():
        return read_json(ALERTS_FILE, [])
    return []


def _save(alerts: list[dict]) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    write_json(ALERTS_FILE, alerts)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@one_at_a_time(ALERTS_FILE)
def raise_gn_alert(report: dict) -> dict | None:
    """Create an urgent GN alert if the report is RED. Returns the alert, or None."""
    if report.get("level") != "red":
        return None
    alerts = _load()
    # One open alert per spot is enough: add later red reports to it.
    for a in alerts:
        if a["spot_id"] == report["spot_id"] and a["status"] == "awaiting_gn":
            a["report_ids"].append(report["id"])
            a["updated_at"] = _now()
            _save(alerts)
            return a
    spot = get_spot(report["spot_id"])
    alert = {
        "id": "a-" + uuid.uuid4().hex[:6],
        "spot_id": report["spot_id"],
        "place": report.get("place") or spot["place"],
        "gn_division": report.get("gn") or spot["gn_division"],
        "level": "red",
        "reasons": report.get("reasons", []),
        "officer_summary": report.get("officer_summary", ""),
        "report_ids": [report["id"]],
        "status": "awaiting_gn",          # -> "confirmed" or "dismissed"
        "created_at": _now(),
        "updated_at": _now(),
        "notifications": [],
    }
    alerts.append(alert)
    _save(alerts)
    return alert


@one_at_a_time(ALERTS_FILE)
def raise_sos(report: dict) -> dict:
    """Emergency from a resident ("it is happening now"): an urgent GN alert straight away,
    before any AI check. The GN still decides whether residents are warned."""
    alerts = _load()
    alert = {
        "id": "a-" + uuid.uuid4().hex[:6],
        "kind": "sos",
        "spot_id": report["spot_id"],
        "place": report.get("place", ""),
        "gn_division": report.get("gn", ""),
        "level": "red",
        "reasons": report.get("reasons", []),
        "officer_summary": report.get("officer_summary", ""),
        "report_ids": [report["id"]],
        "status": "awaiting_gn",
        "created_at": _now(),
        "updated_at": _now(),
        "notifications": [],
    }
    alerts.append(alert)
    _save(alerts)
    return alert


def list_alerts(status: str | None = None) -> list[dict]:
    """All alerts, newest first. status: "awaiting_gn", "confirmed" or "dismissed"."""
    alerts = [a for a in _load() if status is None or a["status"] == status]
    return sorted(alerts, key=lambda a: a["created_at"], reverse=True)


def residents_in(gn_division: str) -> list[dict]:
    """Demo households + residents who signed up with this home GN division."""
    people = [r for r in DEMO_RESIDENTS if r["gn_division"] == gn_division]
    try:
        from core.users import users_in_gn
        people += [{"id": u["id"], "label": u["name"], "gn_division": gn_division,
                    "language": u.get("language", "si"), "phone": u.get("phone")}
                   for u in users_in_gn(gn_division)]
    except Exception:
        pass
    if not any(not str(p.get("id", "")).startswith("u-") for p in people):
        # A real GN division (from the boundary file) has no demo households yet:
        # use the demo households, clearly labelled, so the demo still shows the
        # messages each household would get in its own language.
        people = [{**r, "label": r["label"] + " (demo)", "gn_division": gn_division}
                  for r in DEMO_RESIDENTS[:4]] + people
    return people


@one_at_a_time(ALERTS_FILE)
def _update(alert_id: str, only_if: str | None = None, **fields) -> dict:
    """Change one alert. The messages are translated before this, so a slow translation never holds up a new alert."""
    alerts = _load()
    a = next((x for x in alerts if x["id"] == alert_id), None)
    if a is None:
        raise KeyError(f"No alert with id {alert_id}")
    if only_if is None or a["status"] == only_if:
        a.update(fields, updated_at=_now())
        _save(alerts)
    return a


def confirm_alert(alert_id: str, officer_name: str, safe_place: str = "") -> list[dict]:
    """GN confirms: build (simulated) messages to every resident in that GN division."""
    alerts = _load()
    for a in alerts:
        if a["id"] == alert_id:
            if a["status"] != "awaiting_gn":
                return a["notifications"]
            from core.localize import place_of, translate_text
            rep = _report_of(a) or a
            messages = [
                {
                    "resident": r["label"],
                    "language": r["language"],
                    "channel": "SMS (simulated in prototype)",
                    "message": area_alert_message(r["language"], place_of(rep, r["language"]))
                               + (f" ({translate_text(safe_place, r['language'])['text']})" if safe_place else ""),
                }
                for r in residents_in(a["gn_division"])
            ]
            return _update(alert_id, only_if="awaiting_gn", notifications=messages, status="confirmed",
                           safe_place=safe_place, decided_by=officer_name)["notifications"]
    raise KeyError(f"No alert with id {alert_id}")


@one_at_a_time(ALERTS_FILE)
def dismiss_alert(alert_id: str, officer_name: str, reason: str) -> dict:
    """GN decides it's a false alarm. Nobody in the area is alerted; the reason is kept."""
    alerts = _load()
    for a in alerts:
        if a["id"] == alert_id:
            a["status"] = "dismissed"
            a["decided_by"] = officer_name
            a["dismiss_reason"] = reason
            a["updated_at"] = _now()
            _save(alerts)
            return a
    raise KeyError(f"No alert with id {alert_id}")

def _report_of(alert: dict) -> dict | None:
    try:
        from core.storage import load_reports
        ids = set(alert.get("report_ids") or [alert.get("report_id")])
        rs = [r for r in load_reports() if r.get("id") in ids]
        return max(rs, key=lambda r: r.get("taken_at", "")) if rs else None
    except Exception:
        return None


def allow_return(report: dict, officer_name: str, note: str) -> list[dict]:
    """GN allows residents to return to a Level 3 place (an official decision, written as a note).

    The app never decides this itself. Saves {"by", "at", "note"} on the report and, if the area
    was warned, sends (simulated) messages to the same households in their own languages.
    Returns the messages sent (may be empty).
    """
    from core.messages import return_message
    from core.storage import update_report
    decision = {"by": officer_name, "at": _now(), "note": note}
    update_report(report["id"], return_allowed=decision)
    sent = []
    alerts = _load()
    from core.localize import place_of, translate_text
    for a in alerts:
        if a["id"] == report.get("gn_alert_id") and a.get("status") == "confirmed":
            sent = [{"resident": r["label"], "language": r["language"],
                     "channel": "SMS (simulated in prototype)",
                     "message": f"{return_message(r['language'], place_of(report, r['language']))} "
                                f"GN: \"{translate_text(note, r['language'])['text']}\""}
                    for r in residents_in(a["gn_division"])]
            _update(a["id"], return_allowed=decision, return_notifications=sent)
    return sent
