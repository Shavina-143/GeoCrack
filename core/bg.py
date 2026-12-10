"""core/bg.py - keep screens fast: slow work (Gemini translations, Google searches) runs in the
background and the screen uses what is already saved (owner: Haritha).

    FAST           ContextVar, True while answering a GET request (set by api.py middleware).
    run_once(key, fn)  start fn in a background thread unless the same key is already running.
    class Later    raised by views._cached in FAST mode when a value is not saved yet; every caller
                   already falls back to the original text, so the screen shows that for now.

Actions (POST: confirm alert, send notice, allow return) are not FAST, so messages to residents
are always fully translated before they go out.
"""

from __future__ import annotations

import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar

FAST: ContextVar[bool] = ContextVar("geocrack_fast", default=False)
_pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="geocrack-bg")
_running: set[str] = set()
_lock = threading.Lock()


class Later(Exception):
    """Value not saved yet; it is being made in the background."""


def run_once(key: str, fn, *args) -> None:
    with _lock:
        if key in _running:
            return
        _running.add(key)

    def job():
        try:
            FAST.set(False)
            fn(*args)
        except Exception as e:
            print(f"bg {key}: {type(e).__name__}: {e}", file=sys.stderr)
        finally:
            with _lock:
                _running.discard(key)
    _pool.submit(job)


def busy(key: str) -> bool:
    with _lock:
        return key in _running
