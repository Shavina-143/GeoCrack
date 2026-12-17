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
import json
import re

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
    if not local and lang == "ta":
        local = gn_names_ta().get(name_en, "")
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


def place_names_batch(names: list[str], lang: str) -> dict:
    """Many place names at once (one Gemini call per list, cached by name like place_name).
    Never raises: on any problem the English names are used."""
    try:
        return _place_names_batch(names, lang)
    except Exception as e:
        import sys
        print(f"place_names_batch: {type(e).__name__}: {e}", file=sys.stderr)
        return {}


NAMES_PROMPT = (
    "These are Sri Lankan Grama Niladhari division names in English. Write each one in {lang} the way "
    "Sri Lankan government lists and local people write it. Rules: use the established {lang} name where one "
    "exists (for example Tamil-origin places in the North and East keep their own Tamil spelling); translate "
    "plain words instead of spelling their sound (East, West, North, South, Upper, Lower, Central, Town, Colony, "
    "Division, Estate, New, Old); keep numbers and letters like 2, 01, A, B as they are. "
    "Reply with JSON only: an object mapping each English name to its {lang} form.\n")

_GN_TA = None


def gn_names_ta() -> dict:
    """Tamil GN names made once by tools/translate_gn_ta.py (data_static/gn_ta.json), if present."""
    global _GN_TA
    if _GN_TA is None:
        from pathlib import Path
        p = Path("data_static") / "gn_ta.json"
        try:
            raw = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        except (OSError, ValueError):
            raw = {}
        _GN_TA = {k: v for k, v in raw.items() if tamil_name_ok(v)}
    return _GN_TA


def tamil_name_ok(v: str) -> bool:
    """Reject broken AI answers: model tokens like <bos>, letters from other scripts,
    doubled vowel signs, or English left in. Such names fall back to the offline spelling."""
    import re
    if not isinstance(v, str) or not v.strip() or "<" in v or ">" in v:
        return False
    if re.search(r"[^\u0B80-\u0BFF0-9A-Za-z \-().,/'&]", v):
        return False
    if re.search(r"([\u0BBE-\u0BCD])\1", v) or re.search(r"[A-Za-z]{3,}", v):
        return False
    letters = [c for c in v if c.isalpha()]
    return sum("\u0B80" <= c <= "\u0BFF" for c in letters) >= len(letters) / 2


def _place_names_batch(names: list[str], lang: str) -> dict:
    from core.views import _load_cache, _save_cache
    out, todo = {}, []
    cache = _load_cache()
    fixed = gn_names_ta() if lang == "ta" else {}
    for n in names:
        key = f"place|{lang}|{n}"
        hit = fixed.get(n) or cache.get(key)
        if hit:
            out[n] = hit
        elif in_script(n, lang):
            out[n] = n
        else:
            todo.append(n)
    from core import bg
    if todo and bg.FAST.get():
        bg.run_once(f"names|{lang}|{todo[0]}|{len(todo)}", _place_names_batch, todo, lang)
        return out
    if todo:
        try:
            text = ai._call_gemini(
                NAMES_PROMPT.format(lang=LANGUAGE_NAMES[lang]) + json.dumps(todo, ensure_ascii=False)).text
            m = re.search(r"\{.*\}", text, re.S)
            got = json.loads(m.group(0)) if m else {}
            new = {}
            for n in todo:
                v = str(got.get(n) or "").strip()
                if v:
                    new[f"place|{lang}|{n}"] = v
                    out[n] = v
            if new:
                _save_cache(new)
        except Exception:
            pass
    return out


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
        from core.labels import tr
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
