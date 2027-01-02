"""tools/backup_data.py — inventory + backup of the data/ folder, BEFORE moving it to Cloud Storage.

    python tools/backup_data.py            # from the project folder

1. Lists every record file (reports, road reports, users, alerts, ...) with its record count.
2. Lists every photo / voice file with size + MD5.
3. Checks the links: each report's photo_path / audio_path must point to a file that exists;
   files nobody points to are listed too (kept, never deleted).
4. Writes backups/data-backup-<time>.zip  +  backups/manifest-<time>.json.

Nothing in data/ is changed or deleted. The manifest is what tools/verify_bucket.py compares
the bucket against after the upload.
"""
from __future__ import annotations

import base64
import hashlib
import json
import sys
import zipfile
from datetime import datetime
from pathlib import Path

DATA = Path("data")
OUT = Path("backups")
RECORD_FILES = {"reports.json": "reports", "hazards.json": "road reports", "users.json": "residents",
                "alerts.json": "GN alerts", "assist.json": "help requests", "gn_inbox.json": "GN notifications",
                "notify_queue.json": "queued notifications", "notices.json": "GN notices", "shelters.json": "safety centres"}


def md5_b64(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return base64.b64encode(h.digest()).decode()     # same form as Cloud Storage's md5Hash


def records(name: str):
    p = DATA / name
    if not p.exists():
        return None
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return "BROKEN"
    return v


def main() -> int:
    if not DATA.exists():
        print("No data/ folder here. Run this from the project folder.")
        return 1
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    files = sorted(p for p in DATA.rglob("*") if p.is_file() and not p.name.endswith(".tmp") and p != DATA / "nic_key")
    if (DATA / "nic_key").exists():
        print("Not in this backup: data/nic_key (the secret key of the NIC fingerprints). Keep a copy of it somewhere else, never beside the data.")
    man = {"made_at": stamp, "files": [], "records": {}, "links": {"missing": [], "ok": 0}, "unlinked_media": []}
    for p in files:
        man["files"].append({"path": p.relative_to(DATA).as_posix(), "size": p.stat().st_size, "md5": md5_b64(p)})

    print("Records:")
    for name, label in RECORD_FILES.items():
        v = records(name)
        if v is None:
            continue
        n = len(v) if isinstance(v, (list, dict)) else v
        man["records"][name] = n
        print(f"  {label:22s} {name:22s} {n}")

    linked = set()
    for name in ("reports.json", "hazards.json"):
        v = records(name)
        if not isinstance(v, list):
            continue
        for it in v:
            for key in ("photo_path", "audio_path"):
                ref = it.get(key)
                if not ref:
                    continue
                p = Path(ref)
                linked.add(p.as_posix())
                if p.exists():
                    man["links"]["ok"] += 1
                else:
                    man["links"]["missing"].append({"record": it.get("id"), "field": key, "path": ref})
            for h in it.get("history") or []:
                if h.get("photo_path"):
                    linked.add(Path(h["photo_path"]).as_posix())
    media = [p for p in files if p.parts[1:2] and p.parts[1] in ("photos", "audio")]
    man["unlinked_media"] = [p.as_posix() for p in media if p.as_posix() not in linked]
    photos = sum(1 for p in media if p.parts[1] == "photos")
    audio = sum(1 for p in media if p.parts[1] == "audio")
    size = sum(f["size"] for f in man["files"])
    man["totals"] = {"files": len(files), "bytes": size, "photos": photos, "audio": audio}
    print(f"Files: {len(files)} ({size / 1e6:.1f} MB) - photos {photos}, voice notes {audio}")
    print(f"Links: {man['links']['ok']} photo/voice links OK, {len(man['links']['missing'])} point to a missing file")
    for m in man["links"]["missing"][:10]:
        print(f"   missing: {m['record']} {m['field']} -> {m['path']}")
    print(f"Media files no record points to (kept anyway): {len(man['unlinked_media'])}")

    OUT.mkdir(exist_ok=True)
    zpath = OUT / f"data-backup-{stamp}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.as_posix())
    with zipfile.ZipFile(zpath) as z:
        bad = z.testzip()
        n_zip = len(z.namelist())
    if bad or n_zip != len(files):
        print(f"BACKUP CHECK FAILED ({bad or n_zip}). Do not continue.")
        return 2
    mpath = OUT / f"manifest-{stamp}.json"
    mpath.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nBackup: {zpath} ({n_zip} files, checked)\nManifest: {mpath}")
    print("Next: upload with  gcloud storage rsync --recursive --exclude=^nic_key$ data gs://YOUR_BUCKET")
    print(f"then: python tools/verify_bucket.py YOUR_BUCKET {mpath}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
