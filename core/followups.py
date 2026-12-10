"""GeoCrack - asking residents for an updated photo (owner: Haritha).

Feature 3: if a crack was reported as Amber or Red and nobody has sent a new
photo of it in time, the app asks for one. Comparing photos over days is what
lets GeoCrack see a crack getting wider.

All functions take the list of saved reports (storage.load_reports()), so this
file doesn't depend on how storage.py saves them.

For Imara:
    from core.followups import follow_up_prompt, spots_needing_update
    prompt = follow_up_prompt(spot_id, load_reports())   # Report page banner
    due = spots_needing_update(load_reports())             # Officer page list
"""

import os
from datetime import datetime, timedelta

from core.spots import get_spot

# How long until we ask the resident for a new photo, by level.
# Level 3 (red) is NOT here on purpose: people are told to leave, so we never ask them to go
# back for a photo. A red spot becomes a "visit needed" item for the GN officer instead.
# Green: no follow-up needed. Closed/fixed reports: no follow-up.
FOLLOW_UP_HOURS = {"amber": 24, "yellow": 48, "green": 168}
# Sooner when heavy rain is forecast for the next 24 h (NBRI's Level 1 line is 75 mm a day;
# 50 mm forecast is used as the early trigger).
FOLLOW_UP_HOURS_RAIN = {"amber": 6, "yellow": 12, "green": 48}
HEAVY_RAIN_FORECAST_MM = 50
DONE_STATUSES = {"closed", "fixed"}
# Only these show as "overdue" on the GN dashboard (green is a gentle reminder to the resident only).
GN_OVERDUE_LEVELS = {"amber", "yellow"}

# Shortened for the demo video: hours become minutes. On for demo-mode reports, or set
# GEOCRACK_DEMO_FAST=1 to use minutes for every report.
DEMO_FAST = os.getenv("GEOCRACK_DEMO_FAST", "0") == "1"


def _delta(hours: int, fast: bool = False) -> timedelta:
    return timedelta(minutes=hours) if (DEMO_FAST or fast) else timedelta(hours=hours)


def follow_up_hours(report: dict) -> int | None:
    """Hours until the next photo, from the level and tomorrow's rain forecast. None = never."""
    level = report.get("level")
    heavy = (report.get("forecast_24h") or 0) >= HEAVY_RAIN_FORECAST_MM
    table = FOLLOW_UP_HOURS_RAIN if heavy else FOLLOW_UP_HOURS
    return table.get(level)


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def next_check_due(report: dict) -> str | None:
    """When the next photo of this spot is due, or None if no follow-up is needed."""
    hours = follow_up_hours(report)
    if hours is None or not report.get("taken_at") or report.get("status") in DONE_STATUSES \
            or report.get("kind") == "sos":
        return None
    return (_parse(report["taken_at"]) + _delta(hours, bool(report.get("demo_mode")))).isoformat(timespec="seconds")


def latest_by_spot(reports: list[dict]) -> dict:
    """The newest report for each spot."""
    latest = {}
    for r in reports:
        sid = r.get("spot_id")
        if sid and (sid not in latest or r["taken_at"] > latest[sid]["taken_at"]):
            latest[sid] = r
    return latest


def spots_needing_update(reports: list[dict], now: datetime | None = None) -> list[dict]:
    """Spots whose latest report is Amber/Red and whose next photo is overdue.

    Most urgent first: Red before Amber, then the longest overdue.
    """
    now = now or datetime.now()
    due = []
    for sid, r in latest_by_spot(reports).items():
        due_at = next_check_due(r)
        if due_at and _parse(due_at) <= now and r.get("level") in GN_OVERDUE_LEVELS:
            due.append({
                "spot_id": sid,
                "place": r.get("place") or get_spot(sid)["place"],
                "gn_division": r.get("gn") or get_spot(sid)["gn_division"],
                "last_level": r["level"],
                "last_taken_at": r["taken_at"],
                "due_at": due_at,
                "hours_overdue": round((now - _parse(due_at)).total_seconds() / 3600, 1),
            })
    order = {"red": 0, "amber": 1, "yellow": 2}
    due.sort(key=lambda d: (order.get(d["last_level"], 3), -d["hours_overdue"]))
    return due


def spots_needing_visit(reports: list[dict]) -> list[dict]:
    """Level 3 spots the GN officer has not visited yet (status still "new").

    For red we never ask the resident for another photo - the GN (or NBRI) checks the spot.
    """
    out = []
    for sid, r in latest_by_spot(reports).items():
        if r.get("level") == "red" and r.get("status", "new") == "new":
            out.append({"spot_id": sid, "place": r.get("place") or get_spot(sid)["place"],
                        "gn": r.get("gn"), "report_id": r.get("id"), "taken_at": r.get("taken_at"),
                        "gn_alert_id": r.get("gn_alert_id")})
    return sorted(out, key=lambda v: v["taken_at"] or "")


def follow_up_prompt(spot_id: str, reports: list[dict], now: datetime | None = None) -> dict | None:
    """What the Report page should say about this spot, or None if nothing is due.

    Returns e.g. {"message_key": "followup_needed", "last_level": "amber",
                  "hours_since": 26.0, "text_en": "..."}
    message_key is for Heashalla's i18n.py, so the text appears in the chosen language.
    """
    now = now or datetime.now()
    r = latest_by_spot(reports).get(spot_id)
    if not r:
        return None
    due_at = next_check_due(r)
    if not due_at or _parse(due_at) > now:
        return None
    hours_since = round((now - _parse(r["taken_at"])).total_seconds() / 3600, 1)
    return {
        "message_key": "followup_needed",
        "last_level": r["level"],
        "hours_since": hours_since,
        "last_photo_path": r.get("photo_path"),
        "text_en": (
            f"Your last report here was {r['level'].upper()}, {hours_since:.0f} hours ago. "
            "If it is safe to go there, please send a new photo of the same crack, from the same "
            "place and angle."
        ),
    }