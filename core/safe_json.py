"""core/safe_json.py - safe reading and writing of GeoCrack's JSON files (owner: Haritha).

Several things write the same files at the same time (screens, background translations,
background searches). Plain write_text() can interleave two writes and leave a broken file
("Extra data"), which then breaks every screen that reads it. So:

    write_json(path, obj)   one writer at a time per file; writes a temp file, then swaps it in
                            (a reader never sees half a file)
    read_json(path, default) never raises: if a file is broken, the first good JSON value in it
                            is kept, the broken copy is saved as <name>.broken, and the file is repaired
    update_json(path, default, fn)  read-change-write under the same lock (no lost updates)
    one_at_a_time(path)     the same for a whole function that reads, changes and saves a file (no slow calls inside it)
"""

from __future__ import annotations

import functools
import json
import os
import sys
import threading
import time
from pathlib import Path

_locks: dict[str, threading.RLock] = {}
_guard = threading.Lock()


def _lock(path: Path) -> threading.RLock:
    key = str(Path(path).resolve())
    with _guard:
        return _locks.setdefault(key, threading.RLock())


def one_at_a_time(path):
    """Two people sending at the same moment must not overwrite each other: the second waits until the first is saved."""
    def wrap(fn):
        @functools.wraps(fn)
        def run(*a, **k):
            with _lock(path):
                return fn(*a, **k)
        return run
    return wrap


_TEXT: dict[str, tuple] = {}   # path -> ((mtime_ns, size), text): skip re-reading unchanged files


def _read_text(path: Path) -> str:
    """File text, re-read only when the file changed. On Cloud Run the data folder is a
    Cloud Storage bucket, where every read is a network call; this process is the only writer."""
    st = path.stat()
    key = (st.st_mtime_ns, st.st_size)
    hit = _TEXT.get(str(path))
    if hit and hit[0] == key:
        return hit[1]
    text = path.read_text(encoding="utf-8")
    _TEXT[str(path)] = (key, text)
    return text


def read_json(path, default=None):
    path = Path(path)
    with _lock(path):
        try:
            text = _read_text(path)
        except OSError:
            return default
        if not text.strip():
            return default
        try:
            return json.loads(text)
        except ValueError:
            # Keep the first complete JSON value, save the broken file for checking, repair it.
            try:
                value, _ = json.JSONDecoder().raw_decode(text.lstrip())
            except ValueError:
                value = default
            try:
                path.with_name(path.name + ".broken").write_text(text, encoding="utf-8")
                _write(path, value)
            except OSError:
                pass
            print(f"safe_json: repaired broken file {path}", file=sys.stderr)
            return value


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    text = json.dumps(obj, ensure_ascii=False, indent=1)
    tmp.write_text(text, encoding="utf-8")
    for wait in (.02, .05, .1, .2, .4, None):
        try:
            os.replace(tmp, path)
            break
        except PermissionError:      # Windows: a virus scanner or backup tool is reading the file for a moment
            if wait is None:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(wait)
    try:
        st = path.stat()
        _TEXT[str(path)] = ((st.st_mtime_ns, st.st_size), text)
    except OSError:
        _TEXT.pop(str(path), None)


def write_json(path, obj) -> None:
    path = Path(path)
    with _lock(path):
        _write(path, obj)


def update_json(path, default, fn):
    """fn(current) -> new value; done under the file's lock. Returns the new value."""
    path = Path(path)
    with _lock(path):
        cur = read_json(path, default)
        new = fn(cur)
        _write(path, new)
        return new
