"""GeoCrack - the safety rules: RED, AMBER, YELLOW or GREEN (owner: Heashalla).

In plain words: Gemini tells us what it SEES in the photo. These rules DECIDE
how serious it is. The rules are fixed and written here, so anyone can read
and check them. The AI never decides the level on its own.

The levels and rainfall numbers follow NBRI's (formerly NBRO's) Landslide Early Warning:
     75 mm of rain in 24 hours = Level 1  Watch       (yellow)
    100 mm of rain in 24 hours = Level 2  Alert       (amber)  - be ready to leave
    150 mm of rain in 24 hours = Level 3  Evacuation  (red)    - leave now

The AI comparing two photos of one crack is the weakest part of the system (1 of 2 test pairs exactly right), so
"the crack is wider" never makes Level 3 by itself, not even in heavy rain. It makes Level 2 and "check_growth":
the officer gets both photos near the top of the queue and decides.

    red    -> "Level 3 - Evacuate now"
    amber  -> "Level 2 - Be ready"
    yellow -> "Level 1 - Watch"
    green  -> "No warning signs"   (NOT an NBRI level, and never "safe")

We always check RED first, then AMBER, then YELLOW. If nothing matches, it's GREEN.
"""

RAIN_YELLOW_MM = 75   # NBRI Level 1 (Watch)
RAIN_AMBER_MM = 100   # NBRI Level 2
RAIN_RED_MM = 150     # NBRI Level 3
SURE = 0.5            # a sign the AI is less sure of than this cannot help to make Level 3


def decide_level(signs, crack_change, rain_24h, image_usable, nbro_level=0):
    """Decide the alert level.

    signs        - the list of warning signs Gemini found, for example
                   [{"type": "ground_crack", "severity": "medium", "confidence": 0.8, ...}]
    crack_change - "wider", "longer", "new_cracks", "no_visible_change",
                   "cannot_tell", or None if there is no earlier photo
    rain_24h     - rain in the last 24 hours, in mm
    image_usable - False if the photo was blurry, dark or not relevant
    nbro_level   - 0-3: NBRI's official warning level for this DS division right now
                   (from nbro_feed.py). A sign seen inside an NBRI Level 2/3 area is
                   taken more seriously.

    Returns {"level": "red" / "amber" / "yellow" / "green", "reasons": ["...", ...]}
    and "check_growth": True when an officer should compare the two photos soon
    """
    rain_24h = rain_24h or 0

    # Signs that are medium or high (the ones that matter)
    strong = [s for s in signs if s["severity"] in ("medium", "high")]
    # The different kinds of strong sign (two ground cracks count as one kind)
    strong_types = {s["type"] for s in strong}
    sure_types = {s["type"] for s in strong if s["confidence"] >= SURE}
    # The AI thinks the crack grew while it rained hard: an officer compares the photos soon
    growth = crack_change == "wider" and rain_24h >= RAIN_AMBER_MM
    flag = {"check_growth": True} if growth else {}

    # ---------- RED: any one of these is enough ----------
    red = []
    if rain_24h >= RAIN_RED_MM and sure_types:
        red.append(f"Warning sign seen and {rain_24h:.0f} mm of rain in 24 hours "
                   f"(NBRI Level 3 is {RAIN_RED_MM} mm)")
    if len(sure_types) >= 2:
        red.append(f"{len(sure_types)} different warning signs seen together")
    if rain_24h >= RAIN_AMBER_MM and any(
            s["severity"] == "high" and s["confidence"] >= 0.7 for s in signs):
        red.append(f"Serious warning sign seen and {rain_24h:.0f} mm of rain in 24 hours")
    if nbro_level >= 3 and strong:
        red.append("Warning sign seen inside an area where NBRI has issued Level 3 (evacuation)")
    if red:
        return {"level": "red", "reasons": red, **flag}

    # ---------- AMBER: any one of these is enough ----------
    amber = []
    if strong:
        amber.append("Warning sign seen: " + ", ".join(sorted(strong_types)))
    if growth:
        amber.append(f"The AI thinks the crack is wider than in the last photo, and {rain_24h:.0f} mm of rain "
                     f"fell in 24 hours. An officer must compare the two photos")
    elif crack_change == "wider":
        amber.append("Crack is wider than in the last photo")
    if rain_24h >= RAIN_AMBER_MM and signs:
        amber.append(f"Sign seen and {rain_24h:.0f} mm of rain in 24 hours "
                     f"(NBRI Level 2 is {RAIN_AMBER_MM} mm)")
    if not image_usable:
        amber.append("Photo could not be checked properly - please send a clearer photo")
    if any(s["confidence"] < SURE for s in signs):
        amber.append("The AI is not sure about what it saw - please send another photo")
    if nbro_level >= 2 and signs:
        amber.append(f"Warning sign seen inside an area where NBRI has issued Level {nbro_level}")
    if amber:
        return {"level": "amber", "reasons": amber, **flag}

    # ---------- YELLOW (Level 1 - Watch): any one of these is enough ----------
    yellow = []
    if signs:
        yellow.append("Small warning sign seen: " + ", ".join(sorted({s["type"] for s in signs}))
                      + " - keep watching it")
    if crack_change in ("longer", "new_cracks"):
        yellow.append("The crack has changed since the last photo")
    if nbro_level >= 1:
        yellow.append(f"NBRI has issued a Level {nbro_level} landslide warning for this area")
    if rain_24h >= RAIN_YELLOW_MM:
        yellow.append(f"{rain_24h:.0f} mm of rain in 24 hours (NBRI Level 1 is {RAIN_YELLOW_MM} mm)")
    if yellow:
        return {"level": "yellow", "reasons": yellow}

    # ---------- GREEN ----------
    return {"level": "green",
            "reasons": ["No warning sign found in this photo. Keep watching and "
                        "report again if anything changes."]}

