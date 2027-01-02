"""core/official_warnings.py - official hazard warnings that are in effect now (owner: Haritha).

First choice: the Department of Meteorology's own warning list (core/met_feed.py), read directly,
with the Department's Sinhala and Tamil text and no Gemini quota. Only if meteo.gov.lk can't be reached,
Gemini + Google Search reads the current notices island-wide and returns them as structured items,
each with a real source link:
    Department of Meteorology (Natural Hazards Early Warning Centre): heavy rain, strong wind,
        lightning, cyclone - red / amber / yellow, by province and district, with a validity period
    Irrigation Department (Hydrology Division): flood warnings by river basin and DS division
    Disaster Management Centre (DMC)
The Met list is cached for 10 minutes, a Gemini search for 30. After a failed check GeoCrack waits
10 minutes before trying again, so a down site or a used-up quota is not hit on every page view.

for_place() picks the warnings that name the person's province, district or DS division.
GeoCrack never invents a warning: items without a source link are dropped. In demo mode
(video without internet) clearly-labelled sample warnings are used.
"""

from __future__ import annotations

import hashlib
import json

from core.safe_json import read_json, write_json
import re
import sys
import time
from datetime import date
from pathlib import Path

from core import ai
from core.news import _match_source, _web_sources

CACHE_FILE = Path("data") / "official_warnings.json"
CACHE_SECONDS = 30 * 60
MET_CACHE_SECONDS = 10 * 60
RETRY_SECONDS = 10 * 60
HAZARDS = ("heavy_rain", "flood", "cyclone", "strong_wind", "lightning", "landslide", "marine")
LEVELS = ("red", "amber", "yellow", "advisory")

DEMO = [
    {"hazard": "heavy_rain", "level": "red", "issuer": "Department of Meteorology",
     "title": "Red warning: very heavy rain above 150 mm",
     "summary": "Very heavy showers above 150 mm are likely at some places in Central and Sabaragamuwa provinces and in Badulla district.",
     "areas": {"provinces": ["Central", "Sabaragamuwa"], "districts": ["Badulla"], "ds": [], "river_basins": []},
     "valid_until": "Tomorrow 08:30", "source": "meteo.gov.lk", "source_url": "https://www.meteo.gov.lk"},
    {"hazard": "flood", "level": "amber", "issuer": "Irrigation Department",
     "title": "Minor flood warning: Mahaweli River low-lying areas",
     "summary": "Minor flooding is possible within 24 hours in low-lying areas along the Mahaweli River.",
     "areas": {"provinces": [], "districts": ["Kandy"], "ds": ["Gangawata Korale", "Udunuwara", "Yatinuwara", "Harispattuwa"],
               "river_basins": ["Mahaweli"]},
     "valid_until": "Next 24 hours", "source": "irrigation.gov.lk", "source_url": "https://www.irrigation.gov.lk"},
    {"hazard": "strong_wind", "level": "amber", "issuer": "Department of Meteorology",
     "title": "Strong winds up to 60 km/h",
     "summary": "Fairly strong winds of 50-60 km/h are likely on the western slopes of the central hills.",
     "areas": {"provinces": ["Central", "Sabaragamuwa"], "districts": ["Nuwara Eliya"], "ds": [], "river_basins": []},
     "valid_until": "Next 24 hours", "source": "meteo.gov.lk", "source_url": "https://www.meteo.gov.lk"},
]


def _load() -> dict:
    try:
        return read_json(CACHE_FILE, {})
    except (OSError, ValueError):
        return {}


def _save(cache: dict) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    write_json(CACHE_FILE, cache)


def _items(text: str) -> list[dict]:
    m = re.search(r"\[.*\]", text or "", re.S)
    try:
        data = json.loads(m.group(0)) if m else []
    except ValueError:
        return []
    return [d for d in data if isinstance(d, dict)]


def _search() -> list[dict]:
    from google.genai import types
    prompt = (
        f"Today is {date.today().isoformat()}. Find the OFFICIAL hazard warnings for Sri Lanka that are IN EFFECT NOW "
        f"(issued in the last 48 hours and not yet expired): Department of Meteorology (Natural Hazards Early Warning "
        f"Centre) warnings for heavy rain, strong wind, lightning or cyclones; Irrigation Department flood warnings; "
        f"Disaster Management Centre warnings. Do NOT include NBRO/NBRI landslide warnings (handled elsewhere).\n"
        f"Return ONLY a JSON array, at most 8 items:\n"
        f'[{{"hazard": "heavy_rain|flood|cyclone|strong_wind|lightning", "level": "red|amber|yellow|advisory", '
        f'"issuer": "Department of Meteorology|Irrigation Department|Disaster Management Centre", '
        f'"title": "short title", "summary": "one plain sentence with the main numbers", '
        f'"areas": {{"provinces": ["Western", ...], "districts": ["Kandy", ...], "ds": ["DS division names"], '
        f'"river_basins": ["Kelani", ...]}}, "issued": "YYYY-MM-DD HH:MM", "valid_until": "as written", '
        f'"source": "site name"}}]\n'
        f"Use English names for provinces (without the word Province), districts and DS divisions. "
        f"Only facts from the search results. If no official warning is in effect, return []."
    )
    response = ai._call_gemini(
        prompt, config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]), kind="check")
    sources = _web_sources(response)
    out = []
    for it in _items(response.text):
        url = _match_source(it, sources)
        hazard = str(it.get("hazard", "")).strip()
        if not url or hazard not in HAZARDS:
            continue
        areas = it.get("areas") if isinstance(it.get("areas"), dict) else {}
        level = str(it.get("level", "advisory")).lower()
        out.append({
            "hazard": hazard, "level": level if level in LEVELS else "advisory",
            "issuer": str(it.get("issuer", "")).strip(), "title": str(it.get("title", "")).strip(),
            "summary": str(it.get("summary", "")).strip(),
            "areas": {k: [str(x).strip() for x in (areas.get(k) or []) if str(x).strip()]
                      for k in ("provinces", "districts", "ds", "river_basins")},
            "issued": str(it.get("issued", "")).strip(), "valid_until": str(it.get("valid_until", "")).strip(),
            "source": str(it.get("source", "")).strip(), "source_url": url,
        })
    return out


def _with_ids(items: list[dict], demo: bool = False) -> list[dict]:
    for it in items:
        it["id"] = "w-" + hashlib.sha1(f"{it['hazard']}|{it['title']}|{it.get('issued')}".encode()).hexdigest()[:8]
        it["demo"] = demo
    return items


def _result(cache: dict, ok: bool, **extra) -> dict:
    return {"items": cache.get("items", []), "ok": ok, "checked_at": cache.get("at"),
            "source": cache.get("source", ""), **extra}


def current(fresh: bool = False, demo: bool = False) -> dict:
    """{items, ok, checked_at, source}. Never raises; on failure returns the last good list."""
    if demo:                           # demo: today's real warnings stay, the labelled samples are added after them
        real = current(fresh=fresh, demo=False)
        return {**real, "items": list(real.get("items") or []) + _with_ids([dict(d) for d in DEMO], demo=True)}
    from core import bg
    cache = _load()
    now = time.time()
    if cache and not fresh:
        keep = MET_CACHE_SECONDS if cache.get("source") == "met" else CACHE_SECONDS
        if now - cache.get("at", 0) < keep:
            return _result(cache, True)
        if now - cache.get("tried_at", 0) < RETRY_SECONDS:      # failed a moment ago: don't hammer
            return _result(cache, False)
    if bg.FAST.get() and not fresh:
        bg.run_once("official_warnings", current, True)
        return _result(cache, bool(cache.get("items")) or False, pending=True)
    # 1. Department of Meteorology feed: official, three languages, no quota
    try:
        from core import met_feed
        items = met_feed.to_items(met_feed.fetch())
        cache = {"at": time.time(), "items": items, "source": "met"}
        _save(cache)
        return _result(cache, True)
    except Exception as e:
        print(f"official_warnings: Met feed failed ({type(e).__name__}: {e}); trying Google Search", file=sys.stderr)
    # 2. Gemini + Google Search
    try:
        items = _with_ids(_search())
    except Exception as e:
        print(f"official_warnings: search failed ({type(e).__name__}: {str(e)[:200]})", file=sys.stderr)
        cache["tried_at"] = time.time()
        _save(cache)
        return _result(cache, False)
    cache = {"at": time.time(), "items": items, "source": "search"}
    _save(cache)
    return _result(cache, True)


def _norm(s: str) -> str:
    return re.sub(r"\s+(province|district|ds division|divisional secretariat)$", "", (s or "").strip().lower())


def applies(item: dict, place: dict) -> bool:
    """Does this warning name the person's province, district or DS division?"""
    a = item.get("areas") or {}
    prov, dist, ds = _norm(place.get("province")), _norm(place.get("district")), _norm(place.get("ds"))
    if prov and prov in {_norm(x) for x in a.get("provinces", [])}:
        return True
    if dist and dist in {_norm(x) for x in a.get("districts", [])}:
        return True
    if ds and ds in {_norm(x) for x in a.get("ds", [])}:
        return True
    # "island-wide" warnings
    return any(_norm(x) in ("island-wide", "all", "whole island", "sri lanka") for x in a.get("provinces", []))
