"""core/trust.py — signals that help the GN officer judge a report (owner: Haritha).

None of these decide anything and none of them hide a report: an emergency is never blocked.
They are shown on the officer's card next to the report, so the officer can call back or visit first.

    fingerprint(image)        exact hash + a small "looks the same" hash of the photo
    same_photo(reports, fp)   an earlier report with the same (or nearly the same) photo
    web_check(image)          Google Cloud Vision web detection: is this photo already on the web?
    recaptcha_score(token)    Google reCAPTCHA: likely a person (1.0) or a script (0.0)
    allow(key, n, seconds)    simple limit per device, e.g. 6 reports an hour without an account
    device_key(device, ip)    a fingerprint made with a secret key; the raw device id and IP are never stored
    record(reports, ...)      earlier reports from the same device or account, and how many were dismissed

Google services are optional: each one is used only when its setting is present, so the app
runs the same without them (tests, laptop demo).
    VISION_WEB_CHECK=1        turn on the Cloud Vision check (Cloud Run's service account, or VISION_API_KEY)
    RECAPTCHA_SITE_KEY / RECAPTCHA_SECRET   turn on reCAPTCHA for reports sent without an account
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import os
import threading
import time
from collections import defaultdict, deque

import requests

from core import keys

VISION_ON = os.getenv("VISION_WEB_CHECK", "").strip().lower() in ("1", "true", "yes")
VISION_KEY = os.getenv("VISION_API_KEY", "").strip()
RECAPTCHA_SITE_KEY = os.getenv("RECAPTCHA_SITE_KEY", "").strip()
RECAPTCHA_SECRET = os.getenv("RECAPTCHA_SECRET", "").strip()
RECAPTCHA_LOW = 0.3          # below this the card says "may be automated"; the report is still kept

# ---------- photo fingerprints ----------

def _dhash(image: bytes) -> str | None:
    """64-bit difference hash: survives resizing and re-compression, so a re-sent photo still matches."""
    try:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(image))).convert("L").resize((9, 8))
        px = im.tobytes()
        bits = "".join("1" if px[r * 9 + c] > px[r * 9 + c + 1] else "0" for r in range(8) for c in range(8))
        return f"{int(bits, 2):016x}"
    except Exception:
        return None


def fingerprint(image: bytes) -> dict:
    return {"sha": hashlib.sha256(image).hexdigest(), "dhash": _dhash(image)}


def _distance(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def same_photo(reports: list[dict], fp: dict, exclude_id: str | None = None, max_bits: int = 5) -> dict | None:
    """The earliest other report whose photo is the same file, or looks the same (<= max_bits of 64 differ)."""
    best = None
    for r in reports:
        other = r.get("photo_fp") or {}
        if r.get("id") == exclude_id or not other:
            continue
        hit = other.get("sha") == fp.get("sha") or (
            fp.get("dhash") and other.get("dhash") and _distance(fp["dhash"], other["dhash"]) <= max_bits)
        if hit and (best is None or (r.get("taken_at") or "") < (best.get("taken_at") or "")):
            best = r
    return best


# ---------- Google Cloud Vision: is this photo already on the web? ----------

VISION_URL = "https://vision.googleapis.com/v1/images:annotate"


def _vision_post(body: dict) -> dict:
    if VISION_KEY:
        r = requests.post(VISION_URL, params={"key": VISION_KEY}, json=body, timeout=20)
    else:   # Cloud Run: the service account, no key
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        r = AuthorizedSession(creds).post(VISION_URL, json=body, timeout=20)
    r.raise_for_status()
    return r.json()


def web_check(image: bytes) -> dict | None:
    """Returns {"full": n, "partial": n, "pages": [...], "found": bool} or None when switched off.
    full = the same picture found on the web; partial = a cropped or edited copy."""
    if not VISION_ON:
        return None
    try:
        out = _vision_post({"requests": [{
            "image": {"content": base64.b64encode(image).decode()},
            "features": [{"type": "WEB_DETECTION", "maxResults": 5}]}]})
        web = (out.get("responses") or [{}])[0].get("webDetection") or {}
        full = len(web.get("fullMatchingImages") or [])
        partial = len(web.get("partialMatchingImages") or [])
        pages = [p.get("url") for p in (web.get("pagesWithMatchingImages") or []) if p.get("url")][:3]
        return {"full": full, "partial": partial, "pages": pages, "found": bool(full or partial),
                "checked_by": "Google Cloud Vision"}
    except Exception as e:      # never stops a report
        return {"error": str(e)[:160], "found": False, "checked_by": "Google Cloud Vision"}


# ---------- Google reCAPTCHA ----------

def recaptcha_on() -> bool:
    return bool(RECAPTCHA_SITE_KEY and RECAPTCHA_SECRET)


def recaptcha_score(token: str | None, action: str = "") -> float | None:
    """None = not checked (switched off, or Google did not answer). Never used to refuse an emergency."""
    if not recaptcha_on():
        return None
    if not token:
        return 0.0
    try:
        r = requests.post("https://www.google.com/recaptcha/api/siteverify",
                          data={"secret": RECAPTCHA_SECRET, "response": token}, timeout=8).json()
        if not r.get("success"):
            return 0.0
        if action and r.get("action") and r["action"] != action:
            return 0.0
        return float(r.get("score", 0.0))
    except Exception:
        return None


# ---------- limits per device ----------

_hits: dict[str, deque] = defaultdict(deque)
_hits_lock = threading.Lock()


def allow(key: str, n: int, seconds: int) -> bool:
    """True if this key has done fewer than n things in the last `seconds` (and records this one)."""
    now = time.time()
    with _hits_lock:
        q = _hits[key]
        while q and q[0] <= now - seconds:
            q.popleft()
        if len(q) >= n:
            return False
        q.append(now)
        return True


def reset_limits() -> None:
    with _hits_lock:
        _hits.clear()


def device_key(device: str | None, ip: str | None) -> str | None:
    raw = (device or "").strip()[:64] or (f"ip:{ip}" if ip else "")
    return hmac.new(keys.device_key(), raw.encode(), hashlib.sha256).hexdigest()[:16] if raw else None


def record(reports: list[dict], device: str | None, user_id: str | None, exclude_id: str | None = None) -> dict:
    """Earlier reports from the same device or account: how many, and how many the GN dismissed."""
    mine = [r for r in reports if r.get("id") != exclude_id and (
        (device and r.get("device") == device) or (user_id and r.get("reported_by") == user_id))]
    dismissed = sum(1 for r in mine if r.get("dismissed") or r.get("verification_status") == "rejected")
    return {"earlier": len(mine), "dismissed": dismissed}
