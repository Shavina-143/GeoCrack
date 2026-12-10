"""core/road_news.py - road closures found in the news (owner: Haritha).

Gemini + Google Search looks for roads closed by landslides, floods or fallen trees in one
district (police traffic updates, Road Development Authority (RDA), DMC, reliable news).
Results are cached for an hour per district, so the quota is not used up.

These are NOT verified. The app shows them as "In the news, not yet verified" with the source link.
A GN officer can confirm one; it then becomes a normal verified road hazard (core/hazards.py).
Items that don't name a specific road are dropped.
"""

from __future__ import annotations

import hashlib
import json

from core.safe_json import read_json, write_json
import sys
import time
from datetime import date
from pathlib import Path

from core import ai
from core.news import _match_source, _parse_items, _web_sources

CACHE_FILE = Path("data") / "road_news.json"
CACHE_SECONDS = 60 * 60
MAX_AGE_DAYS = 2


def _load() -> dict:
    try:
        return read_json(CACHE_FILE, {})
    except (OSError, ValueError):
        return {}


def _save(cache: dict) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    write_json(CACHE_FILE, cache)


def _search(district: str) -> list[dict]:
    from google.genai import types
    prompt = (
        f"Today is {date.today().isoformat()}. Search for roads that are CLOSED or BLOCKED right now in "
        f"{'any district of Sri Lanka' if district == 'Sri Lanka' else district + ' District, Sri Lanka'}, because of landslides, earth slips, floods, fallen trees or "
        f"rockfalls. Use the last {MAX_AGE_DAYS} days only: Sri Lanka Police traffic updates, Road "
        f"Development Authority (RDA), Disaster Management Centre, and reliable news sites.\n"
        f"Return ONLY a JSON array, newest first, at most 12 items:\n"
        f'[{{"title": "short headline", "road": "road name or number, e.g. A5 Badulla-Bandarawela road", '
        f'"place": "nearest town", "district": "district name in English", "cause": "landslide|flood|fallen_tree|rockfall|other", '
        f'"status": "closed|one_lane|reopened", "date": "YYYY-MM-DD", "source": "site name"}}]\n'
        f"Only include items that name a specific road. Only facts from the search results. "
        f"If nothing was found, return []."
    )
    response = ai._call_gemini(
        prompt, config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]))
    sources = _web_sources(response)
    out = []
    for it in _parse_items(response.text):
        road = str(it.get("road", "")).strip()
        url = _match_source(it, sources)
        if not road or not url:
            continue
        out.append({
            "id": "n-" + hashlib.sha1(f"{road}|{it.get('date')}|{district}".encode()).hexdigest()[:8],
            "district": str(it.get("district") or district).strip(), "title": str(it.get("title", "")).strip(), "road": road,
            "place": str(it.get("place", "")).strip(), "cause": str(it.get("cause", "other")).strip(),
            "status": str(it.get("status", "closed")).strip(), "date": str(it.get("date", "")).strip(),
            "source": str(it.get("source", "")).strip(), "source_url": url,
        })
    return out


def road_news(district: str, fresh: bool = False) -> dict:
    """{items, checked_at, ok}. Never raises; on failure returns the last good list."""
    from core import bg
    cache = _load()
    hit = cache.get(district)
    if hit and not fresh and time.time() - hit["at"] < CACHE_SECONDS:
        return {"items": hit["items"], "checked_at": hit["at"], "ok": True}
    if bg.FAST.get() and not fresh:
        bg.run_once("road_news|" + district, road_news, district, True)
        return {"items": hit["items"] if hit else [], "checked_at": hit["at"] if hit else None, "ok": bool(hit), "pending": True}
    try:
        items = _search(district)
    except Exception as e:   # no internet, quota, ...
        print(f"road_news: search failed ({type(e).__name__}: {e})", file=sys.stderr)
        return {"items": hit["items"] if hit else [], "checked_at": hit["at"] if hit else None, "ok": False}
    cache[district] = {"at": time.time(), "items": items}
    _save(cache)
    return {"items": items, "checked_at": cache[district]["at"], "ok": True}


def mark(district: str, item_id: str, decision: str, officer: str) -> dict | None:
    """GN decision on a news item: 'confirmed' or 'not_true'. Returns the item."""
    cache = _load()
    for it in (cache.get(district) or {}).get("items", []):
        if it["id"] == item_id:
            it["gn_decision"] = decision
            it["gn_by"] = officer
            _save(cache)
            return it
    return None
