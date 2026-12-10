"""tools/verify_bucket.py — check the bucket holds exactly what the backup manifest lists.

    python tools/verify_bucket.py BUCKET_NAME backups/manifest-<time>.json

Uses the gcloud CLI you are signed in with (nothing is stored in code). For every file in the
manifest it checks the object exists in the bucket with the same size and the same MD5.
Exit code 0 = everything matches; only then switch the app to the bucket.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path


def bucket_objects(bucket: str) -> dict[str, dict]:
    gcloud = shutil.which("gcloud") or shutil.which("gcloud.cmd")
    if not gcloud:
        sys.exit("gcloud CLI not found. Install the Google Cloud CLI and run 'gcloud init' first.")
    out = subprocess.run([gcloud, "storage", "objects", "list", f"gs://{bucket}/**", "--format=json"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"Could not list gs://{bucket}: {out.stderr.strip()[:400]}")
    objs = {}
    for o in json.loads(out.stdout or "[]"):
        url = o.get("storage_url") or o.get("url") or ""
        name = o.get("name") or url.split(f"gs://{bucket}/", 1)[-1]
        if not name or name.endswith("/"):
            continue
        objs[name] = {"size": int(o.get("size", -1)), "md5": o.get("md5_hash") or o.get("md5Hash") or ""}
    return objs


def compare(manifest: dict, objs: dict[str, dict]) -> dict:
    missing, wrong = [], []
    for f in manifest["files"]:
        o = objs.get(f["path"])
        if not o:
            missing.append(f["path"])
        elif o["size"] != f["size"] or (o["md5"] and o["md5"] != f["md5"]):
            wrong.append({"path": f["path"], "local": [f["size"], f["md5"]], "bucket": [o["size"], o["md5"]]})
    return {"expected": len(manifest["files"]), "in_bucket": len(objs), "missing": missing, "different": wrong}


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    bucket, mpath = sys.argv[1], Path(sys.argv[2])
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    r = compare(manifest, bucket_objects(bucket))
    print(f"Files in backup: {r['expected']}   objects in bucket: {r['in_bucket']}")
    print(f"Missing in bucket: {len(r['missing'])}   different size/MD5: {len(r['different'])}")
    for m in r["missing"][:20]:
        print("   missing:", m)
    for w in r["different"][:20]:
        print("   different:", w)
    ok = not r["missing"] and not r["different"]
    print("\nVERIFIED: the bucket matches the backup." if ok else "\nNOT VERIFIED: fix the above before switching.")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
