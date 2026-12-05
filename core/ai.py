"""BimSanna - Gemini calls (owner: Haritha).

check_signs(image_bytes)            -> dict  (NBRO warning signs in one photo)
compare_crack(before, after, d1, d2) -> dict (has the crack changed between two photos?)

Needs a .env file in the project folder with:
    GEMINI_API_KEY=your-key
    GEMINI_MODEL=gemini-3.6-flash
"""

import json
import os
import sys
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
client = genai.Client()  # reads GEMINI_API_KEY from the environment


# ---------- Prompts (same as the ones tested in AI Studio) ----------

SIGN_PROMPT = (
    "You support Sri Lanka's landslide early-warning process. Look only for these NBRO "
    "pre-landslide warning signs: ground cracks; cracks in walls or floors of buildings on "
    "slopes; leaning trees, posts or fences; new springs or seepage; muddy water; springs that "
    "are blocked or have disappeared; bulging or slumping slopes; fallen rocks or soil. For each "
    "sign you can actually see, give its type, severity, confidence (0 to 1) and one sentence of "
    "visible evidence. Do not report signs you cannot see. Hairline plaster cracks and old cracks "
    "with paint or moss inside are low severity. If the photo is blurry, dark, too far away or "
    "unrelated, set image_usable to false. Never say a place is safe. "
    "Use medium or high only when there is evidence of movement: edges offset or at different "
    "heights, a crack wider than about 5 mm, freshly exposed soil or roots, several leaning "
    "objects, or water coming out of the ground. A single crack in a flat path or driveway with "
    "no offset, or one leaning tree with intact roots and undisturbed soil, is low."
)

CRACK_PROMPT = (
    "Image 1 is the earlier photo, image 2 the later photo, of the same spot with the same coin "
    "for scale. First decide whether both show the same spot, using the crack's shape and the "
    "background. Then compare the crack's width and length against the coin. If the angle, "
    "distance or lighting differ too much to judge, answer cannot_tell. Chalk marks, stickers or "
    "lines drawn by the resident are reference markers, not part of the crack. Judge only the "
    "crack itself."
)

# ---------- Output schemas (same as AI Studio) ----------

SIGN_SCHEMA = {
    "type": "object",
    "properties": {
        "image_usable": {"type": "boolean"},
        "quality_issue": {
            "type": "string",
            "enum": ["none", "blurry", "too_dark", "too_far", "not_relevant"],
        },
        "signs": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": [
                            "ground_crack", "wall_or_floor_crack", "leaning_tree_post_or_fence",
                            "new_spring_or_seepage", "muddy_water", "spring_blocked_or_gone",
                            "slope_bulge_or_slump", "fallen_rocks_or_soil",
                        ],
                    },
                    "severity": {"type": "string", "enum": ["low", "medium", "high"]},
                    "confidence": {"type": "number"},
                    "evidence": {"type": "string"},
                },
                "required": ["type", "severity", "confidence", "evidence"],
            },
        },
        "scale_reference_visible": {"type": "boolean"},
    },
    "required": ["image_usable", "quality_issue", "signs", "scale_reference_visible"],
}

CRACK_SCHEMA = {
    "type": "object",
    "properties": {
        "same_spot": {"type": "string", "enum": ["yes", "probably", "no"]},
        "change": {
            "type": "string",
            "enum": ["wider", "longer", "new_cracks", "no_visible_change", "cannot_tell"],
        },
        "confidence": {"type": "number"},
        "evidence": {"type": "string"},
    },
    "required": ["same_spot", "change", "confidence", "evidence"],
}


def _ask(parts, system_prompt, schema, tries=4):
    """Send images + text to Gemini and return the JSON answer as a Python dict.

    If Gemini is busy (503) or we hit the free-tier rate limit (429),
    wait and try again: 5s, 10s, 20s.
    """
    for attempt in range(tries):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=parts,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
            return json.loads(response.text)
        except errors.APIError as e:
            busy = getattr(e, "code", None) in (429, 503)
            if not busy or attempt == tries - 1:
                raise
            wait = 5 * 2 ** attempt
            print(f"Gemini busy ({e.code}), retrying in {wait}s...")
            time.sleep(wait)


def check_signs(image_bytes: bytes, mime_type: str = "image/jpeg") -> dict:
    """Look for NBRO landslide warning signs in one photo."""
    parts = [
        types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
        "Check this photo.",
    ]
    return _ask(parts, SIGN_PROMPT, SIGN_SCHEMA)


def compare_crack(before: bytes, after: bytes, before_date: str, after_date: str,
                  mime_type: str = "image/jpeg") -> dict:
    """Compare an earlier and a later photo of the same crack."""
    parts = [
        f"Image 1, taken {before_date}:",
        types.Part.from_bytes(data=before, mime_type=mime_type),
        f"Image 2, taken {after_date}:",
        types.Part.from_bytes(data=after, mime_type=mime_type),
        "Compare these two photos.",
    ]
    return _ask(parts, CRACK_PROMPT, CRACK_SCHEMA)


LANGUAGE_NAMES = {"si": "Sinhala", "ta": "Tamil", "en": "English"}


def summarise(report: dict, language: str = "si") -> str:
    """Two plain sentences for the Grama Niladhari, in Sinhala, Tamil or English."""
    facts = {
        "place": report.get("place"),
        "level": report.get("level"),
        "reasons": report.get("reasons"),
        "signs": [
            {k: s.get(k) for k in ("type", "severity")}
            for s in (report.get("signs") or {}).get("signs", [])
        ],
        "crack_change": (report.get("crack") or {}).get("change"),
        "rain_24h_mm": (report.get("rain") or {}).get("rain_24h"),
    }
    prompt = (
        f"Using only these facts, write two plain sentences in "
        f"{LANGUAGE_NAMES.get(language, 'Sinhala')} for a Grama Niladhari: the alert level, "
        f"the warning signs seen, any change since the last photo, and the rainfall. "
        f"Do not add facts. Facts: {json.dumps(facts, ensure_ascii=False)}"
    )
    for attempt in range(4):
        try:
            response = client.models.generate_content(model=MODEL, contents=prompt)
            return response.text.strip()
        except errors.APIError as e:
            if getattr(e, "code", None) not in (429, 503) or attempt == 3:
                raise
            time.sleep(5 * 2 ** attempt)


def _mime(path: str) -> str:
    return "image/png" if path.lower().endswith(".png") else "image/jpeg"


# ---------- Quick manual test ----------
# One photo:   python -m core.ai eval/photos/sign_01.jpg
# Two photos:  python -m core.ai eval/photos/crack_day1.jpg eval/photos/crack_day2.jpg
if __name__ == "__main__":
    paths = sys.argv[1:] or ["eval/photos/sign_01.jpg"]
    if len(paths) == 1:
        with open(paths[0], "rb") as f:
            result = check_signs(f.read(), _mime(paths[0]))
    else:
        with open(paths[0], "rb") as f1, open(paths[1], "rb") as f2:
            result = compare_crack(f1.read(), f2.read(), "day 1", "day 2", _mime(paths[0]))
    print(json.dumps(result, indent=2, ensure_ascii=False))