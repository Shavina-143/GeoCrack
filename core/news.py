"""GeoCrack - latest landslide news for the Report page slider (owner: Haritha).

get_landslide_news(district, lang="en") -> list of
    {"title", "date", "summary", "source", "source_url", "ai_written": True}

How it works:
    Gemini + Grounding with Google Search looks for landslide warnings and news for
    the district from the last 2 weeks (NBRI, DMC, Met Department, news sites) and
    writes 2-4 short items in the reader's language. Every item links to a real
    web source that Google Search returned (never a link Gemini made up).

    Results are saved in data/news_cache.json for 3 hours, so the slider is
    instant and we don't use up the free quota.
    If search fails or finds nothing, one fixed item points people to official
    sources (NBRI, DMC hotline 117) - the slider never shows an error.

For Imara (pages/1_Report.py):
    items = get_landslide_news("Badulla", lang)       # pass the reader's language
    each item: st.info(title, date, summary, [source](source_url)) + a small
    "AI summary of web news" caption (item["ai_written"]).

Try it:
    python -m core.news Badulla
    python -m core.news "Nuwara Eliya" --lang si
"""

import json

from core.safe_json import read_json, write_json
import re
import sys
import time
from datetime import date
from pathlib import Path

from google.genai import types

from core import ai

CACHE_FILE = Path("data") / "news_cache.json"
CACHE_SECONDS = 3 * 60 * 60

LANGUAGE_NAMES = {"si": "Sinhala", "ta": "Tamil", "en": "English"}

# Shown when search fails or finds nothing. Fixed text, no AI.
FALLBACK = {
    "en": {
        "title": "Check official landslide warnings",
        "summary": "NBRI issues landslide early warnings by district. In an emergency call "
                   "the Disaster Management Centre on 117.",
    },
    "si": {
        "title": "නිල නායයෑම් අනතුරු ඇඟවීම් බලන්න",
        "summary": "NBRI දිස්ත්‍රික්ක අනුව නායයෑම් පූර්ව අනතුරු ඇඟවීම් නිකුත් කරයි. හදිසි "
                   "අවස්ථාවකදී ආපදා කළමනාකරණ මධ්‍යස්ථානයට 117 අමතන්න.",
    },
    "ta": {
        "title": "அதிகாரப்பூர்வ மண்சரிவு எச்சரிக்கைகளைப் பாருங்கள்",
        "summary": "NBRI மாவட்ட வாரியாக மண்சரிவு முன்னெச்சரிக்கைகளை வெளியிடுகிறது. அவசர "
                   "நிலையில் அனர்த்த முகாமைத்துவ நிலையத்தை 117 இல் அழைக்கவும்.",
    },
}


def _clean_district(district: str) -> str:
    """'Badulla GN (demo)' -> 'Badulla'."""
    d = re.sub(r"\(.*?\)", "", district or "")
    d = re.sub(r"\bGN\b.*$", "", d)
    return d.strip(" -–,") or "Badulla"


def _fallback(lang: str) -> list[dict]:
    f = FALLBACK.get(lang, FALLBACK["en"])
    return [{
        "title": f["title"], "date": "", "summary": f["summary"],
        "source": "NBRI", "source_url": "https://nbri.gov.lk/",
        "ai_written": False,
    }]


def _load_cache() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_cache(cache: dict) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    write_json(CACHE_FILE, cache)


def _parse_items(text: str) -> list[dict]:
    """Gemini's reply -> list of dicts. Accepts plain JSON or JSON inside ``` fences."""
    m = re.search(r"\[.*\]", text or "", re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return []
    return [d for d in data if isinstance(d, dict) and d.get("title")]


def _web_sources(response) -> list[dict]:
    """The real pages Google Search returned: [{"title", "uri"}]."""
    out = []
    try:
        meta = response.candidates[0].grounding_metadata
        for chunk in (meta.grounding_chunks or []):
            web = getattr(chunk, "web", None)
            if web and web.uri:
                out.append({"title": (web.title or "").lower(), "uri": web.uri})
    except (AttributeError, IndexError, TypeError):
        pass
    return out


def _match_source(item: dict, sources: list[dict]) -> str | None:
    """Pick the search result that matches the item's source site, else the first one."""
    if not sources:
        return None
    name = (item.get("source") or "").lower().replace("www.", "")
    for s in sources:
        if name and (name in s["title"] or s["title"] in name):
            return s["uri"]
    return sources[0]["uri"]


def _search(district: str, lang: str, max_items: int) -> list[dict]:
    language = LANGUAGE_NAMES.get(lang, "English")
    prompt = (
        f"Today is {date.today().isoformat()}. Search for landslide news and warnings for "
        f"{district} District, Sri Lanka, from the last 14 days: NBRI (formerly NBRO) landslide early "
        f"warnings, Disaster Management Centre updates, Met Department heavy-rain warnings, "
        f"and reliable news reports. If there is nothing for {district}, use Sri Lanka-wide "
        f"landslide warnings instead.\n"
        f"Return ONLY a JSON array of up to {max_items} items, newest first:\n"
        f'[{{"title": "...", "date": "YYYY-MM-DD", "summary": "one plain sentence", '
        f'"source": "site name, e.g. nbri.gov.lk"}}]\n'
        f"Write title and summary in plain {language} as used in Sri Lanka. "
        f"Only include facts found in the search results. Never say an area is safe. "
        f"If nothing relevant was found, return []."
    )
    response = ai._call_gemini(
        prompt,
        config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]),
    )
    sources = _web_sources(response)
    items = []
    for it in _parse_items(response.text)[:max_items]:
        url = _match_source(it, sources)
        if not url:
            continue  # no real source behind it -> don't show it
        items.append({
            "title": str(it.get("title", "")).strip(),
            "date": str(it.get("date", "")).strip(),
            "summary": str(it.get("summary", "")).strip(),
            "source": str(it.get("source", "")).strip(),
            "source_url": url,
            "ai_written": True,
        })
    return items


def get_landslide_news(district: str = "Badulla", lang: str = "en", max_items: int = 4,
                       fresh: bool = False) -> list[dict]:
    """Latest landslide news/warnings for a district, in `lang`. Never raises."""
    district = _clean_district(district)
    key = f"{district}|{lang}"
    cache = _load_cache()
    hit = cache.get(key)
    if hit and not fresh and time.time() - hit["at"] < CACHE_SECONDS:
        return hit["items"]
    try:
        items = _search(district, lang, max_items)
    except Exception as e:  # no internet, quota, etc.
        print(f"news: search failed ({type(e).__name__}: {e})", file=sys.stderr)
        return hit["items"] if hit else _fallback(lang)   # old news beats no news
    if not items:
        items = _fallback(lang)
    cache[key] = {"at": time.time(), "items": items}
    _save_cache(cache)
    return items


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("district", nargs="?", default="Badulla")
    p.add_argument("--lang", default="en", choices=["en", "si", "ta"])
    a = p.parse_args()
    for item in get_landslide_news(a.district, a.lang, fresh=True):
        print(json.dumps(item, ensure_ascii=False, indent=2))
