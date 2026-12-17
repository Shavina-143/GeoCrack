"""core/incidents.py - one incident workflow shared by the citizen and GN portals (owner: Haritha).

    Stages (GN board, Kanban):  new -> verification -> action -> monitoring -> resolved
        Moves go forward one step at a time (or straight to resolved when the GN dismisses a
        false report, with a reason). Every move is recorded: who, when, what, note.
        Return-home is never a stage move: it stays the separate allow_return decision.
    Citizen status (My reports): Submitted, Under review, More information needed, Verified,
        Response in progress, Under monitoring, Closed.
    Reference numbers: GC-XXXXXX, shown to the citizen and the GN.

Also here: assistance requests, verified shelters, GN notices (local warnings), the DMC
situation report, and trip check (closed roads + warnings along a route).
Everything is stored as JSON in data/ next to reports.json (same backend, one source of truth).
"""

from __future__ import annotations

import json

from core.safe_json import read_json, write_json
import math
import re
import sys
import time
import uuid
from datetime import date, datetime
from pathlib import Path

DATA = Path("data")
STAGES = ["new", "verification", "action", "monitoring", "resolved"]
STATUS_TO_STAGE = {"new": "new", "visited": "verification", "monitoring": "monitoring",
                   "fixed": "resolved", "closed": "resolved"}
STAGE_TO_STATUS = {"new": "new", "verification": "visited", "action": "visited",
                   "monitoring": "monitoring", "resolved": "closed"}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _load(name: str) -> list:
    try:
        from core.safe_json import read_json
        return read_json(DATA / name, [])
    except (OSError, ValueError):
        return []


def _save(name: str, items: list) -> None:
    from core.safe_json import write_json
    write_json(DATA / name, items)


# ---------- reference numbers and stages ----------

def ref_of(item: dict) -> str:
    raw = re.sub(r"[^A-Za-z0-9]", "", str(item.get("id", "")).split("-", 1)[-1]).upper()
    return f"GC-{raw[:6]}"


def stage_of(item: dict) -> str:
    return item.get("stage") or STATUS_TO_STAGE.get(item.get("status", "new"), "new")


def citizen_status(item: dict) -> str:
    """Key for the citizen's status label (cs_*)."""
    st = stage_of(item)
    if item.get("info_request") and not item["info_request"].get("answered"):
        return "cs_info"
    if st == "new":
        return "cs_submitted"
    if st == "verification":
        return "cs_review"
    if st == "action":
        return "cs_response"
    if st == "monitoring":
        return "cs_monitoring"
    if item.get("dismissed"):
        return "cs_closed_not_confirmed"
    return "cs_closed"


def can_move(item: dict, to: str) -> bool:
    cur = stage_of(item)
    if to not in STAGES or to == cur:
        return False
    if to == "resolved":
        return True               # closing is allowed from any stage, with a note
    return STAGES.index(to) == STAGES.index(cur) + 1


def add_history(item: dict, by: str, action: str, note: str = "", **extra) -> dict:
    item.setdefault("history", []).append({"at": _now(), "by": by, "action": action, "note": note, **extra})
    return item


# ---------- assistance requests ----------

ASSIST_FILE = "assist.json"
ASSIST_TYPES = ("missing", "food_water", "transport", "medical", "shelter", "other")


def add_assist(kind: str, people: int, note: str, place: dict, lat: float, lng: float, user: dict | None) -> dict:
    items = _load(ASSIST_FILE)
    a = {"id": "as-" + uuid.uuid4().hex[:6], "kind": "assist", "assist_type": kind if kind in ASSIST_TYPES else "other",
         "people": max(1, int(people or 1)), "note": note, "lat": lat, "lng": lng,
         "gn": place.get("gn"), "ds": place.get("ds"), "district": place.get("district"),
         "names_local": {k: place.get(k) for k in ("gn_si", "gn_ta", "ds_si", "ds_ta", "district_si", "district_ta")},
         "reported_by": (user or {}).get("id"), "taken_at": _now(), "stage": "new", "history": [],
         # someone missing goes to the top of the GN's list; it is never shown to the public
         "level": "red" if kind == "missing" else "amber"}
    add_history(a, (user or {}).get("name", "resident"), "submitted")
    items.append(a)
    _save(ASSIST_FILE, items)
    return a


def list_assist() -> list:
    return _load(ASSIST_FILE)


def update_assist(aid: str, **changes) -> dict | None:
    items = _load(ASSIST_FILE)
    for a in items:
        if a["id"] == aid:
            a.update(changes)
            _save(ASSIST_FILE, items)
            return a
    return None


# ---------- shelters / safety centres (GN-verified) ----------

SHELTER_FILE = "shelters.json"
DEMO_SHELTERS = [
    {"name": "Hatton Highlands College hall", "gn": "Hatton South", "ds": "Ambagamuwa Korale", "district": "Nuwara Eliya",
     "lat": 6.8935, "lng": 80.5962, "capacity": 150},
    {"name": "Badulla Central College", "gn": "Badulla", "ds": "Badulla", "district": "Badulla", "lat": 6.9895, "lng": 81.0560, "capacity": 300},
    {"name": "Hali-Ela temple premises", "gn": "Mahawattagama", "ds": "Hali-Ela", "district": "Badulla", "lat": 6.9530, "lng": 81.0320, "capacity": 120},
    {"name": "Kandy Kingswood College hall", "gn": "Katukele", "ds": "Gangawata Korale", "district": "Kandy", "lat": 7.2840, "lng": 80.6290, "capacity": 250},
    {"name": "Batticaloa Hindu College", "gn": "Puliyanthivu", "ds": "Manmunai North", "district": "Batticaloa", "lat": 7.7170, "lng": 81.6960, "capacity": 400},
]


def list_shelters() -> list:
    items = _load(SHELTER_FILE)
    if not items:
        items = [{**s, "id": f"s-demo{i}", "verified": True, "verified_by": "demo", "demo": True, "open": True}
                 for i, s in enumerate(DEMO_SHELTERS)]
        _save(SHELTER_FILE, items)
    return items


def add_shelter(name: str, lat: float, lng: float, capacity: int, place: dict, officer: str) -> dict:
    items = list_shelters()
    s = {"id": "s-" + uuid.uuid4().hex[:6], "name": name, "lat": lat, "lng": lng, "capacity": int(capacity or 0),
         "gn": place.get("gn"), "ds": place.get("ds"), "district": place.get("district"),
         "verified": True, "verified_by": officer, "verified_at": _now(), "open": True, "demo": False}
    items.append(s)
    _save(SHELTER_FILE, items)
    return s


def set_shelter_open(sid: str, is_open: bool, officer: str) -> None:
    items = list_shelters()
    for s in items:
        if s["id"] == sid:
            s["open"] = is_open
            s["updated_by"], s["updated_at"] = officer, _now()
    _save(SHELTER_FILE, items)


# ---------- GN notices (local warnings written by an officer) ----------

NOTICE_FILE = "notices.json"
NOTICE_KINDS = ("evacuate", "landslide", "flood", "road", "weather", "general")


def add_notice(kind: str, level: str, title: str, message: str, area: dict, officer: str) -> dict:
    items = _load(NOTICE_FILE)
    n = {"id": "n-" + uuid.uuid4().hex[:6], "kind": kind if kind in NOTICE_KINDS else "general",
         "level": level if level in ("red", "amber", "yellow", "advisory") else "advisory",
         "title": title.strip(), "message": message.strip(), "area": area, "by": officer,
         "at": _now(), "active": True}
    items.append(n)
    _save(NOTICE_FILE, items)
    return n


def list_notices(active_only: bool = True) -> list:
    return [n for n in _load(NOTICE_FILE) if n.get("active") or not active_only]


def end_notice(nid: str, officer: str) -> None:
    items = _load(NOTICE_FILE)
    for n in items:
        if n["id"] == nid:
            n["active"], n["ended_by"], n["ended_at"] = False, officer, _now()
    _save(NOTICE_FILE, items)


def notice_applies(n: dict, place: dict) -> bool:
    a = n.get("area") or {}
    level = a.get("level", "district")
    name = (a.get("name") or "").lower()
    return name in ("sri lanka", "all") or (place.get(level) or "").lower() == name


# ---------- DMC situation report (Gemini + Google Search, cached) ----------

SITUATION_FILE = "situation_v2.json"     # v2 (17 Dec): 7-day window, keeps the last good report
SITUATION_DAYS = 7
SITUATION_SECONDS = 60 * 60
DEMO_SITUATION = {
    "event": "Cyclone Kaani", "as_of": "2026-12-09", "issuer": "Disaster Management Centre (via News 1st)",
    "people_affected": 23713, "missing": 1, "deaths": None, "houses_damaged": 252,
    "safety_centres": 42, "people_in_centres": 2412,
    "districts": ["Batticaloa", "Trincomalee", "Ampara", "Anuradhapura", "Gampaha", "Hambantota", "Jaffna", "Kandy",
                  "Mannar", "Matara", "Monaragala", "Nuwara Eliya", "Ratnapura", "Matale"],
    "worst": "Batticaloa", "source": "newsfirst.lk", "source_url": "https://www.newsfirst.lk", "demo": True,
}


def situation(fresh: bool = False, demo: bool = False) -> dict | None:
    if demo:
        return dict(DEMO_SITUATION)
    from core import bg
    cache = _load(SITUATION_FILE) or {}
    if isinstance(cache, dict) and cache.get("at") and not fresh and time.time() - cache["at"] < SITUATION_SECONDS:
        return cache.get("item")
    if bg.FAST.get() and not fresh:
        bg.run_once("situation", situation, True)
        return cache.get("item") if isinstance(cache, dict) else None
    try:
        from google.genai import types
        from core import ai
        from core.news import _match_source, _web_sources
        prompt = (
            f"Today is {date.today().isoformat()}. Find the LATEST Disaster Management Centre (DMC) Sri Lanka situation "
            f"report about floods, landslides, cyclones or severe weather from the last {SITUATION_DAYS} days. Return ONLY one JSON object:\n"
            f'{{"event": "name or cause", "as_of": "YYYY-MM-DD", "people_affected": int, "deaths": int|null, '
            f'"missing": int|null, "houses_damaged": int|null, "safety_centres": int|null, "people_in_centres": int|null, '
            f'"districts": ["affected districts in English"], "worst": "district", "source": "site name"}}\n'
            f"Only numbers from the search results. If there is no recent report, return {{}}.")
        r = ai._call_gemini(prompt, config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]))
        m = re.search(r"\{.*\}", r.text or "", re.S)
        item = json.loads(m.group(0)) if m else {}
        url = _match_source(item, _web_sources(r)) if item else None
        item = {**item, "source_url": url, "issuer": "Disaster Management Centre", "demo": False} if item and url else None
    except Exception as e:
        print(f"situation: failed ({type(e).__name__}: {e})", file=sys.stderr)
        item = None
    if not item:                       # nothing new found (or Gemini busy): keep the last real report while it is recent
        old = cache.get("item") or cache.get("last_good") if isinstance(cache, dict) else None
        item = old if _recent(old) else None
    DATA.mkdir(parents=True, exist_ok=True)
    write_json((DATA / SITUATION_FILE), {"at": time.time(), "item": item,
                                         "last_good": item or (cache.get("last_good") if isinstance(cache, dict) else None)})
    return item


def _recent(item: dict | None) -> bool:
    """A situation report is shown for SITUATION_DAYS after its own date (it carries that date on screen)."""
    try:
        return bool(item) and (date.today() - date.fromisoformat(str(item.get("as_of"))[:10])).days <= SITUATION_DAYS
    except ValueError:
        return False


# ---------- trip check ----------

def _to_xy(lat, lng, lat0):
    return (lng * 111.32 * math.cos(math.radians(lat0)), lat * 110.57)


def dist_to_segment_km(p, a, b) -> float:
    lat0 = (a[0] + b[0]) / 2
    px, py = _to_xy(*p, lat0)
    ax, ay = _to_xy(*a, lat0)
    bx, by = _to_xy(*b, lat0)
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy or 1e-9
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def route_places(a, b, every_km: float = 3.0) -> list[dict]:
    """GN/DS/district along the straight line from a to b (sampled every few km), in order, no repeats."""
    from core.geo import distance_km, find_gn
    n = max(2, int(distance_km(a[0], a[1], b[0], b[1]) / every_km) + 1)
    out, seen = [], set()
    for i in range(n + 1):
        f = i / n
        g = find_gn(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        key = (g.get("district"), g.get("ds"))
        if g.get("district") and key not in seen and "demo spot" not in (g.get("source") or ""):
            seen.add(key)
            out.append(g)
    return out
