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

from core.safe_json import one_at_a_time, read_json, write_json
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


# The four steps every reporter sees: Submitted -> Assigned -> Dispatched -> Resolved.
TRACK = ("submitted", "assigned", "dispatched", "resolved")


def track(item: dict) -> dict:
    """Where a report stands, in four steps. "Dispatched" is shown only when an officer has written down who was sent;
    a report that was closed as not confirmed says so instead of "Resolved"."""
    if "hazard_type" in item:                                    # road hazard
        st = item.get("status")
        closed = st == "dismissed"
        step = {"reported": 0, "verified": 1, "clearing": 2 if item.get("team") else 1, "cleared": 3, "dismissed": 3}.get(st, 0)
        note = "trk_team" if step == 2 else "trk_clearing" if st == "clearing" else ""
        who = item.get("team") or ""
    else:
        st = stage_of(item)
        closed = bool(item.get("dismissed"))
        sent = bool(item.get("assigned_to")) and st in ("action", "monitoring")
        step = 3 if st == "resolved" else 2 if sent else 1 if st in ("verification", "action", "monitoring") else 0
        note = "trk_watching" if st == "monitoring" else "trk_team" if sent else ""
        who = item.get("assigned_to") or ""
        if item.get("info_request") and not item["info_request"].get("answered") and step < 3:
            note = "cs_info"
    at = {"submitted": item.get("taken_at") or item.get("created_at")}
    for h in item.get("history") or []:
        k = {"verified": "assigned", "clearing": "dispatched", "cleared": "resolved", "dismissed": "resolved",
             "moved:verification": "assigned", "moved:action": "dispatched", "moved:resolved": "resolved"}.get(h.get("status") or h.get("action"))
        if k:
            at[k] = h.get("at")
    return {"step": step, "closed": closed, "note": note, "who": who if step == 2 else "", "at": at}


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
ASSIST_TYPES = ("tremor", "missing", "food_water", "transport", "medical", "shelter", "other",
                "emergency", "sign_seen")    # the last two: entered by a GN officer from a phone call
TREMOR_ANSWERS = {"strength": ("weak", "strong", "fell"), "damage": ("none", "cracks", "house"), "action": ("stayed", "outside")}
TREMOR_GROUP_MINUTES = 60      # tremor reports within an hour of each other in one GN division are one event
TREMOR_SHOW_HOURS = 24


@one_at_a_time(DATA / ASSIST_FILE)
def add_assist(kind: str, people: int, note: str, place: dict, lat: float, lng: float, user: dict | None,
               tremor: dict | None = None, extra: dict | None = None) -> dict:
    items = _load(ASSIST_FILE)
    a = {"id": "as-" + uuid.uuid4().hex[:6], "kind": "assist", "assist_type": kind if kind in ASSIST_TYPES else "other",
         "people": max(1, int(people or 1)), "note": note, "lat": lat, "lng": lng,
         "gn": place.get("gn"), "ds": place.get("ds"), "district": place.get("district"),
         "names_local": {k: place.get(k) for k in ("gn_si", "gn_ta", "ds_si", "ds_ta", "district_si", "district_ta")},
         "reported_by": (user or {}).get("id"), "taken_at": _now(), "stage": "new", "history": [],
         # someone missing goes to the top of the GN's list; it is never shown to the public
         "level": "red" if kind in ("missing", "emergency") else "amber"}
    if a["assist_type"] == "tremor":
        # "I felt a tremor": three answers, checked against fixed choices. GeoCrack never decides
        # anything from them; the GN reads them and decides. A damaged house goes to the top.
        t = tremor or {}
        a["tremor"] = {k: (t.get(k) if t.get(k) in ok else ok[0]) for k, ok in TREMOR_ANSWERS.items()}
        a["level"] = "red" if a["tremor"]["damage"] == "house" else "amber"
    a.update({k: v for k, v in (extra or {}).items() if v not in (None, "")})
    add_history(a, a.get("entered_by") or (user or {}).get("name", "resident"),
                "entered_by_officer" if a.get("entered_by") else "submitted")
    items.append(a)
    _save(ASSIST_FILE, items)
    return a


def list_assist() -> list:
    return _load(ASSIST_FILE)


@one_at_a_time(DATA / ASSIST_FILE)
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
CHECK_FRESH_H = 12             # a centre nobody has checked for longer than this is shown with a warning, never hidden
DEMO_SHELTERS = [
    {"name": "Hatton Highlands College hall", "gn": "Hatton South", "ds": "Ambagamuwa Korale", "district": "Nuwara Eliya",
     "lat": 6.8935, "lng": 80.5962, "capacity": 150},
    {"name": "Badulla Central College", "gn": "Badulla", "ds": "Badulla", "district": "Badulla", "lat": 6.9895, "lng": 81.0560, "capacity": 300},
    {"name": "Hali-Ela temple premises", "gn": "Mahawattagama", "ds": "Hali-Ela", "district": "Badulla", "lat": 6.9530, "lng": 81.0320, "capacity": 120},
    {"name": "Kandy Kingswood College hall", "gn": "Katukele", "ds": "Gangawata Korale", "district": "Kandy", "lat": 7.2840, "lng": 80.6290, "capacity": 250},
    {"name": "Batticaloa Hindu College", "gn": "Puliyanthivu", "ds": "Manmunai North", "district": "Batticaloa", "lat": 7.7170, "lng": 81.6960, "capacity": 400},
]


@one_at_a_time(DATA / SHELTER_FILE)
def list_shelters() -> list:
    items = _load(SHELTER_FILE)
    if not items:
        items = [{**s, "id": f"s-demo{i}", "verified": True, "verified_by": "demo", "demo": True, "open": True}
                 for i, s in enumerate(DEMO_SHELTERS)]
        _save(SHELTER_FILE, items)
    return items


@one_at_a_time(DATA / SHELTER_FILE)
def add_shelter(name: str, lat: float, lng: float, capacity: int, place: dict, officer: str) -> dict:
    items = list_shelters()
    s = {"id": "s-" + uuid.uuid4().hex[:6], "name": name, "lat": lat, "lng": lng, "capacity": int(capacity or 0),
         "gn": place.get("gn"), "ds": place.get("ds"), "district": place.get("district"),
         "verified": True, "verified_by": officer, "verified_at": _now(), "open": True, "demo": False,
         "checked_by": officer, "checked_at": _now()}
    items.append(s)
    _save(SHELTER_FILE, items)
    return s


@one_at_a_time(DATA / SHELTER_FILE)
def check_shelter(sid: str, officer: str, is_open: bool | None = None) -> dict | None:
    """An officer opened or closed a centre, or (is_open=None) looked and it is still as shown."""
    items = list_shelters()
    s = next((x for x in items if x["id"] == sid), None)
    if s:
        if is_open is not None and is_open != s.get("open"):
            s.update(open=is_open, updated_by=officer, updated_at=_now())
        s.update(checked_by=officer, checked_at=_now())
        _save(SHELTER_FILE, items)
    return s


def checked_hours(s: dict, now: datetime | None = None) -> int | None:
    """Whole hours since an officer last checked this centre; None if that is not known."""
    at = s.get("checked_at") or s.get("updated_at") or s.get("verified_at")      # older records have no checked_at
    try:
        return max(0, int(((now or datetime.now()) - datetime.fromisoformat(at)).total_seconds() // 3600))
    except (TypeError, ValueError):
        return None


def check_is_old(s: dict, now: datetime | None = None) -> bool:
    h = checked_hours(s, now)
    return h is None or h >= CHECK_FRESH_H


def is_demo_shelter(name: str) -> bool:
    """The made-up examples the app starts with. They may be shown, but never used in a warning."""
    n = name.strip().lower()
    mine = [s for s in list_shelters() if s["name"].strip().lower() == n]
    return n in {s["name"].lower() for s in DEMO_SHELTERS} and all(s.get("demo") for s in mine)


def tremor_groups(items: list[dict], now: datetime | None = None) -> list[dict]:
    """Tremor reports of the last day, grouped per GN division: reports less than an hour apart are one event.
    Newest event first. Only counts and times: the GN decides what it means."""
    now = now or datetime.now()
    rows = []
    for a in items:
        if a.get("assist_type") != "tremor":
            continue
        try:
            at = datetime.fromisoformat(a["taken_at"])
        except (KeyError, ValueError):
            continue
        if (now - at).total_seconds() <= TREMOR_SHOW_HOURS * 3600:
            rows.append((at, a))
    rows.sort(key=lambda x: x[0])
    groups: list[dict] = []
    for at, a in rows:
        key = (a.get("gn") or "", a.get("ds") or "")
        g = next((g for g in groups if g["key"] == key and (at - g["_last"]).total_seconds() <= TREMOR_GROUP_MINUTES * 60), None)
        if not g:
            g = {"key": key, "gn": key[0], "ds": key[1], "district": a.get("district") or "", "count": 0,
                 "strong": 0, "damage": 0, "first": at, "_last": at, "ids": []}
            groups.append(g)
        t = a.get("tremor") or {}
        g["count"] += 1
        g["strong"] += t.get("strength") in ("strong", "fell")
        g["damage"] += t.get("damage") in ("cracks", "house")
        g["_last"] = at
        g["ids"].append(a["id"])
    out = [{**{k: v for k, v in g.items() if k not in ("key", "_last", "first")},
            "first_at": g["first"].isoformat(timespec="minutes"), "last_at": g["_last"].isoformat(timespec="minutes")}
           for g in groups]
    return sorted(out, key=lambda g: g["last_at"], reverse=True)


# ---------- many reports about one event ----------

AREA_GROUP_KM = 1.0            # ... and less than 1 km from the first one: half of the hill divisions are larger than 1.9 km2
AREA_GROUP_HOURS = 6           # open reports from one GN division less than 6 hours apart are one event
_LEVEL_RANK = {"red": 0, "amber": 1, "yellow": 2, "green": 3}


def _close(a: dict, b: dict) -> bool:
    """Within AREA_GROUP_KM. A report without a place on the map (phoned in) still joins its GN division's group."""
    if None in (a.get("lat"), a.get("lng"), b.get("lat"), b.get("lng")):
        return True
    from core.geo import distance_km
    return distance_km(a["lat"], a["lng"], b["lat"], b["lng"]) <= AREA_GROUP_KM


def area_groups(rows: list[tuple[dict, dict]], hours: float = AREA_GROUP_HOURS) -> list[dict]:
    """rows: (stored item, board card). Groups open crack reports, emergencies and help requests
    (not tremors, which have their own grouping) per GN division, time and distance: two slopes at the
    two ends of a large division are two events.

    Each report keeps its own card and its own status: the group only tells the GN how many
    people are seeing the same thing, so one fake cannot look like seven real ones, and seven
    real ones are not missed. Returns groups of 2 or more; marks every member card with
    group_id, group_size and corroborated_by (reports from OTHER people or devices)."""
    open_rows = []
    for item, card in rows:
        if card.get("stage") == "resolved" or item.get("assist_type") == "tremor":
            continue
        try:
            at = datetime.fromisoformat(item.get("taken_at") or "")
        except ValueError:
            continue
        open_rows.append((at, item, card))
    open_rows.sort(key=lambda x: x[0])
    groups: list[dict] = []
    for at, item, card in open_rows:
        gn = item.get("gn") or ""
        if not gn:
            continue
        g = next((g for g in groups if g["gn"] == gn and (at - g["_last"]).total_seconds() <= hours * 3600
                  and _close(g["_at"], item)), None)
        if not g:
            g = {"gn": gn, "ds": item.get("ds") or "", "district": item.get("district") or "",
                 "_at": item, "_first": at, "_last": at, "members": [], "who": set(), "photos": 0, "kinds": {}}
            groups.append(g)
        g["_last"] = at
        g["members"].append(card)
        g["who"].add(item.get("reported_by") or item.get("device") or item["id"])
        g["photos"] += bool(item.get("photo_path"))
        kind = card.get("kind") or "report"
        g["kinds"][kind] = g["kinds"].get(kind, 0) + 1
    out = []
    for g in groups:
        if len(g["members"]) < 2:
            continue
        gid = "g-" + g["members"][0]["id"]
        worst = min((c.get("level") or "amber" for c in g["members"]), key=lambda lv: _LEVEL_RANK.get(lv, 4))
        people = len(g["who"])
        for c in g["members"]:
            c["group_id"], c["group_size"] = gid, len(g["members"])
            c["corroborated_by"] = people - 1
        out.append({"id": gid, "gn": g["gn"], "ds": g["ds"], "district": g["district"],
                    "count": len(g["members"]), "people": people, "photos": g["photos"], "kinds": g["kinds"],
                    "worst": worst, "ids": [c["id"] for c in g["members"]],
                    "first_at": g["_first"].isoformat(timespec="minutes"),
                    "last_at": g["_last"].isoformat(timespec="minutes")})
    return sorted(out, key=lambda g: (_LEVEL_RANK.get(g["worst"], 4), -g["count"], -datetime.fromisoformat(g["last_at"]).timestamp()))


# ---------- GN notices (local warnings written by an officer) ----------

NOTICE_FILE = "notices.json"
NOTICE_KINDS = ("evacuate", "tremor", "landslide", "flood", "road", "weather", "general")


@one_at_a_time(DATA / NOTICE_FILE)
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


@one_at_a_time(DATA / NOTICE_FILE)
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


# The last DMC situation report a person on the team checked by hand (13 Dec 2026, 6 a.m., reported by Xinhua).
# Shown in demo and live mode alike while it is recent; a newer report found by the live search replaces it.
CHECKED_SITUATION = {
    "event": "Cyclone Kaani", "as_of": "2026-12-13", "issuer": "Disaster Management Centre (via Xinhua)",
    "people_affected": 90410, "families": 27882, "districts_count": 23, "deaths": 1, "injured": 10,
    "missing": None, "houses_damaged": 1363, "safety_centres": 85, "people_in_centres": 9223,
    "districts": [], "worst": "", "source": "Xinhua",
    "source_url": "https://english.news.cn/asiapacific/20261213/f3b47d42f86845c796256cc9ba9ce585/c.html",
    "demo": False, "checked": True,
}


def situation(fresh: bool = False, demo: bool = False) -> dict | None:
    """The latest DMC situation report. The demo switch does not change it: demo only swaps the rain."""
    item = _situation_live(fresh)
    if item and (item.get("as_of") or "") >= CHECKED_SITUATION["as_of"]:
        return item
    return dict(CHECKED_SITUATION) if _recent(CHECKED_SITUATION) else item


def _situation_live(fresh: bool = False) -> dict | None:
    from core import bg
    cache = _load(SITUATION_FILE) or {}
    if isinstance(cache, dict) and cache.get("at") and not fresh and time.time() - cache["at"] < SITUATION_SECONDS:
        return cache.get("item")
    if bg.FAST.get() and not fresh:
        bg.run_once("situation", _situation_live, True)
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
