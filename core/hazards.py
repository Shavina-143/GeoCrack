"""GeoCrack - road hazards: "traffic ahead - earth slip" (owner: Haritha).

Google Maps shows that a road is slow. GeoCrack says WHY, and only after a GN checks it.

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

from core.safe_json import read_json, update_json, write_json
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
        return read_json(HAZARDS_FILE, [])
    except (OSError, ValueError):
        return []


def _save(items: list[dict]) -> None:
    HAZARDS_FILE.parent.mkdir(exist_ok=True)
    write_json(HAZARDS_FILE, items)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def create_hazard(lat: float, lng: float, user: dict | None = None, note: str | None = None,
                  photo_path: str | None = None, road: str = "", resident_type: str = "",
                  resident_blockage: str = "", client_ref: str = "") -> dict:
    """Save the road report BEFORE any AI check. What the resident ticked is kept in its own
    fields (resident_type / resident_blockage) that nothing else ever overwrites."""
    from core import assessment as A
    where = find_gn(lat, lng)
    h = {
        "id": "h-" + uuid.uuid4().hex[:6],
        "lat": lat, "lng": lng, "road": road,
        "gn": where.get("gn"), "ds": where.get("ds"), "district": where.get("district"),
        # working classification: what the resident said, until the AI or the GN adds more
        "hazard_type": resident_type or None, "blockage": resident_blockage or None,
        "resident_type": resident_type or None, "resident_blockage": resident_blockage or None,
        "ai": None, "note": note, "photo_path": photo_path, "client_ref": client_ref or None,
        "reported_by": (user or {}).get("id"), "reporter_home_gn": (user or {}).get("home_gn"),
        "status": "reported", "history": [{"at": _now(), "status": "reported", "by": "resident"}],
        "created_at": _now(), "updated_at": _now(), **A.pending(),
    }
    update_json(HAZARDS_FILE, [], lambda items: (items or []) + [h])
    return h


def assess_hazard(hazard_id: str, image_bytes: bytes, mime_type: str = "image/jpeg") -> dict:
    """Ask Gemini what the photo shows. If Gemini fails the report stays, marked for the GN."""
    from core import assessment as A
    try:
        ai_result = ai.check_road_hazard(image_bytes, mime_type)
        ok = True
    except Exception as e:   # quota, timeout, network: keep the report; the GN decides from the photo
        ai_result = {"hazard_type": None, "blockage": None, "confidence": None, "evidence": "",
                     "ai_unavailable": True, "ai_error": str(e)[:200]}
        ok = False
    out = {}

    def apply(items):
        for h in items or []:
            if h["id"] == hazard_id:
                h["ai"] = ai_result
                if ok:
                    h.update({k: v for k, v in A.from_ai().items()})
                    # AI fills the working fields only while the GN has not decided yet;
                    # the resident's own ticks stay in resident_type / resident_blockage.
                    if h.get("status") == "reported":
                        if ai_result.get("hazard_type") not in (None, "", "none", "other"):
                            h["hazard_type"] = ai_result["hazard_type"]
                        elif not h.get("hazard_type"):
                            h["hazard_type"] = ai_result.get("hazard_type")
                        if ai_result.get("blockage") and not h.get("resident_blockage"):
                            h["blockage"] = ai_result["blockage"]
                        elif not h.get("blockage"):
                            h["blockage"] = ai_result.get("blockage")
                else:
                    fb = A.fallback(ai_result["ai_error"])
                    fb.pop("level")
                    h.update(fb)
                h["updated_at"] = _now()
                out.update(h)
        return items or []
    update_json(HAZARDS_FILE, [], apply)
    return out


def report_hazard(image_bytes: bytes, lat: float, lng: float, user: dict | None = None,
                  note: str | None = None, mime_type: str = "image/jpeg",
                  photo_path: str | None = None, road: str = "") -> dict:
    """Save first, then check (kept for older callers)."""
    h = create_hazard(lat, lng, user=user, note=note, photo_path=photo_path, road=road)
    return assess_hazard(h["id"], image_bytes, mime_type) or h


def _change(hazard_id: str, status: str, officer: str, **extra) -> dict:
    from core import assessment as A
    out = {}

    def apply(items):
        for h in items or []:
            if h["id"] == hazard_id:
                h["status"] = status
                h["updated_at"] = _now()
                h.update(extra)
                if status in ("verified", "dismissed") and h.get("verification_status") != A.VERIFIED:
                    h.update({"assessment_source": A.MANUAL, "verification_status": A.VERIFIED,
                              "reviewed_by": officer, "reviewed_at": h["updated_at"]})
                h["history"].append({"at": h["updated_at"], "status": status, "by": officer, **extra})
                out.update(h)
        return items or []
    update_json(HAZARDS_FILE, [], apply)
    if not out:
        raise KeyError(f"No hazard with id {hazard_id}")
    return out


def verify_hazard(hazard_id, officer, blockage=None):
    # the GN's own choice is also kept apart (verified_blockage); the resident's ticks stay as they were
    return _change(hazard_id, "verified", officer, **({"blockage": blockage, "verified_blockage": blockage} if blockage else {}))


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
    if h.get("lat") is None:      # confirmed from the news: no exact point, search the road name
        from urllib.parse import quote
        return "https://www.google.com/maps/search/?api=1&query=" + quote(f"{h.get('road', '')} {h.get('district', '')} Sri Lanka")
    return f"https://www.google.com/maps/search/?api=1&query={h['lat']},{h['lng']}"
