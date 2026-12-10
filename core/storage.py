"""core/storage.py — save and load reports and photos (owner: Imara).

Photos:  data/photos/<spot_id>/<YYYY-MM-DD_HH-MM-SS>.jpg
Reports: data/reports.json  (a list of report dicts, UTF-8 so Sinhala/Tamil stay readable)
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(os.environ.get("BIMSANNA_DATA_DIR", "data"))
PHOTO_DIR = DATA_DIR / "photos"
REPORTS_FILE = DATA_DIR / "reports.json"

_lock = threading.Lock()  # Streamlit runs each browser tab in its own thread


# ---------- internal helpers ----------

def _read_all() -> list[dict]:
    # read_json repairs a broken file instead of returning [] (which the next save would
    # write back, losing every report).
    from core.safe_json import read_json
    data = read_json(REPORTS_FILE, [])
    return data if isinstance(data, list) else []


def _write_all(reports: list[dict]) -> None:
    # atomic (temp file + rename) and keeps safe_json's read cache in step
    from core.safe_json import write_json
    write_json(REPORTS_FILE, reports)


def _next_id(reports: list[dict]) -> str:
    nums = []
    for r in reports:
        rid = str(r.get("id", ""))
        if rid.startswith("r-") and rid[2:].isdigit():
            nums.append(int(rid[2:]))
    return f"r-{(max(nums) + 1) if nums else 1:04d}"


# ---------- the four agreed functions ----------

def save_photo(image_bytes: bytes, spot_id: str) -> str:
    """Save a photo and return its path (as a string with forward slashes)."""
    folder = PHOTO_DIR / spot_id
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")  # no ':' so it works on Windows
    path = folder / f"{stamp}.jpg"
    n = 1
    while path.exists():  # two photos in the same second
        path = folder / f"{stamp}_{n}.jpg"
        n += 1
    path.write_bytes(image_bytes)
    return path.as_posix()


def save_report(report: dict) -> None:
    """Append a report to data/reports.json. Gives it an id if it has none.
    If a report with the same id is already saved, it is replaced, not duplicated."""
    with _lock:
        reports = _read_all()
        if not report.get("id"):
            report["id"] = _next_id(reports)
        report.setdefault("status", "new")
        reports = [r for r in reports if r.get("id") != report["id"]]
        reports.append(report)
        _write_all(reports)


def load_reports() -> list[dict]:
    with _lock:
        return _read_all()


def last_photo_for_spot(spot_id: str, exclude_id: str | None = None) -> tuple[bytes, str] | None:
    """(photo bytes, taken_at) of the newest saved photo for this spot, or None.
    exclude_id: the report being checked right now (its photo is saved before the check)."""
    reports = [r for r in load_reports()
               if r.get("spot_id") == spot_id and r.get("photo_path") and r.get("id") != exclude_id]
    reports.sort(key=lambda r: r.get("taken_at", ""), reverse=True)
    for r in reports:
        p = Path(r["photo_path"])
        if p.exists():
            return p.read_bytes(), r.get("taken_at", "")
    return None


# ---------- extras used by the Officer page ----------

def update_report(report_id: str, **fields) -> dict | None:
    """Change fields of one saved report (e.g. status="visited"). Returns the updated report."""
    with _lock:
        reports = _read_all()
        for r in reports:
            if r.get("id") == report_id:
                r.update(fields)
                _write_all(reports)
                return r
    return None


def read_photo(path: str | None) -> bytes | None:
    if path and Path(path).exists():
        return Path(path).read_bytes()
    return None


if __name__ == "__main__":
    print(f"{len(load_reports())} reports in {REPORTS_FILE}")
