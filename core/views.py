"""GeoCrack - show any report in the language of the person looking at it (owner: Haritha).

Every person chooses their own language when they open the app (like gov.lk).
A report is stored once; each person sees it in their own language:

    Resident (e.g. Tamil)  -> resident_view(report, "ta")
    GN officer (e.g. Sinhala) -> officer_view(report, "si")

What gets translated how:
    - Warning messages to residents: fixed, checked templates (messages.py). No AI.
    - The resident's own note: translated by Gemini, marked as machine translated,
      original always kept.
    - The officer summary: written by Gemini directly in the officer's language.
Translations are saved in data/translations_cache.json so each one is made once.

For Imara:
    from core.views import officer_view, resident_view
    v = officer_view(report, st.session_state["lang"])
    st.write(v["summary"])
    if v["note"]: st.write(v["note"]["text"]); (show v["note"]["original"] under "Show original")
"""

import hashlib
import json
from pathlib import Path

from core import ai
from core.pipeline import resident_message  # real messages.py, or the stand-in

CACHE_FILE = Path("data") / "translations_cache.json"
LANG_NAMES = {"si": "සිංහල", "ta": "தமிழ்", "en": "English"}


def _load_cache() -> dict:
    from core.safe_json import read_json
    c = read_json(CACHE_FILE, {})
    return c if isinstance(c, dict) else {}


def _save_cache(cache: dict) -> None:
    """Merge these entries into the saved cache (never drops what another thread just saved)."""
    from core.safe_json import update_json
    update_json(CACHE_FILE, {}, lambda cur: {**(cur if isinstance(cur, dict) else {}), **cache})


def _cache_set(key: str, value) -> None:
    from core.safe_json import update_json
    update_json(CACHE_FILE, {}, lambda cur: {**(cur if isinstance(cur, dict) else {}), key: value})


def _cached(key: str, make):
    """Return the saved value for key, or make it, save it and return it.
    While answering a screen (bg.FAST), a missing value is made in the background instead and
    bg.Later is raised: callers fall back to the original text until the next refresh."""
    from core import bg
    cache = _load_cache()
    if key in cache:
        return cache[key]
    if bg.FAST.get():
        def make_and_save():
            _cache_set(key, make())
        bg.run_once("cache|" + key, make_and_save)
        raise bg.Later(key)
    value = make()
    _cache_set(key, value)
    return value


def summary_for(report: dict, lang: str) -> dict:
    """The officer summary in `lang`. Falls back to the plain reasons if Gemini fails."""
    ready = (report.get("officer_summary_by_lang") or {}).get(lang)
    if ready:
        return {"text": ready, "machine_written": True}
    try:
        text = _cached(f"summary|{report['id']}|{lang}", lambda: ai.summarise(report, lang))
        return {"text": text, "machine_written": True}
    except Exception as e:
        return {"text": "; ".join(report.get("reasons", [])), "machine_written": False,
                "error": str(e)}


def note_for(report: dict, lang: str) -> dict | None:
    """The resident's note in `lang`, with the original kept. None if there is no note."""
    note = report.get("note")
    if not note or not note.get("text"):
        return None
    original, original_lang = note["text"], note.get("language")
    if original_lang == lang:
        return {"text": original, "translated": False,
                "original": original, "original_language": original_lang}
    try:
        text = _cached(f"note|{report['id']}|{lang}",
                       lambda: ai.translate(original, lang, original_lang))
        return {"text": text, "translated": True,
                "original": original, "original_language": original_lang}
    except Exception as e:  # show the original rather than nothing
        return {"text": original, "translated": False, "original": original,
                "original_language": original_lang, "error": str(e)}


def reasons_for(report: dict, lang: str) -> list[str]:
    """The rule reasons (written in English by rules.py) in `lang`.

    Translated once by Gemini and saved; falls back to English if Gemini fails.
    """
    reasons = report.get("reasons", [])
    if lang == "en" or not reasons:
        return reasons
    try:
        joined = "\n".join(reasons)
        # the reasons can change after the first result (crack comparison, officer's review): then translate again
        again = f"|{hashlib.sha256(joined.encode()).hexdigest()[:8]}" if report.get("growth_check") or report.get("level_history") else ""
        text = _cached(f"reasons|{report['id']}|{lang}{again}",
                       lambda: ai.translate(joined, lang, "en"))
        lines = [line.strip("-• ").strip() for line in text.splitlines() if line.strip()]
        return lines or reasons
    except Exception:
        return reasons


def officer_view(report: dict, lang: str) -> dict:
    """Everything the GN officer needs to read, in the officer's language."""
    return {
        "level": report.get("level"),
        "reasons": reasons_for(report, lang),
        "summary": summary_for(report, lang),
        "note": note_for(report, lang),
        "reported_in": LANG_NAMES.get(report.get("language"), report.get("language")),
    }


def _place(report: dict, lang: str) -> str:
    try:
        from core.localize import place_of
        return place_of(report, lang)
    except Exception:
        return report.get("place", "")


def resident_view(report: dict, lang: str) -> dict:
    """What the resident is told, in the resident's language (fixed, checked text)."""
    return {
        "level": report.get("level"),
        "message": resident_message(report.get("level"), lang, _place(report, lang)),
        "reasons": reasons_for(report, lang),
    }