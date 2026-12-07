"""BimSanna - the safety rules: GREEN, AMBER or RED (owner: Heashalla).

In plain words: Gemini tells us what it SEES in the photo. These rules DECIDE
how serious it is. The rules are fixed and written here, so anyone can read
and check them. The AI never decides the level on its own.

The rainfall numbers come from NBRO's warning levels:
    100 mm of rain in 24 hours = NBRO Level 2 (Amber)
    150 mm of rain in 24 hours = NBRO Level 3 (Red, evacuate)

We always check RED first, then AMBER. If nothing matches, it's GREEN.
GREEN never means "safe" - it means "no warning sign found in this photo".
"""

RAIN_AMBER_MM = 100   # NBRO Level 2
RAIN_RED_MM = 150     # NBRO Level 3


def decide_level(signs, crack_change, rain_24h, image_usable):
    """Decide the alert level.

    signs        - the list of warning signs Gemini found, for example
                   [{"type": "ground_crack", "severity": "medium", "confidence": 0.8, ...}]
    crack_change - "wider", "longer", "new_cracks", "no_visible_change",
                   "cannot_tell", or None if there is no earlier photo
    rain_24h     - rain in the last 24 hours, in mm
    image_usable - False if the photo was blurry, dark or not relevant

    Returns {"level": "red" / "amber" / "green", "reasons": ["...", ...]}
    """
    rain_24h = rain_24h or 0

    # Signs that are medium or high (the ones that matter)
    strong = [s for s in signs if s["severity"] in ("medium", "high")]
    # The different kinds of strong sign (two ground cracks count as one kind)
    strong_types = {s["type"] for s in strong}

    # ---------- RED: any one of these is enough ----------
    red = []
    if rain_24h >= RAIN_RED_MM and any(s["confidence"] >= 0.5 for s in strong):
        red.append(f"Warning sign seen and {rain_24h:.0f} mm of rain in 24 hours "
                   f"(NBRO Level 3 is {RAIN_RED_MM} mm)")
    if crack_change == "wider" and rain_24h >= RAIN_AMBER_MM:
        red.append(f"Crack is wider than in the last photo and {rain_24h:.0f} mm "
                   f"of rain in 24 hours")
    if len(strong_types) >= 2:
        red.append(f"{len(strong_types)} different warning signs seen together")
    if rain_24h >= RAIN_AMBER_MM and any(
            s["severity"] == "high" and s["confidence"] >= 0.7 for s in signs):
        red.append(f"Serious warning sign seen and {rain_24h:.0f} mm of rain in 24 hours")
    if red:
        return {"level": "red", "reasons": red}

    # ---------- AMBER: any one of these is enough ----------
    amber = []
    if strong:
        amber.append("Warning sign seen: " + ", ".join(sorted(strong_types)))
    if crack_change == "wider":
        amber.append("Crack is wider than in the last photo")
    if rain_24h >= RAIN_AMBER_MM and signs:
        amber.append(f"Sign seen and {rain_24h:.0f} mm of rain in 24 hours "
                     f"(NBRO Level 2 is {RAIN_AMBER_MM} mm)")
    if not image_usable:
        amber.append("Photo could not be checked properly - please send a clearer photo")
    if any(s["confidence"] < 0.5 for s in signs):
        amber.append("The AI is not sure about what it saw - please send another photo")
    if amber:
        return {"level": "amber", "reasons": amber}

    # ---------- GREEN ----------
    return {"level": "green",
            "reasons": ["No warning sign found in this photo. Keep watching and "
                        "report again if anything changes."]}

