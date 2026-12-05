"""BimSanna - the pipeline that connects everything (owner: Haritha).

analyze_report(...) takes one photo and returns one full report:
    1. ai.check_signs            what Gemini sees in the photo
    2. storage.last_photo_for_spot  is there an earlier photo of this spot?
       ai.compare_crack          if yes: has the crack changed?
    3. rainfall                  rain in the last 24h / 72h (or Ditwah replay in demo mode)
    4. rules.decide_level        green / amber / red, with reasons
    5. messages.resident_message what the resident is told, in their language
    6. ai.summarise              2 sentences for the GN officer

Teammates' files that aren't written yet are replaced by STAND-INS below,
so the whole chain runs today. When the real file exists, it is used
automatically - no change needed here.

Try it:
    python -m core.pipeline eval/photos/sign_01.jpg
    python -m core.pipeline eval/photos/crack_day2.jpg --before eval/photos/crack_day1.jpg --demo --lang ta
"""

import argparse
import json
import uuid
from datetime import datetime

from core import ai

STAND_INS = []  # names of stand-ins in use, shown in the report

# ---------- Heashalla: rainfall.py ----------
try:
    from core.rainfall import get_ditwah_rainfall, get_rainfall
except ImportError:
    STAND_INS.append("rainfall")

    def get_rainfall(lat, lng):
        return {"rain_24h": 40.0, "rain_72h": 95.0, "source": "STAND-IN (fixed numbers)"}

    def get_ditwah_rainfall(lat, lng):
        return {"rain_24h": 160.0, "rain_72h": 310.0, "source": "STAND-IN (fixed Ditwah numbers)"}

# ---------- Heashalla: rules.py ----------
try:
    from core.rules import decide_level
except ImportError:
    STAND_INS.append("rules")

    def decide_level(signs, crack_change, rain_24h, image_usable):
        # Very simple stand-in. Heashalla's real rules.py replaces this.
        if not image_usable:
            return {"level": "amber", "reasons": ["STAND-IN: photo unusable, please retake"]}
        strong = [s for s in signs if s["severity"] in ("medium", "high")]
        if crack_change == "wider" and rain_24h >= 100:
            return {"level": "red", "reasons": ["STAND-IN: crack wider and heavy rain"]}
        if strong or crack_change == "wider":
            return {"level": "amber", "reasons": ["STAND-IN: warning sign or widening crack"]}
        return {"level": "green", "reasons": ["STAND-IN: no warning sign found"]}

# ---------- Heashalla: messages.py ----------
try:
    from core.messages import resident_message
except ImportError:
    STAND_INS.append("messages")

    def resident_message(level, language, place):
        return f"STAND-IN ({language}): level {level.upper()} at {place}."

# ---------- Imara: storage.py ----------
try:
    from core.storage import last_photo_for_spot
except ImportError:
    STAND_INS.append("storage")

    def last_photo_for_spot(spot_id):
        return None  # no earlier photo until Imara's storage.py exists


def analyze_report(image_bytes: bytes, spot_id: str, lat: float, lng: float,
                   language: str, demo_mode: bool, place: str | None = None,
                   officer_language: str = "si", mime_type: str = "image/jpeg",
                   before: tuple[bytes, str] | None = None) -> dict:
    """Run the full BimSanna check on one photo and return the report dict.

    before: optional (earlier_photo_bytes, earlier_date). If not given,
            the earlier photo is looked up with storage.last_photo_for_spot.
    """
    now = datetime.now().isoformat(timespec="seconds")
    place = place or spot_id

    # 1. What does Gemini see?
    signs = ai.check_signs(image_bytes, mime_type)

    # 2. Has the crack changed since the last photo of this spot?
    crack = None
    earlier = before or last_photo_for_spot(spot_id)
    if earlier:
        earlier_bytes, earlier_date = earlier
        crack = ai.compare_crack(earlier_bytes, image_bytes, earlier_date, now, mime_type)

    # 3. Rainfall
    rain = get_ditwah_rainfall(lat, lng) if demo_mode else get_rainfall(lat, lng)

    # 4. Green / amber / red
    crack_change = crack["change"] if crack and crack.get("same_spot") != "no" else None
    decision = decide_level(signs["signs"], crack_change, rain["rain_24h"], signs["image_usable"])

    report = {
        "id": "r-" + uuid.uuid4().hex[:6],
        "spot_id": spot_id,
        "place": place,
        "lat": lat,
        "lng": lng,
        "taken_at": now,
        "language": language,
        "signs": signs,
        "crack": crack,
        "rain": rain,
        "level": decision["level"],
        "reasons": decision["reasons"],
        "status": "new",
        "demo_mode": demo_mode,
        "stand_ins": list(STAND_INS),
    }

    # 5. What the resident is told
    report["resident_message"] = resident_message(decision["level"], language, place)

    # 6. Summary for the officer (if Gemini is unavailable, fall back to plain reasons)
    try:
        report["officer_summary"] = ai.summarise(report, officer_language)
    except Exception as e:  # keep the report even if the summary fails
        report["officer_summary"] = "; ".join(decision["reasons"])
        report["summary_error"] = str(e)

    return report


# ---------- Run from the terminal ----------
if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Run the BimSanna pipeline on one photo.")
    p.add_argument("photo", help="the new photo")
    p.add_argument("--before", help="an earlier photo of the same spot (optional)")
    p.add_argument("--demo", action="store_true", help="use Ditwah rainfall instead of live")
    p.add_argument("--lang", default="ta", choices=["si", "ta"], help="resident's language")
    p.add_argument("--spot", default="badulla-01")
    p.add_argument("--place", default="Badulla (demo spot)")
    args = p.parse_args()

    mime = ai._mime(args.photo)
    with open(args.photo, "rb") as f:
        photo = f.read()
    before = None
    if args.before:
        with open(args.before, "rb") as f:
            before = (f.read(), "earlier photo")

    result = analyze_report(photo, args.spot, 6.98, 81.05, args.lang, args.demo,
                            place=args.place, mime_type=mime, before=before)

    if STAND_INS:
        print("Using stand-ins for:", ", ".join(STAND_INS), "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"\n>>> LEVEL: {result['level'].upper()}  |  " + " / ".join(result["reasons"]))
