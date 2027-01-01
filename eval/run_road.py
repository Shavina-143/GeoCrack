"""GeoCrack Drive Mode - does the AI see road hazards, and does it stay quiet when there are none?

Reads eval/road_labels.csv (what a person says is in each photo) and asks three checks about every photo, as the app does:
    Gemini quick look, Gemini stronger check, Roar AI (only when its key is set)
Writes eval/results/road.md with the score AND every mistake, so the numbers can be checked by anyone.

road_labels.csv:  photo (file in eval/photos/), expect (none, or a hazard type), source (real | web | synthetic), notes
    hazard types: rocks_or_rockfall mud_or_landslide_debris fallen_tree road_collapse_or_crack flood_water other
    About half the photos should be ordinary roads (expect = none), or false alarms are never measured.
    Synthetic photos are counted apart: only real and web photos belong in the presentation.

Answers are saved in eval/results/road_raw/, so stopping and running again costs nothing.

    python -m eval.run_road --check          look at the labels and photos only, no AI
    python -m eval.run_road --limit 15       ask about at most 15 new photos today (the free key allows about 20 a day)
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
PHOTOS, LABELS, OUT = HERE / "photos", HERE / "road_labels.csv", HERE / "results"
RAW = OUT / "road_raw"
TYPES = {"none", "rocks_or_rockfall", "mud_or_landslide_debris", "fallen_tree", "road_collapse_or_crack", "flood_water", "other"}
SLIP = {"rocks_or_rockfall", "mud_or_landslide_debris", "road_collapse_or_crack"}      # one event often shows all three


def judge(row: dict, ans: dict) -> dict:
    """One photo, one answer. Missing a real hazard is the dangerous mistake; a false alarm costs the officer time."""
    want, got = row["expect"], ans.get("hazard_type") or "none"
    sure = float(ans.get("confidence") or 0) >= 0.6 and ans.get("image_usable", True)
    saw = got != "none" and sure
    result = ("caught" if saw else "missed") if want != "none" else ("false alarm" if saw else "correct, no hazard")
    kind = result == "caught" and (want in (got, "other") or {want, got} <= SLIP)
    return {"photo": row["photo"], "source": row.get("source") or "real", "expect": want, "got": got, "result": result,
            "right_type": kind, "confidence": ans.get("confidence"), "evidence": ans.get("evidence") or "", "seconds": ans.get("seconds")}


def report(by_check: dict[str, list[dict]]) -> str:
    lines = ["# Drive Mode photo test", "", f"Run on {date.today().isoformat()}. Small set: read it as an example, not as a proven accuracy.", ""]
    for name, rows in by_check.items():
        lines += [f"## {name}", ""]
        for label, group in (("Real and web photos", [r for r in rows if r["source"] != "synthetic"]),
                             ("AI-made photos (not for the presentation)", [r for r in rows if r["source"] == "synthetic"])):
            if not group:
                continue
            haz, ok = [r for r in group if r["expect"] != "none"], [r for r in group if r["expect"] == "none"]
            caught = [r for r in haz if r["result"] == "caught"]
            secs = sorted(r["seconds"] for r in group if r.get("seconds") is not None)
            lines += [f"**{label}**", "",
                      f"- Hazards caught: {len(caught)} of {len(haz)}",
                      f"- Right kind of hazard: {sum(r['right_type'] for r in caught)} of {len(caught)}",
                      f"- False alarms on ordinary roads: {sum(r['result'] == 'false alarm' for r in ok)} of {len(ok)}"]
            lines += [f"- Middle answer time: {secs[len(secs) // 2]} seconds"] if secs else []
            lines.append("")
        wrong = [r for r in rows if r["result"] in ("missed", "false alarm") or (r["result"] == "caught" and not r["right_type"])]
        lines += ["Mistakes:", ""] + ([f"- `{r['photo']}` ({r['source']}): {r['result']}. A person says {r['expect']}, the AI says {r['got']}. {r['evidence']}"
                                       for r in wrong] or ["- none in this set"]) + [""]
    return "\n".join(lines)


def _rows() -> list[dict]:
    with LABELS.open(encoding="utf-8-sig") as f:
        rows = [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]
    for r in rows:
        if r["expect"] not in TYPES:
            raise SystemExit(f"{r['photo']}: '{r['expect']}' is not a known type. Use one of: {', '.join(sorted(TYPES))}")
        if not (PHOTOS / r["photo"]).exists():
            raise SystemExit(f"{r['photo']} is not in {PHOTOS}")
    return rows


def _ask(name: str, fn, row: dict, image: bytes, mime: str) -> dict | None:
    f = RAW / f"{name}__{row['photo']}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    t0 = time.time()
    try:
        ans = fn(image, mime)
    except Exception as e:
        print(f"  {name}: no answer ({type(e).__name__})")
        return None
    ans.setdefault("seconds", round(time.time() - t0, 1))
    RAW.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(ans, ensure_ascii=False, indent=1), encoding="utf-8")
    return ans


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--limit", type=int, default=15)
    a = p.parse_args()
    rows = _rows()
    haz = sum(r["expect"] != "none" for r in rows)
    print(f"{len(rows)} photos: {haz} with a hazard, {len(rows) - haz} ordinary; "
          f"{sum(r['source'] != 'synthetic' for r in rows)} real or web")
    if len(rows) < 30:
        print("Fewer than 30 photos: add more before showing the result to anyone.")
    if a.check:
        return
    from core import ai, drive, roar
    from eval.run_eval import _as_sent_by_app
    checks = {"Gemini quick look": drive.quick_look, "Gemini stronger check": ai.check_road_hazard}
    if roar.is_on():
        checks["Roar AI"] = roar.second_opinion
    done: dict[str, list[dict]] = {k: [] for k in checks}
    new = 0
    for row in rows:
        fresh = not all((RAW / f"{k}__{row['photo']}.json").exists() for k in checks)
        if fresh and new >= a.limit:
            continue
        new += fresh
        image, mime = _as_sent_by_app(PHOTOS / row["photo"])
        print(row["photo"])
        for k, fn in checks.items():
            ans = _ask(k, fn, row, image, mime)
            if ans:
                done[k].append(judge(row, ans))
    OUT.mkdir(exist_ok=True)
    (OUT / "road.md").write_text(report({k: v for k, v in done.items() if v}), encoding="utf-8")
    print("Saved", OUT / "road.md")


if __name__ == "__main__":
    main()
