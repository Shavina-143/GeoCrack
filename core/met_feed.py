"""core/met_feed.py - official warnings read straight from the Department of Meteorology (owner: Haritha).

meteo.gov.lk publishes its active warnings as JSON (the same list its home page shows):
    https://meteo.gov.lk/api/warnings/public
Each warning has a level ("Red – Take Action", "Amber – Be Prepared", ...), a type (Thunderstorm,
Heavy Rain, Marine, ...), a validity period, the districts it names, and the full text in English,
Sinhala and Tamil written by the Department. No Gemini call and no quota is needed.

to_items() turns the feed into GeoCrack's warning items (same shape as core/official_warnings):
    - the Department's own Sinhala and Tamil text is kept, so nothing is machine translated
    - district and DS names are matched against the Survey Department list GeoCrack already uses
    - expired or unpublished warnings are dropped
    - marine (sea area) warnings are listed for the whole island but never "for your area" on land
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

FEED_URL = "https://meteo.gov.lk/api/warnings/public"
SITE_URL = "https://meteo.gov.lk"
ISSUER = "Department of Meteorology"
LANGS = {"en": "English", "si": "Sinhala", "ta": "Tamil"}
TIMEOUT_S = 8

# The Department's warning types -> GeoCrack hazards (checked in this order; first match wins).
_TYPE_HAZARD = (
    ("marine", "marine"), ("sea", "marine"),
    ("cyclone", "cyclone"), ("depression", "cyclone"), ("low pressure", "cyclone"),
    ("flood", "flood"), ("landslide", "landslide"),
    ("thunder", "lightning"), ("lightning", "lightning"),
    ("rain", "heavy_rain"), ("precipitation", "heavy_rain"), ("shower", "heavy_rain"),
    ("wind", "strong_wind"), ("gust", "strong_wind"),
)
_ISLAND_WIDE = ("whole island", "island-wide", "islandwide", "all districts", "entire country", "all provinces")


def fetch(timeout: float = TIMEOUT_S) -> list[dict]:
    """The raw feed. Raises on any network or format problem (the caller falls back).

    For tests and offline rehearsals, GEOCRACK_MET_FEED_FILE can point to a saved copy of the feed.
    """
    saved = os.getenv("GEOCRACK_MET_FEED_FILE")
    if saved:
        return json.loads(Path(saved).read_text(encoding="utf-8"))
    req = urllib.request.Request(FEED_URL, headers={"User-Agent": "GeoCrack/1.0 (landslide early warning)",
                                                    "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    if not isinstance(data, list):
        raise ValueError("Met feed: expected a list")
    return data


def _level(s: str) -> str:
    s = (s or "").lower()
    for word, lv in (("red", "red"), ("amber", "amber"), ("orange", "amber"), ("yellow", "yellow")):
        if s.startswith(word) or f" {word}" in s:
            return lv
    return "advisory"


def _hazard(w: dict) -> str:
    text = f"{w.get('type', '')} {((w.get('content') or {}).get('English') or {}).get('title', '')}".lower()
    for word, hz in _TYPE_HAZARD:
        if word in text:
            return hz
    return "heavy_rain" if "rain" in text else "strong_wind" if "wind" in text else "advisory"


def _plain(fragment: str) -> str:
    """HTML from the feed -> plain text with paragraph breaks."""
    s = re.sub(r"(?i)<\s*(br|/p|/li|/ul)\s*/?>", "\n", fragment or "")
    s = re.sub(r"(?i)<\s*li[^>]*>", "\n• ", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = s.replace("​", "")
    lines = [re.sub(r"[ \t]+", " ", x).strip() for x in s.split("\n")]
    return "\n".join(x for x in lines if x)


def _split(details: str) -> tuple[str, list[str]]:
    """(the warning itself, the advice bullets)."""
    text = _plain(details)
    summary = [ln for ln in text.split("\n") if not ln.startswith("•")]
    advice = [ln[1:].strip() for ln in text.split("\n") if ln.startswith("•")]
    # drop the "Residents are advised to:" style lead-in line before the bullets
    if advice and summary and summary[-1].rstrip().endswith(":"):
        summary = summary[:-1]
    return "\n".join(summary).strip(), advice


def _key(s: str) -> str:
    """Spelling-tolerant key: 'Thanamalwila' and 'Tanamalwila', 'Welimada DS' and 'Welimada' match."""
    s = re.sub(r"\b(district|districts|province|provinces|ds|divisions?|divisional secretariat|secretariat|"
               r"korale|pattu|and|the|of|areas?)\b", " ", (s or "").lower())
    s = re.sub(r"[^a-z]", "", s)
    for a, b in (("th", "t"), ("dh", "d"), ("bh", "b"), ("v", "w"), ("aa", "a"), ("ee", "i"), ("ii", "i"),
                 ("oo", "u"), ("uu", "u"), ("y", "i")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def _place_names() -> dict:
    """Survey Department names by spelling-tolerant key, and which district each DS division is in."""
    from core.geo import places_tree
    out = {"provinces": {}, "districts": {}, "ds": {}, "ds_district": {}}
    for p in places_tree()["provinces"]:
        out["provinces"][_key(p["en"])] = p["en"]
        for d in p["districts"]:
            out["districts"][_key(d["en"])] = d["en"]
            for x in d["ds"]:
                out["ds"].setdefault(_key(x["en"]), x["en"])
                out["ds_district"].setdefault(x["en"], d["en"])
    return out


def _areas(w: dict, names: dict) -> dict:
    """Provinces, districts and DS divisions the warning names.

    A district named on its own ("Colombo", or "all DS divisions in Colombo") counts as the whole district.
    A district named only as the place of named DS divisions ("Haldummulla and Haputale in Badulla")
    counts as just those DS divisions.
    """
    en = (w.get("content") or {}).get("English") or {}
    pieces = [w.get("area") or "", en.get("customAreaText") or ""] + [str(a) for a in (w.get("areas") or [])]
    found = {"provinces": [], "districts": [], "ds": [], "river_basins": []}
    standalone = set()

    def add(level, name):
        if name and name not in found[level]:
            found[level].append(name)

    # 1. each listed piece on its own: "Colombo", "Galle", "Uva Province"
    for raw in re.split(r"[,;/\n]| and ", " , ".join(pieces)):
        k = _key(raw)
        for level in ("districts", "provinces", "ds"):
            if k and k in names[level]:
                add(level, names[level][k])
                standalone.add(names[level][k])
                break
    # 2. names inside a sentence, matched word by word (1-3 words) with tolerant spelling
    words = re.findall(r"[A-Za-z]+", " ".join(pieces))
    for n in (3, 2, 1):
        for i in range(len(words) - n + 1):
            k = _key(" ".join(words[i:i + n]))
            if len(k) < 4:
                continue
            for level in ("districts", "provinces", "ds"):
                if k in names[level]:
                    add(level, names[level][k])
    # 3. a district that only gives the location of named DS divisions does not cover the whole district
    ds_districts = {names["ds_district"].get(x) for x in found["ds"]
                    if names["ds_district"].get(x) and x not in found["districts"]}
    location_only = {d for d in found["districts"] if d not in standalone and d in ds_districts}
    found["districts"] = [d for d in found["districts"] if d not in location_only]
    # a DS division named like its district ("Badulla") came from the district's name, not a DS list
    found["ds"] = [x for x in found["ds"] if x not in found["districts"] and
                   not (x in location_only and x not in standalone)]
    blob = " ".join(pieces).lower()
    if any(x in blob for x in _ISLAND_WIDE):
        found["provinces"].append("island-wide")
    return found


def _when(iso: str) -> datetime | None:
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None


def to_items(feed: list[dict], now: float | None = None) -> list[dict]:
    """The feed as GeoCrack warning items, in force now, newest first."""
    now_dt = datetime.fromtimestamp(now if now is not None else time.time(), tz=timezone.utc)
    names = _place_names()
    out = []
    for w in feed:
        if not isinstance(w, dict) or (w.get("status") or "published") != "published":
            continue
        start, end = _when(w.get("validFrom")), _when(w.get("validTo"))
        if end and end < now_dt:
            continue                                   # expired
        content = w.get("content") or {}
        texts = {}
        for code, name in LANGS.items():
            c = content.get(name) or {}
            summary, advice = _split(c.get("details") or "")
            if (c.get("title") or "").strip() or summary:
                texts[code] = {"title": (c.get("title") or "").strip(), "summary": summary, "advice": advice}
        if "en" not in texts:
            continue
        hazard = _hazard(w)
        areas = _areas(w, names)
        if hazard == "marine":                         # sea areas: never "for your area" on land
            areas = {"provinces": [], "districts": [], "ds": [], "river_basins": []}
        local_end = end.astimezone() if end else None
        en = texts["en"]
        out.append({
            "hazard": hazard, "level": _level(w.get("level")), "issuer": ISSUER,
            "type": str(w.get("type") or "").strip(), "level_text": str(w.get("level") or "").strip(),
            "title": en["title"] or str(w.get("type") or "Warning"), "summary": en["summary"],
            "advice": en["advice"], "i18n": texts,
            "areas": areas, "area_text": str(w.get("area") or "").strip(),
            "issued": start.astimezone().strftime("%Y-%m-%d %H:%M") if start else "",
            "valid_until": local_end.strftime("%Y-%m-%d %H:%M") if local_end else "",
            "source": "meteo.gov.lk", "source_url": SITE_URL, "from_feed": True,
            "id": "met-" + hashlib.sha1(str(w.get("_id") or w.get("metApiId") or en["title"]).encode()).hexdigest()[:8],
        })
    order = {"red": 0, "amber": 1, "yellow": 2, "advisory": 3}
    out.sort(key=lambda it: (order.get(it["level"], 4), it["issued"]))
    return out
