"""GeoCrack - Gemini calls (owner: Haritha).

check_signs(image_bytes)            -> dict  (NBRI warning signs in one photo)
compare_crack(before, after, d1, d2) -> dict (has the crack changed between two photos?)

Needs a .env file in the project folder with:
    GEMINI_API_KEY=your-key
    GEMINI_MODEL=gemini-3.8-flash
"""

import io
import json
import os
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
_default_fallbacks = "gemini-3.6-flash,gemini-3.5-flash-lite"
FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv("GEMINI_FALLBACK_MODELS", _default_fallbacks).split(",")
    if m.strip() and m.strip() != MODEL
]
# Reads GEMINI_API_KEY from the environment. If Gemini doesn't answer within
# 90 seconds, the call stops and is retried instead of hanging forever.
TIMEOUT_MS = 90_000
# A resident waits for the photo check, so it has its own, shorter limits. It normally takes 3 to 5 seconds.
PHOTO_SLOW_S = 8                     # no answer after this: ask the next model as well, the first answer wins
PHOTO_LIMIT_S = 45                   # no answer at all: the officer checks the photo by hand (Level 2)


# Optional backup key (GEMINI_API_KEY_BACKUP), ideally from another Google Cloud project, so a used-up
# daily allowance or a rejected key doesn't stop the app. A key that fails that way is rested for a while
# instead of being retried on every request.
# Several keys can also be given in one setting, separated by commas: GEMINI_API_KEY=key1,key2,key3
API_KEYS = [k for k in dict.fromkeys(
    x.strip() for v in (os.getenv("GEMINI_API_KEY", ""), os.getenv("GEMINI_API_KEY_BACKUP", ""))
    for x in v.split(",")) if k]
KEY_REST_SECONDS = 15 * 60          # longest rest; a short per-minute limit rests 2 min, then 4, 8, 15
_key_idx = 0
_key_rest_until: dict[int, float] = {}
_key_fails: dict[int, int] = {}


# Vertex AI (Google Cloud) instead of an AI Studio key: set GOOGLE_GENAI_USE_VERTEXAI=true and
# GOOGLE_CLOUD_PROJECT (GOOGLE_CLOUD_LOCATION defaults to "global"). Calls then run on the Cloud project
# with Cloud Run's own service account: no API key, no free-tier daily cap, billed to the project.
USE_VERTEX = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").strip().lower() in ("1", "true", "yes")
if USE_VERTEX:
    API_KEYS = []
    os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "global")


def backend_name() -> str:
    """Shown on /api/health and the officer status card: which Gemini service answers."""
    return "Vertex AI" if USE_VERTEX else "Gemini API (AI Studio key)"


def _new_client() -> genai.Client:
    opts = types.HttpOptions(timeout=TIMEOUT_MS)
    if USE_VERTEX:
        return genai.Client(vertexai=True, project=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
                            location=os.getenv("GOOGLE_CLOUD_LOCATION", "global"), http_options=opts)
    if API_KEYS:
        return genai.Client(api_key=API_KEYS[_key_idx], http_options=opts)
    return genai.Client(http_options=opts)


def _key_problem(e: Exception) -> bool:
    """Used-up allowance (429 RESOURCE_EXHAUSTED) or a rejected key (401/403): another key may help.
    Vertex AI has no keys: there a 429 only means "busy right now", so it is retried and the next model is tried."""
    if USE_VERTEX or not isinstance(e, errors.APIError):
        return False
    code = getattr(e, "code", None)
    return code in (401, 403) or (code == 429 and "RESOURCE_EXHAUSTED" in str(e))


class KeysResting(RuntimeError):
    """Every Gemini key is resting after a quota/key error; callers use their no-AI fallback."""


class BudgetStop(KeysResting):
    """This use of AI has reached its part of today's money."""


# Vertex AI is paid and the app is public, so the app stops asking when it has used about this much in one day (USD, our
# own estimate from the prices of 1 Jan 2027; it starts again at 0 when the server restarts). 0 switches the limit off.
# When it is reached every caller uses its no-AI path: reports still arrive and the officer checks them by hand.
# Each use has its own stop line (a part of the day's money), so a busy day on the roads can never use up what
# residents' photos need: Drive Mode stops first, then the chat, then translations and spoken warnings.
# The last 20% is only for photos and voice notes from residents and for reading official warnings ("check").
DAY_LIMIT_USD = float(os.getenv("AI_DAY_LIMIT_USD", "5"))
PRICE = {"quick": 0.0006, "check": 0.006, "agent": 0.015, "voice": 0.004, "chat": 0.01}
STOP_AT = {"quick": 0.5, "chat": 0.6, "other": 0.8, "voice": 0.8, "agent": 0.8, "check": 1.0}
PRICE["other"] = PRICE["photo"] = PRICE["check"]
STOP_AT["photo"] = STOP_AT["check"]
WARN_AT = 0.8
SPENT_FILE = Path("data/ai_spend.json")                      # so the count survives a server restart or sleep
SAVE_EVERY_USD = 0.05
spent = {"day": "", "usd": 0.0, "saved": 0.0}
_spend_lock = threading.Lock()


def _spent_before(today: str) -> float:
    try:
        old = json.loads(SPENT_FILE.read_text(encoding="utf-8"))
        return float(old["usd"]) if old.get("day") == today else 0.0
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return 0.0


def spend(kind: str) -> None:
    """Count one AI call; raises KeysResting when today's limit is used up. Only paid (Vertex AI) calls are counted."""
    if not USE_VERTEX or DAY_LIMIT_USD <= 0:
        return
    with _spend_lock:
        today = time.strftime("%Y-%m-%d")
        if spent["day"] != today:
            before = _spent_before(today)
            spent.update(day=today, usd=before, saved=before)
        if spent["usd"] + PRICE[kind] > DAY_LIMIT_USD * STOP_AT[kind] + 1e-9:
            raise BudgetStop(f"today's AI money for '{kind}' is used up (${DAY_LIMIT_USD * STOP_AT[kind]:g} of ${DAY_LIMIT_USD:g})")
        before, spent["usd"] = spent["usd"], spent["usd"] + PRICE[kind]
        if before < DAY_LIMIT_USD * WARN_AT <= spent["usd"]:
            print(f"AI BUDGET: {WARN_AT:.0%} of today's ${DAY_LIMIT_USD:g} is used. Only residents' photos still use AI.", file=sys.stderr, flush=True)
        if spent["usd"] - spent["saved"] >= SAVE_EVERY_USD:
            try:
                SPENT_FILE.parent.mkdir(exist_ok=True)
                SPENT_FILE.write_text(json.dumps({"day": today, "usd": round(spent["usd"], 4)}), encoding="utf-8")
                spent["saved"] = spent["usd"]
            except OSError as e:
                print("could not save today's AI spending:", e, file=sys.stderr)


def budget() -> dict:
    """Today's AI money for the officer's screen: {} when it is not limited (free keys, or the limit is off)."""
    if not USE_VERTEX or DAY_LIMIT_USD <= 0:
        return {}
    today = time.strftime("%Y-%m-%d")
    usd = spent["usd"] if spent["day"] == today else _spent_before(today)
    on = {k: usd + PRICE[k] <= DAY_LIMIT_USD * STOP_AT[k] + 1e-9 for k in ("quick", "chat", "check")}
    return {"usd": round(usd, 2), "limit": DAY_LIMIT_USD, "pct": min(100, round(100 * usd / DAY_LIMIT_USD)),
            "drive": on["quick"], "chat": on["chat"], "photos": on["check"]}


client = _new_client()


_NETWORK_ERROR_NAMES = {
    "ReadError", "WriteError", "ConnectError", "ReadTimeout", "WriteTimeout",
    "ConnectTimeout", "PoolTimeout", "RemoteProtocolError", "NetworkError",
}


def _retryable(e: Exception) -> bool:
    """Busy (503), rate-limited (429), timeout (504), server blip (500/502) or dropped connection.

    Network errors are recognised by what they are, not by library name, because
    different installs use different versions of the HTTP library (httpx, httpx2...).
    """
    if isinstance(e, errors.APIError):
        return getattr(e, "code", None) in (429, 500, 502, 503, 504)
    seen = e
    while seen is not None:                      # look through the whole error chain
        if isinstance(seen, (ConnectionError, TimeoutError)):
            return True                          # e.g. WinError 10053
        if type(seen).__name__ in _NETWORK_ERROR_NAMES:
            return True
        seen = seen.__cause__ or seen.__context__
    return False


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


_active_model = MODEL


def _call_gemini(contents, config=None, tries=2, kind="other"):
    """Try each API key in turn; a key whose allowance is used up (or that is rejected) rests for a while.
    kind: "photo" when a resident is waiting for a photo check, "check" for a voice note or an official warning,
    "chat", otherwise "other" (see STOP_AT)."""
    global client, _key_idx
    spend(kind)
    keys = max(1, len(API_KEYS))
    last = None
    for _ in range(keys):
        now = time.time()
        if _key_rest_until.get(_key_idx, 0) > now:
            ready = [i for i in range(keys) if _key_rest_until.get(i, 0) <= now]
            if not ready:
                raise last or KeysResting("all Gemini API keys are resting after quota or key errors")
            _key_idx = ready[0]
            client = _new_client()
        try:
            response = _photo_now(contents, config) if kind == "photo" else _call_gemini_models(contents, config, tries)
            _key_fails[_key_idx] = 0
            return response
        except Exception as e:
            if not _key_problem(e):
                raise
            last = e
            n = _key_fails[_key_idx] = _key_fails.get(_key_idx, 0) + 1
            rest = KEY_REST_SECONDS if getattr(e, "code", None) in (401, 403) else min(KEY_REST_SECONDS, 120 * 2 ** (n - 1))
            _key_rest_until[_key_idx] = time.time() + rest
            print(f"Gemini key {_key_idx + 1} of {keys} rests for {rest // 60} min "
                  f"({getattr(e, 'code', '')})", flush=True)
    raise last


def _empty(response) -> bool:
    """A "successful" answer with nothing in it: no text and no tool call."""
    return not getattr(response, "function_calls", None) and not (getattr(response, "text", None) or "").strip()


def first_answer(ask, models, slow_s, limit_s=None, stop=lambda e: False):
    """ask(model) for the first model. When it is slow or fails, the next one is asked too and the first answer wins.
    stop(error): asking other models cannot help. Raises when none answers."""
    last, models, running = None, list(models), set()
    end = time.monotonic() + limit_s if limit_s else None
    pool = ThreadPoolExecutor(max_workers=max(1, len(models)))
    try:
        while models or running:
            if models:
                running.add(pool.submit(ask, models.pop(0)))
            left = [x for x in (slow_s if models else None, end - time.monotonic() if end else None) if x is not None]
            if left and min(left) <= 0:
                break
            done, running = wait(running, timeout=min(left) if left else None, return_when=FIRST_COMPLETED)
            for job in done:
                try:
                    return job.result()
                except Exception as e:
                    last = e
                    if stop(e):
                        models.clear()
        raise last or TimeoutError("no model answered in time")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _photo_now(contents, config):
    """The photo check a resident is waiting for. One slow or busy model must not keep them waiting."""
    shared = client              # held here: another thread may replace it, and the library closes a client nobody holds

    def ask(model):
        if model != MODEL:
            spend("photo")       # the first model is already counted
        try:
            r = shared.models.generate_content(model=model, contents=contents, config=config)
            if _empty(r):
                raise ConnectionError("empty answer")
        except Exception as e:
            print(f"photo check: {model} {type(e).__name__} {getattr(e, 'code', '') or ''}", flush=True)
            if _retryable(e):
                time.sleep(1.5)  # a short breath before the next one is asked
            raise
        if model != MODEL:
            print(f"photo check: {model} answered first", flush=True)
        return r
    order = [MODEL, *FALLBACK_MODELS]
    return first_answer(ask, order + order, PHOTO_SLOW_S, PHOTO_LIMIT_S,
                        stop=lambda e: _key_problem(e) or getattr(e, "code", None) == 400)


def _call_gemini_models(contents, config=None, tries=2):
    """Call Gemini with retries on 429/5xx or dropped connections (e.g. WinError 10053).

    If the current model stays overloaded (503/504/429), automatically falls back to
    the remaining models in [MODEL, *FALLBACK_MODELS] and sticks with the working
    one for the rest of the run so later pipeline steps don't stall again.
    On a dropped connection, recreate the HTTP client so the retry opens a fresh
    socket instead of reusing an aborted pooled connection.
    """
    global client, _active_model
    all_models = [MODEL, *FALLBACK_MODELS]
    models_to_try = [_active_model] + [m for m in all_models if m != _active_model]
    last_error = None

    for idx, model_name in enumerate(models_to_try):
        model_tries = tries if idx == 0 else 2
        for attempt in range(model_tries):
            try:
                kwargs = {"model": model_name, "contents": contents}
                if config is not None:
                    kwargs["config"] = config
                held = client        # see _photo_now
                response = held.models.generate_content(**kwargs)
                if attempt < model_tries - 1 and _empty(response):    # happens now and then: ask once more
                    print(f"Gemini ({model_name}) sent an empty answer, asking once more...", flush=True)
                    continue
                _active_model = model_name
                return response
            except Exception as e:
                last_error = e
                code = getattr(e, "code", None) if isinstance(e, errors.APIError) else None
                # If a fallback model name doesn't exist (404), skip straight to the next one.
                if idx > 0 and code == 404:
                    break
                # Used-up allowance or rejected key: other models share it, so let the key loop decide.
                if _key_problem(e):
                    raise
                if not _retryable(e):
                    raise
                if not isinstance(e, errors.APIError):
                    client = _new_client()
                if attempt < model_tries - 1:
                    wait = 3 * 2 ** attempt
                    print(
                        f"Gemini ({model_name}) busy or connection dropped ({type(e).__name__}), "
                        f"retrying in {wait}s...",
                        flush=True,
                    )
                    time.sleep(wait)
        if idx < len(models_to_try) - 1:
            print(
                f"Gemini ({model_name}) unavailable, switching to fallback {models_to_try[idx + 1]}...",
                flush=True,
            )

    raise last_error


# Speed: a photo check is a short, structured answer, so Gemini's long "thinking" mostly adds waiting
# (Round 1 judges saw ~1 minute per photo). Keep it low; BIMSANNA_FAST_THINKING=0 switches this off.
FAST_THINKING = os.getenv("BIMSANNA_FAST_THINKING", "1") == "1"


def _low_thinking():
    """A ThinkingConfig asking for little thinking, in whichever form this SDK version knows."""
    if not FAST_THINKING or not hasattr(types, "ThinkingConfig"):
        return None
    for kw in ({"thinking_level": "low"}, {"thinking_budget": 512}):
        try:
            return types.ThinkingConfig(**kw)
        except Exception:
            continue
    return None


def _ask(parts, system_prompt, schema, tries=2, fast=False, kind="check"):
    """Send images + text to Gemini and return the JSON answer as a Python dict."""
    def config(thinking):
        extra = {"thinking_config": thinking} if thinking is not None else {}
        return types.GenerateContentConfig(system_instruction=system_prompt, response_mime_type="application/json",
                                           response_schema=schema, **extra)
    thinking = _low_thinking() if fast else None
    try:
        response = _call_gemini(parts, config=config(thinking), tries=tries, kind=kind)
    except Exception as e:
        if thinking is None or "think" not in str(e).lower():
            raise
        response = _call_gemini(parts, config=config(None), tries=tries, kind=kind)    # this model has no thinking setting
    return json.loads(response.text)


MAX_SIDE = 1280  # pixels; still plenty of detail for cracks, and a smaller upload is faster


def _shrink(image_bytes: bytes, mime_type: str) -> tuple[bytes, str]:
    """Resize big phone photos to at most MAX_SIDE pixels, as JPEG.

    Phone photos are often 4-8 MB; large uploads are slow and more likely to be
    cut off. If anything goes wrong, the original photo is used unchanged.
    """
    try:
        from PIL import Image, ImageOps
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes)))
        if max(img.size) <= MAX_SIDE and len(image_bytes) < 1_500_000:
            return image_bytes, mime_type
        img.thumbnail((MAX_SIDE, MAX_SIDE))
        out = io.BytesIO()
        img.convert("RGB").save(out, format="JPEG", quality=88)
        return out.getvalue(), "image/jpeg"
    except Exception:
        return image_bytes, mime_type


def check_signs(image_bytes: bytes, mime_type: str = "image/jpeg") -> dict:
    """Look for NBRI landslide warning signs in one photo."""
    image_bytes, mime_type = _shrink(image_bytes, mime_type)
    parts = [
        types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
        "Check this photo.",
    ]
    return _ask(parts, SIGN_PROMPT, SIGN_SCHEMA, fast=True, kind="photo")


def compare_crack(before: bytes, after: bytes, before_date: str, after_date: str,
                  mime_type: str = "image/jpeg") -> dict:
    """Compare an earlier and a later photo of the same crack."""
    before, before_mime = _shrink(before, mime_type)
    after, after_mime = _shrink(after, mime_type)
    parts = [
        f"Image 1, taken {before_date}:",
        types.Part.from_bytes(data=before, mime_type=before_mime),
        f"Image 2, taken {after_date}:",
        types.Part.from_bytes(data=after, mime_type=after_mime),
        "Compare these two photos.",
    ]
    return _ask(parts, CRACK_PROMPT, CRACK_SCHEMA, fast=True)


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
    return _call_gemini(prompt).text.strip()


def translate(text: str, to_lang: str, from_lang: str | None = None) -> str:
    """Translate a resident's note (or any short text) into Sinhala, Tamil or English.

    Used only for free text people type. Buttons and warning messages come from
    fixed, checked translations (i18n.py, messages.py), never from this.
    """
    target = LANGUAGE_NAMES.get(to_lang, "English")
    source = f" from {LANGUAGE_NAMES[from_lang]}" if from_lang in LANGUAGE_NAMES else ""
    prompt = (
        f"Translate this message{source} into natural, plain {target} as used in Sri Lanka. "
        f"It may be code-mixed (Singlish or Tanglish). Keep place names, numbers and units "
        f"exactly as they are. Do not add or remove information. Reply with the translation only."
        f"\n\nMessage: {text}"
    )
    return _call_gemini(prompt).text.strip()


# ---------- Road hazards (added Tue 8 Dec) ----------

HAZARD_PROMPT = (
    "You help Grama Niladhari officers in Sri Lanka clear roads after heavy rain. Look at this "
    "photo of a road. Say what is blocking or damaging the road, if anything: a fallen tree, "
    "rocks or a rockfall, mud or soil from a landslide, the road surface collapsed or cracked, "
    "or flood water. Then say how much of the road is blocked: completely blocked, one lane "
    "blocked, passable with caution, or not blocked. Give a confidence from 0 to 1 and one "
    "sentence of visible evidence. If the photo is blurry, dark or does not show a road, set "
    "image_usable to false. Never say a road is safe."
)

# What does not count as a road hazard. The quick look and Roar AI get the same rule, so their answers can be compared.
NOT_HAZARDS = (
    "Normal traffic, parked vehicles, people, animals, shadows, small potholes, old surface cracks and road works signs are not "
    "hazards: answer none. A road that is only wet from rain is not a hazard either, also when it shines, has puddles or has a "
    "little water running along its edge: answer none. Flood water means water that covers the road so that its surface cannot be seen."
)

HAZARD_SCHEMA = {
    "type": "object",
    "properties": {
        "image_usable": {"type": "boolean"},
        "hazard_type": {"type": "string", "enum": [
            "fallen_tree", "rocks_or_rockfall", "mud_or_landslide_debris",
            "road_collapse_or_crack", "flood_water", "other", "none"]},
        "blockage": {"type": "string", "enum": [
            "completely_blocked", "one_lane_blocked", "passable_with_caution", "not_blocked"]},
        "confidence": {"type": "number"},
        "evidence": {"type": "string"},
    },
    "required": ["image_usable", "hazard_type", "blockage", "confidence", "evidence"],
}


def check_road_hazard(image_bytes: bytes, mime_type: str = "image/jpeg") -> dict:
    """What is on the road, and how blocked is it?"""
    image_bytes, mime_type = _shrink(image_bytes, mime_type)
    parts = [types.Part.from_bytes(data=image_bytes, mime_type=mime_type), "Check this road."]
    return _ask(parts, HAZARD_PROMPT, HAZARD_SCHEMA, kind="photo")


# ---------- Voice notes (added Tue 8 Dec) ----------

def transcribe_note(audio_bytes: bytes, mime_type: str = "audio/wav") -> dict:
    """A resident's voice note -> {"text": what they said, in their language, "language": si/ta/en}."""
    response = _call_gemini(
        [types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
         "Write down exactly what this person says, in the language they speak "
         "(Sinhala, Tamil or English; code-mixing is fine). Do not translate or add anything."],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema={"type": "object", "properties": {
                "text": {"type": "string"},
                "language": {"type": "string", "enum": ["si", "ta", "en"]}},
                "required": ["text", "language"]},
        ),
        kind="check",
    )
    return json.loads(response.text)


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
