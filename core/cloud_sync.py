"""core/cloud_sync.py — keeps a copy of BimSanna's data in Cloud Firestore (owner: Haritha).

The app still reads and writes data/*.json on this machine (works offline, no setup).
When FIREBASE_CREDENTIALS points to a service-account key file, a background thread copies
reports, alerts, road hazards and residents to Firestore every minute, so:
    - the data survives if the laptop dies,
    - the Firebase console shows the live state for judges / NBRI / DS office.

Privacy: residents are copied WITHOUT the NIC hash or login token (masked NIC only).
Photos stay on this machine (Cloud Storage needs the paid Blaze plan).

Setup (free Spark plan):
    Firebase console -> Project settings -> Service accounts -> Generate new private key
    save it as  firebase-key.json  in the bimsanna folder (it is gitignored)
    .env:  FIREBASE_CREDENTIALS=firebase-key.json
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

DATA = Path("data")
COLLECTIONS = {
    "reports": (DATA / "reports.json", lambda r: {k: v for k, v in r.items() if k != "photo_path"}),
    "alerts": (DATA / "alerts.json", lambda a: a),
    "road_hazards": (DATA / "hazards.json", lambda h: {k: v for k, v in h.items() if k != "photo_path"}),
    "residents": (DATA / "users.json", lambda u: {k: u.get(k) for k in ("id", "name", "nic_masked", "home_gn",
                                                                        "home_ds", "home_district", "language", "created_at")}),
}
_state = {"enabled": False, "last_sync": None, "error": None, "counts": {}}
_last_hash: dict[str, int] = {}


def _client():
    key = os.getenv("FIREBASE_CREDENTIALS", "").strip()
    if not key or not Path(key).exists():
        return None
    import firebase_admin
    from firebase_admin import credentials, firestore
    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(key))
    return firestore.client()


def sync_once(db) -> dict:
    counts = {}
    for name, (path, clean) in COLLECTIONS.items():
        if not path.exists():
            continue
        items = json.loads(path.read_text(encoding="utf-8") or "[]")
        h = hash(json.dumps(items, sort_keys=True, ensure_ascii=False))
        if _last_hash.get(name) == h:
            counts[name] = len(items)
            continue
        batch = db.batch()
        for n, item in enumerate(items, 1):
            if item.get("id"):
                batch.set(db.collection(name).document(str(item["id"])), clean(item))
            if n % 400 == 0:
                batch.commit()
                batch = db.batch()
        batch.commit()
        _last_hash[name] = h
        counts[name] = len(items)
    return counts


def start(every_s: int = 60) -> bool:
    """Start the background copy if Firebase is set up. Returns True if it started."""
    try:
        db = _client()
    except Exception as e:                       # firebase-admin missing or a bad key file
        _state["error"] = f"{type(e).__name__}: {e}"
        return False
    if db is None:
        return False
    _state["enabled"] = True

    def loop():
        while True:
            try:
                _state["counts"] = sync_once(db)
                _state["last_sync"] = time.strftime("%Y-%m-%d %H:%M:%S")
                _state["error"] = None
            except Exception as e:
                _state["error"] = f"{type(e).__name__}: {e}"
            time.sleep(every_s)
    threading.Thread(target=loop, daemon=True).start()
    return True


def status() -> dict:
    return dict(_state)
