"""core/localize.py — show other people's words and place names in the reader's language.

    translate_text(text, lang)  -> {"text", "translated", "original"}
        For notes written by other people (GN notes, dismiss reasons, road notes).
        Gemini translates once; the result is saved (data/translations_cache.json).
        Text already in the reader's script is shown as it is.
    place_name(name_en, lang, local="")   -> a place name in the reader's script
        Official Sinhala/Tamil names come from the Survey Department boundaries.
        Where the official file has none (most Tamil GN names), Gemini writes the name in
        Tamil script once and it is saved.
    place_of(item, lang)  -> "GN, DS" for a report, alert or road hazard, in `lang`

Fixed safety messages are NEVER machine translated: they come from messages.py / i18n.py.
"""

from __future__ import annotations

import hashlib

from core import ai
from core.views import _cached

SCRIPTS = {"si": (0x0D80, 0x0DFF), "ta": (0x0B80, 0x0BFF)}
LANGUAGE_NAMES = {"si": "Sinhala", "ta": "Tamil", "en": "English"}


def in_script(text: str, lang: str) -> bool:
    """Is most of this text already written in the reader's script?"""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return True
    if lang == "en":
        return sum(c.isascii() for c in letters) / len(letters) > 0.7
    lo, hi = SCRIPTS[lang]
    return sum(lo <= ord(c) <= hi for c in letters) / len(letters) > 0.5


def translate_text(text: str | None, lang: str) -> dict:
    text = (text or "").strip()
    plain = {"text": text, "translated": False, "original": text}
    if not text or lang not in LANGUAGE_NAMES or in_script(text, lang):
        return plain
    key = f"tx|{lang}|{hashlib.sha1(text.encode('utf-8')).hexdigest()[:16]}"
    try:
        out = _cached(key, lambda: ai.translate(text, lang))
        return {"text": out, "translated": True, "original": text}
    except Exception:
        return plain


def place_name(name_en: str | None, lang: str, local: str | None = "") -> str:
    name_en = (name_en or "").strip()
    if lang == "en" or not name_en:
        return name_en
    if local:
        return local
    if in_script(name_en, lang):
        return name_en
    try:
        return _cached(f"place|{lang}|{name_en}", lambda: ai._call_gemini(
            f"Write this Sri Lankan place name in {LANGUAGE_NAMES[lang]} script, the way local people "
            f"write it. Reply with the name only, nothing else: {name_en}").text.strip().splitlines()[0])
    except Exception:
        return name_en


def _names(item: dict) -> dict:
    """Local names saved on a report, or looked up from the GN boundaries."""
    names = dict(item.get("names_local") or {})
    if not names and item.get("lat") is not None:
        try:
            from core.geo import find_gn
            g = find_gn(item["lat"], item["lng"])
            if g.get("gn") == (item.get("gn") or item.get("gn_division")):
                names = {k: g.get(k) for k in ("gn_si", "gn_ta", "ds_si", "ds_ta", "district_si", "district_ta")}
        except Exception:
            pass
    return names


def place_of(item: dict, lang: str) -> str:
    """'GN, DS' in the reader's language for a report / alert / hazard (falls back to its place text)."""
    from core.spots import SPOTS
    gn = item.get("gn") or item.get("gn_division")
    if not gn:
        return item.get("place") or ""
    names = _names(item)
    parts = [place_name(gn, lang, names.get(f"gn_{lang}"))]
    if item.get("ds"):
        parts.append(place_name(item["ds"], lang, names.get(f"ds_{lang}")))
    text = ", ".join(p for p in parts if p)
    if item.get("spot_id") in SPOTS:
        from core.ui import tr
        text += f" ({tr('demo_spot', lang)})"
    return text


_DISTRICTS: dict = {}


def district_name(district: str, lang: str, item: dict | None = None) -> str:
    """A district name in the reader's language (official names from the boundary file)."""
    if lang == "en" or not district:
        return district
    if not _DISTRICTS:
        try:
            from core.geo import _load_gn
            for *_, p in _load_gn():
                _DISTRICTS.setdefault(p.get("district"), {"si": p.get("district_si"), "ta": p.get("district_ta")})
        except Exception:
            pass
    local = (_DISTRICTS.get(district) or {}).get(lang) or _names(item or {}).get(f"district_{lang}")
    return place_name(district, lang, local)
