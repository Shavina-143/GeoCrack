"""core/drive.py - Drive Mode: a phone on the windscreen looks for road hazards while the car moves.

    quick_look(photo)               fast, cheap Gemini check: is there a hazard on this road, and what is it?
    ahead(lat, lng, heading, ...)   hazards a GN officer has CONFIRMED on the road ahead (for the spoken warning)
    warning_line(type, blockage)    the fixed sentence that is shown and spoken

What is kept: only a photo in which the quick look sees a hazard. Every other photo is dropped at once and never
written to disk. Nothing here warns a driver before an officer has confirmed the hazard.
"""
from __future__ import annotations

import json
import math
import os
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from core import ai, hazards as hz
from core.geo import distance_km

# Speed matters more than detail for the first look; the stronger model checks the same photo afterwards.
QUICK_MODELS = [m.strip() for m in os.getenv("GEMINI_QUICK_MODELS", "gemini-3.5-flash-lite,gemini-3.1-flash-lite").split(",") if m.strip()]
SLOW_S = 3                           # seconds before the second model is asked as well
QUICK_SIDE = 960                     # pixels: enough to see a rock on the road, small enough for mobile data
MIN_CONFIDENCE = float(os.getenv("DRIVE_MIN_CONFIDENCE", "0.6"))
FRAMES_PER_HOUR = int(os.getenv("DRIVE_FRAMES_PER_HOUR", "900"))      # one photo every 4 seconds
AHEAD_KM = 2.0

QUICK_PROMPT = (
    "This photo was taken by a phone on a car windscreen on a hill road in Sri Lanka. Is there something on or beside the "
    "road ahead that could hurt a driver: rocks or a rockfall, mud or soil from a landslide, a fallen tree or pole, a pole or "
    "tree leaning over the road, fresh bare soil where the slope beside the road has slipped, a road "
    "edge or surface that has collapsed, or flood water? " + ai.NOT_HAZARDS + " If the photo is blurry, "
    "dark or not a road, set image_usable to false and answer none. Give hazard_type, blockage, a confidence from 0 to 1 "
    "and one short sentence of visible evidence. Never say a road is safe."
)


def _small(image: bytes, mime: str) -> tuple[bytes, str]:
    try:
        import io
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(image)))
        if max(im.size) <= QUICK_SIDE:
            return image, mime
        im.thumbnail((QUICK_SIDE, QUICK_SIDE))
        out = io.BytesIO()
        im.convert("RGB").save(out, format="JPEG", quality=80)
        return out.getvalue(), "image/jpeg"
    except Exception:
        return image, mime


def quick_look(image: bytes, mime: str = "image/jpeg") -> dict:
    """One fast try per quick model. When the first model is slow or fails, the next one is asked too and the first answer
    wins. Raises when none answers: Drive Mode then simply tries the next photo."""
    from google.genai import types
    image, mime = _small(image, mime)
    parts = [types.Part.from_bytes(data=image, mime_type=mime), "Check the road ahead."]
    config = types.GenerateContentConfig(system_instruction=QUICK_PROMPT, response_mime_type="application/json",
                                         response_schema=ai.HAZARD_SCHEMA)
    t0 = time.time()

    def ask(model):
        ai.spend("quick")
        r = ai.client.models.generate_content(model=model, contents=parts, config=config)
        return {**json.loads(r.text), "model": model, "seconds": round(time.time() - t0, 1)}

    last, models, running = None, list(QUICK_MODELS), set()
    pool = ThreadPoolExecutor(max_workers=max(1, len(models)))
    try:
        while models or running:
            if models:
                running.add(pool.submit(ask, models.pop(0)))
            done, running = wait(running, timeout=SLOW_S if models else None, return_when=FIRST_COMPLETED)
            for job in done:
                try:
                    return job.result()
                except Exception as e:
                    last = e
        raise last or RuntimeError("no quick model set")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def is_hazard(look: dict) -> bool:
    return bool(look.get("image_usable", True) and look.get("hazard_type") not in (None, "", "none")
                and float(look.get("confidence") or 0) >= MIN_CONFIDENCE)


# ---------- the road ahead ----------

def bearing(lat1, lng1, lat2, lng2) -> float:
    a, b, d = math.radians(lat1), math.radians(lat2), math.radians(lng2 - lng1)
    y = math.sin(d) * math.cos(b)
    x = math.cos(a) * math.sin(b) - math.sin(a) * math.cos(b) * math.cos(d)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def ahead(lat: float, lng: float, heading: float | None = None, km: float = AHEAD_KM) -> list[dict]:
    """Confirmed hazards within `km`, nearest first. With a heading, ones clearly behind the car are left out;
    anything within 200 m is always kept, because a compass is unreliable that close (and on hairpin bends)."""
    out = []
    for h in hz.public_hazards():
        if h.get("lat") is None or h.get("status") not in ("verified", "clearing"):
            continue
        d = distance_km(lat, lng, h["lat"], h["lng"])
        if d > km:
            continue
        if heading is not None and d > 0.2:
            off = abs((bearing(lat, lng, h["lat"], h["lng"]) - heading + 180) % 360 - 180)
            if off > 80:
                continue
        out.append({**h, "distance_km": round(d, 3)})
    return sorted(out, key=lambda h: h["distance_km"])


# ---------- what the driver sees and hears ----------
# Fixed sentences in three languages, not written by AI. First what is happening, then what to do.
# Sinhala and Tamil are drafts until a fluent speaker has checked them.

WHAT = {
    "rocks_or_rockfall": ("Rocks on the road ahead.", "ඉදිරි මාර්ගයේ ගල් වැටී ඇත.", "முன்னால் சாலையில் பாறைகள் விழுந்துள்ளன."),
    "mud_or_landslide_debris": ("Landslide on the road ahead.", "ඉදිරි මාර්ගයට නායක් කඩා වැටී ඇත.", "முன்னால் சாலையில் மண்சரிவு ஏற்பட்டுள்ளது."),
    "fallen_tree": ("Fallen tree on the road ahead.", "ඉදිරි මාර්ගයේ ගසක් වැටී ඇත.", "முன்னால் சாலையில் மரம் விழுந்துள்ளது."),
    "road_collapse_or_crack": ("The road ahead has collapsed.", "ඉදිරි මාර්ගය කඩා වැටී ඇත.", "முன்னால் சாலை இடிந்துள்ளது."),
    "flood_water": ("Flood water on the road ahead.", "ඉදිරි මාර්ගයේ ගංවතුර ඇත.", "முன்னால் சாலையில் வெள்ளம் உள்ளது."),
    "other": ("Danger on the road ahead.", "ඉදිරි මාර්ගයේ අනතුරක් ඇත.", "முன்னால் சாலையில் ஆபத்து உள்ளது."),
}
DO = {
    "completely_blocked": ("The road is blocked. Stop and turn back.", "මාර්ගය අවහිරයි. නවත්වා ආපසු හරවන්න.", "சாலை அடைக்கப்பட்டுள்ளது. நிறுத்தி திரும்பிச் செல்லுங்கள்."),
    "one_lane_blocked": ("One lane is blocked. Slow down now.", "එක් තීරුවක් අවහිරයි. දැන් වේගය අඩු කරන්න.", "ஒரு வழித்தடம் அடைக்கப்பட்டுள்ளது. இப்போதே வேகத்தைக் குறையுங்கள்."),
    "passable_with_caution": ("Slow down and pass with care.", "වේගය අඩු කර පරිස්සමින් යන්න.", "வேகத்தைக் குறைத்து கவனமாகச் செல்லுங்கள்."),
}
_LANG = {"en": 0, "si": 1, "ta": 2}


def norm(kind: str | None, blockage: str | None) -> tuple[str, str]:
    return (kind if kind in WHAT else "other"), (blockage if blockage in DO else "passable_with_caution")


def warning_line(kind: str | None, blockage: str | None, lang: str) -> dict:
    k, b = norm(kind, blockage)
    i = _LANG.get(lang, 0)
    return {"what": WHAT[k][i], "do": DO[b][i], "voice": f"/api/voice/{lang if lang in _LANG else 'en'}/{k}/{b}"}
