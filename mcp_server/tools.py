"""What the GeoCrack hazard service answers. Plain Python, so it can be tested without the MCP library.

It reads one public address of the GeoCrack app (/api/hazards_public): hazards a GN officer has confirmed. It cannot
write, sign in, or see a reporter, a photo, a phone number or an officer's note.
"""
from __future__ import annotations

import json
import math
import os
import time
import urllib.parse
import urllib.request

APP = os.getenv("GEOCRACK_URL", "https://geocrack-816890332615.asia-south1.run.app").rstrip("/")
LANGS = ("en", "si", "ta")
MAX_KM = 300

# Only these leave the service. The officer's free text is left out on purpose: it can hold a name or a number.
FIELDS = ("id", "type", "blockage", "status", "place", "lat", "lng", "updated", "maps")
NOTE = ("Only hazards that a government officer has confirmed are listed. An empty list does not mean that a road or a "
        "slope is safe. In danger, call 117 (Disaster Management Centre).")

_cache: dict[str, tuple[float, list]] = {}


def _fetch(lang: str) -> list[dict]:
    """The public list, kept for 15 seconds so that many questions do not load the app."""
    at, rows = _cache.get(lang, (0.0, []))
    if time.time() - at < 15:
        return rows
    url = f"{APP}/api/hazards_public?{urllib.parse.urlencode({'lang': lang})}"
    with urllib.request.urlopen(url, timeout=15) as r:
        rows = json.load(r)
    _cache[lang] = (time.time(), rows)
    return rows


def _km(a: float, b: float, c: float, d: float) -> float:
    p, q = math.radians(a), math.radians(c)
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def confirmed_hazards(lat: float, lng: float, radius_km: float = 20, lang: str = "en", fetch=_fetch) -> dict:
    """Road hazards confirmed by an officer within `radius_km` of a point, nearest first."""
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValueError("lat must be -90 to 90 and lng -180 to 180")
    if not 0 < radius_km <= MAX_KM:
        raise ValueError(f"radius_km must be above 0 and at most {MAX_KM}")
    if lang not in LANGS:
        raise ValueError("lang must be en, si or ta")
    out = []
    for h in fetch(lang):
        if h.get("test") or h.get("lat") is None or h.get("status") not in ("verified", "clearing"):
            continue
        d = _km(lat, lng, h["lat"], h["lng"])
        if d <= radius_km:
            out.append({**{k: (h.get("blockage_text") or h.get("blockage")) if k == "blockage" else h.get(k) for k in FIELDS},
                        "distance_km": round(d, 1)})
    out.sort(key=lambda h: h["distance_km"])
    return {"hazards": out[:50], "found": len(out), "note": NOTE}
