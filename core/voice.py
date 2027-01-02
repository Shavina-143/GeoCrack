"""core/voice.py - the spoken driver warnings, made with Gemini text to speech.

There are 54 fixed warnings (6 hazards x 3 blockages x 3 languages, see core/drive.py). Each one is made once and kept in
data/voices, so a warning plays at once, costs nothing the second time and works when the AI is busy.
If a voice cannot be made the API answers 404 and the phone uses its own voice, with a warning tone first.

    python -m core.voice            make all 54 now (before the demo)
    python -m core.voice si         only one language
"""
from __future__ import annotations

import io
import os
import sys
import threading
import wave
from pathlib import Path

from core import drive

DIR = Path("data") / "voices"
MODELS = [m.strip() for m in os.getenv("GEMINI_TTS_MODELS", "gemini-3.8-flash-tts,gemini-3.8-flash-lite-tts").split(",") if m.strip()]
VOICE = os.getenv("GEMINI_TTS_VOICE", "Kore")
STYLE = "clear, calm and urgent, like a road safety announcement, at a steady pace"
_lock = threading.Lock()


def _as_wav(data: bytes) -> bytes:
    """Gemini 3.8 returns a complete WAV file; older models return raw 24 kHz sound, which gets a header here."""
    if data[:4] == b"RIFF":
        return data
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
        w.writeframes(data)
    return out.getvalue()


def _speak(text: str) -> bytes:
    from core import ai
    ai.spend("voice")
    last = None
    for model in MODELS:
        for part in ({"text": text, "speech_metadata": {"style": STYLE}}, {"text": text}):
            try:
                shared = ai.client               # held while it is used: see ai._photo_now
                r = shared.models.generate_content(
                    model=model, contents=[{"role": "user", "parts": [part]}],
                    config={"response_modalities": ["AUDIO"],
                            "speech_config": {"voice_config": {"prebuilt_voice_config": {"voice_name": VOICE}}}})
                return _as_wav(r.candidates[0].content.parts[0].inline_data.data)
            except Exception as e:                # an older SDK, or the API-key service, without speech_metadata:
                last = e                          # say it without the style note
                if "speechmetadata" not in str(e).lower().replace("_", "") and "extra" not in str(e).lower():
                    break
    raise last or RuntimeError("no voice model set")


def path_for(lang: str, kind: str, blockage: str) -> Path:
    k, b = drive.norm(kind, blockage)
    return DIR / f"{lang if lang in drive._LANG else 'en'}-{k}-{b}.wav"


def get(lang: str, kind: str, blockage: str, make: bool = True) -> Path | None:
    p = path_for(lang, kind, blockage)
    if p.exists():
        return p
    if not make:
        return None
    line = drive.warning_line(kind, blockage, lang)
    with _lock:                                  # two phones asking together make it once
        if p.exists():
            return p
        data = _speak(f"{line['what']} {line['do']}")
        DIR.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(p)
    return p


if __name__ == "__main__":
    langs = [a for a in sys.argv[1:] if a in drive._LANG] or ["si", "ta", "en"]
    made = failed = 0
    for lang in langs:
        for k in drive.WHAT:
            for b in drive.DO:
                try:
                    get(lang, k, b)
                    made += 1
                except Exception as e:
                    failed += 1
                    print(lang, k, b, "failed:", str(e)[:120])
    print(f"{made} voices ready, {failed} failed, in {DIR}")
