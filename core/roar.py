"""core/roar.py - a second opinion on road photos from another AI model, through Roar AI.

Gemini looks first. Roar AI's Sri Lanka-hosted vision model then looks at the same photo without being told
what Gemini said, and the officer sees whether the two agree. It never confirms, dismisses or changes a report.

Off unless both settings are present (the app then works exactly the same without it):
    ROAR_API_KEY      a key made for this app, kept in .env or Secret Manager, never in the code
    ROAR_BASE_URL     the address given with the key (OpenAI-compatible, ends in /v1)
    ROAR_MODEL        optional, default qwen3.8-27b-lk
"""
from __future__ import annotations

import base64
import json
import os
import re
import time

import requests

MODEL = os.getenv("ROAR_MODEL", "qwen3.8-27b-lk").strip()
TIMEOUT_S = 45


def _key() -> str:
    return os.getenv("ROAR_API_KEY", "").strip()


def _base() -> str:
    return os.getenv("ROAR_BASE_URL", "").strip().rstrip("/")


def is_on() -> bool:
    return bool(_key() and _base())


def _json_from(text: str) -> dict:
    """The answer as a dict, also when the model wraps it in ``` or adds a sentence before it."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON in the answer")
    return json.loads(m.group(0))


def _clean(d: dict) -> dict:
    """Only values the app knows. Anything else counts as 'cannot tell', never as a hazard."""
    from core.ai import HAZARD_SCHEMA
    p = HAZARD_SCHEMA["properties"]
    kind = str(d.get("hazard_type") or "")
    blk = str(d.get("blockage") or "")
    try:
        conf = min(1.0, max(0.0, float(d.get("confidence"))))
    except (TypeError, ValueError):
        conf = None
    return {"image_usable": bool(d.get("image_usable", True)),
            "hazard_type": kind if kind in p["hazard_type"]["enum"] else None,
            "blockage": blk if blk in p["blockage"]["enum"] else None,
            "confidence": conf, "evidence": str(d.get("evidence") or "")[:400]}


def second_opinion(image: bytes, mime: str = "image/jpeg") -> dict:
    """What Roar AI's model sees on the road. Raises when the service is off or fails."""
    if not is_on():
        raise RuntimeError("Roar AI is off")
    from core.ai import HAZARD_PROMPT, HAZARD_SCHEMA, NOT_HAZARDS, _shrink
    image, mime = _shrink(image, mime)
    enums = {k: v.get("enum") for k, v in HAZARD_SCHEMA["properties"].items() if v.get("enum")}
    ask = (f"{HAZARD_PROMPT} {NOT_HAZARDS} Answer with one JSON object only, with these keys: image_usable (true or false), "
           f"hazard_type (one of {enums['hazard_type']}), blockage (one of {enums['blockage']}), "
           "confidence (0 to 1), evidence (one sentence).")
    t0 = time.time()
    r = requests.post(f"{_base()}/chat/completions", timeout=TIMEOUT_S, headers={"Authorization": f"Bearer {_key()}"}, json={
        "model": MODEL, "temperature": 0, "max_tokens": 700,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": ask},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(image).decode()}"}}]}]})
    r.raise_for_status()
    out = _clean(_json_from(r.json()["choices"][0]["message"]["content"]))
    return {**out, "model": MODEL, "seconds": round(time.time() - t0, 1)}


def agrees(first: dict | None, second: dict | None) -> str:
    """'yes' both see the same kind of hazard, 'partly' both see a hazard of another kind, 'no' only one sees any,
    '' when either has no answer or could not see a road in the photo. Rocks, mud and a collapsed edge are one family: photos of a slip often show all three."""
    if not first or not second or not first.get("hazard_type") or not second.get("hazard_type"):
        return ""
    if not first.get("image_usable", True) or not second.get("image_usable", True):
        return ""
    a, b = first["hazard_type"], second["hazard_type"]
    if (a == "none") != (b == "none"):
        return "no"
    slip = {"rocks_or_rockfall", "mud_or_landslide_debris", "road_collapse_or_crack"}
    return "yes" if a == b or (a in slip and b in slip) else "partly"
