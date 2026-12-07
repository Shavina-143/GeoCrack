"""BimSanna - road hazards: "traffic ahead - earth slip" (owner: Haritha).

Google Maps shows that a road is slow. BimSanna says WHY, and only after a GN checks it.

Flow (nothing reaches the public before the GN verifies it):
    reported (by a resident)  -> GN: verify   -> verified  -> clearing -> cleared
                              -> GN: dismiss  -> dismissed (with a reason, never public)

    report_hazard(image_bytes, lat, lng, user=None, note=None, mime_type=...) -> hazard
    list_hazards(status=None)                      GN queue (newest first)
    verify_hazard(id, officer) / start_clearing(id, officer) / mark_cleared(id, officer, note)
    dismiss_hazard(id, officer, reason)
    public_hazards(now=None)        what the public feed/map shows (verified/clearing, < 24 h old;
                                    cleared, < 6 h old so people see it is open again)
    hazards_near(lat, lng, km=20)   "Traffic ahead" alerts for someone at lat/lng
    maps_link(h)                    open the spot in Google Maps (live traffic, other routes)

Stored in data/hazards.json.
"""

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from core import ai
from core.geo import distance_km, find_gn

HAZARDS_FILE = Path("data") / "hazards.json"
EXPIRE_HOURS = 24        # verified hazard disappears unless the GN updates it
CLEARED_SHOW_HOURS = 6   # "road cleared" stays visible this long


def _load() -> list[dict]:
    try:
        return json.loads(HAZARDS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save(items: list[dict]) -> None:
    HAZARDS_FILE.parent.mkdir(exist_ok=True)
    HAZARDS_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def report_hazard(image_bytes: bytes, lat: float, lng: float, user: dict | None = None,
                  note: str | None = None, mime_type: str = "image/jpeg",
                  photo_path: str | None = None, road: str = "") -> dict:
    """Gemini classifies the photo; the hazard waits in the GN queue as 'reported'."""
    ai_result = ai.check_road_hazard(image_bytes, mime_type)
    where = find_gn(lat, lng)
    h = {
        "id": "h-" + uuid.uuid4().hex[:6],
        "lat": lat, "lng": lng, "road": road,
        "gn": where.get("gn"), "ds": where.get("ds"), "district": where.get("district"),
        "hazard_type": ai_result.get("hazard_type"), "blockage": ai_result.get("blockage"),
        "ai": ai_result, "note": note, "photo_path": photo_path,
        "reported_by": (user or {}).get("id"), "reporter_home_gn": (user or {}).get("home_gn"),
        "status": "reported", "history": [{"at": _now(), "status": "reported", "by": "resident"}],
        "created_at": _now(), "updated_at": _now(),
    }
    items = _load()
    items.append(h)
    _save(items)
    return h


def _change(hazard_id: str, status: str, officer: str, **extra) -> dict:
    items = _load()
    for h in items:
        if h["id"] == hazard_id:
            h["status"] = status
            h["updated_at"] = _now()
            h.update(extra)
            h["history"].append({"at": h["updated_at"], "status": status, "by": officer, **extra})
            _save(items)
            return h
    raise KeyError(f"No hazard with id {hazard_id}")


def verify_hazard(hazard_id, officer, blockage=None):
    return _change(hazard_id, "verified", officer, **({"blockage": blockage} if blockage else {}))


def start_clearing(hazard_id, officer):
    return _change(hazard_id, "clearing", officer)


def mark_cleared(hazard_id, officer, note=""):
    return _change(hazard_id, "cleared", officer, gn_note=note)


def dismiss_hazard(hazard_id, officer, reason):
    return _change(hazard_id, "dismissed", officer, dismiss_reason=reason)


def list_hazards(status: str | None = None) -> list[dict]:
    items = [h for h in _load() if status is None or h["status"] == status]
    return sorted(items, key=lambda h: h["updated_at"], reverse=True)


def public_hazards(now: datetime | None = None) -> list[dict]:
    """Only GN-checked hazards, and only while they are fresh."""
    now = now or datetime.now()
    out = []
    for h in _load():
        age = now - datetime.fromisoformat(h["updated_at"])
        if h["status"] in ("verified", "clearing") and age <= timedelta(hours=EXPIRE_HOURS):
            out.append(h)
        elif h["status"] == "cleared" and age <= timedelta(hours=CLEARED_SHOW_HOURS):
            out.append(h)
    order = {"completely_blocked": 0, "one_lane_blocked": 1, "passable_with_caution": 2}
    return sorted(out, key=lambda h: (h["status"] == "cleared", order.get(h.get("blockage"), 3)))


def hazards_near(lat: float, lng: float, km: float = 20, now: datetime | None = None) -> list[dict]:
    """'Traffic ahead' alerts: public hazards within km, nearest first, with distance_km added."""
    out = []
    for h in public_hazards(now):
        d = distance_km(lat, lng, h["lat"], h["lng"])
        if d <= km:
            out.append({**h, "distance_km": round(d, 1)})
    return sorted(out, key=lambda h: h["distance_km"])


def maps_link(h: dict) -> str:
    """Google Maps at the hazard (people see live traffic and other routes there)."""
    return f"https://www.google.com/maps/search/?api=1&query={h['lat']},{h['lng']}"
