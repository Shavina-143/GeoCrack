"""GeoCrack - how good is Gemini at this job? (owner: Haritha)

Reads eval/labels.csv (what a person says is in each photo), asks Gemini the same
questions the app asks, and compares. Writes:
    eval/results/results.csv   one row per photo: expected vs Gemini
    eval/results/summary.md    the numbers for the submission and the demo

labels.csv columns:
    id             short name, e.g. sign_01
    task           signs   -> one photo: does Gemini see warning signs?
                   compare -> two photos of the same crack: has it changed?
    photo          file name in eval/photos/ (for compare: the LATER photo)
    before_photo   compare only: the EARLIER photo
    expect_usable  yes / no   (signs only: is the photo good enough to judge?)
    expect_signs   signs only: none | minor | any | sign types joined with ;
                   minor = only a small/old crack: right answer is "low" or nothing,
                           a medium/high sign counts as over-reacting
                   types: ground_crack wall_or_floor_crack leaning_tree_post_or_fence
                          new_spring_or_seepage muddy_water spring_blocked_or_gone
                          slope_bulge_or_slump fallen_rocks_or_soil
    expect_change  compare only: wider | longer | new_cracks | no_visible_change
    source         real (our own photo) | web (found online) | synthetic (AI-generated)
                   results are reported per source; only "real" + "web" go in the submission
    notes          anything (where/when it was taken)

Gemini's answers are saved in eval/results/raw/, so running again is free. A saved answer from a
different model is asked again automatically. Use --fresh to ask again anyway (e.g. after changing a prompt).
Photos are shrunk to 1600 px on the long side first, exactly as the app does before upload.

Run:
    python -m eval.run_eval
    python -m eval.run_eval --fresh --pause 6
"""

import argparse
import csv
import io
import json
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
PHOTOS = HERE / "photos"
LABELS = HERE / "labels.csv"
OUT = HERE / "results"
RAW = OUT / "raw"

MAX_SIDE = 1600          # same as shrinkPhoto() in web/src/common.jsx
GROWTH = {"wider", "longer", "new_cracks"}


def _model() -> str:
    from core import ai
    return ai.MODEL


def _as_sent_by_app(path: Path) -> tuple[bytes, str]:
    """The photo as the app would upload it: at most 1600 px on the long side, JPEG."""
    from core import ai
    data = path.read_bytes()
    try:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        if max(im.size) <= MAX_SIDE and len(data) < 700 * 1024:
            return data, ai._mime(str(path))
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=85)
        return out.getvalue(), "image/jpeg"
    except Exception:
        return data, ai._mime(str(path))
STRONG = {"medium", "high"}


def _ask_gemini(row: dict, fresh: bool, pause: float) -> dict:
    """Gemini's answer for one row, from the cache if we already have it."""
    RAW.mkdir(parents=True, exist_ok=True)
    cache = RAW / f"{row['id']}.json"
    if cache.exists() and not fresh:
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if saved.get("_model") == _model():
            return saved

    from core import ai  # only needed when we really call Gemini
    photo, mime = _as_sent_by_app(PHOTOS / row["photo"])
    t0 = time.time()
    if row["task"] == "signs":
        answer = ai.check_signs(photo, mime)
    else:
        before, _ = _as_sent_by_app(PHOTOS / row["before_photo"])
        answer = ai.compare_crack(before, photo, "earlier", "later", mime)
    answer["_seconds"] = round(time.time() - t0, 1)
    answer["_model"] = ai._active_model           # the model that really answered (backup models included)
    cache.write_text(json.dumps(answer, ensure_ascii=False, indent=2), encoding="utf-8")
    time.sleep(pause)  # be kind to the free quota
    return answer


def _check_row(row: dict, ans: dict) -> dict:
    """Compare one label with Gemini's answer."""
    out = {"id": row["id"], "task": row["task"], "seconds": ans.get("_seconds", ""),
           "source": (row.get("source") or "real").strip().lower() or "real"}
    if row["task"] == "signs":
        found = ans.get("signs", [])
        types_found = sorted({s["type"] for s in found})
        strong_found = any(s.get("severity") in STRONG for s in found)
        expect = (row.get("expect_signs") or "").strip().lower()
        expect_any = expect not in ("", "none", "minor")
        expect_types = set() if expect in ("", "none", "any", "minor") else {
            t.strip() for t in expect.split(";") if t.strip()}
        out.update({
            "expected": expect or "none",
            "gemini": ";".join(types_found) or "none",
            "gemini_strong": "yes" if strong_found else "no",
            "usable_expected": row.get("expect_usable", "yes"),
            "usable_gemini": "yes" if ans.get("image_usable") else "no",
            "sign_expected": expect_any,
            "sign_found": bool(found),
            "types_missed": ";".join(sorted(expect_types - set(types_found))),
        })
    else:
        exp = (row.get("expect_change") or "").strip().lower()
        got = ans.get("change", "")
        out.update({
            "expected": exp,
            "gemini": got,
            "same_spot": ans.get("same_spot", ""),
            "confidence": ans.get("confidence", ""),
            "correct": got == exp,
            # the dangerous mistake: the crack grew but Gemini says nothing changed
            "missed_growth": exp in GROWTH and got == "no_visible_change",
            # the annoying mistake: nothing changed but Gemini says it grew
            "false_growth": exp == "no_visible_change" and got in GROWTH,
        })
    return out


def _pct(a: int, b: int) -> str:
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "-"


def summarise(rows: list[dict], models: set[str] | None = None) -> str:
    n_signs = sum(r["task"] == "signs" for r in rows)
    n_pairs = sum(r["task"] == "compare" for r in rows)
    by_src = {s: sum(r.get("source") == s for r in rows) for s in ("real", "web", "synthetic")}
    lines = ["# GeoCrack - Gemini evaluation", "",
             f"- Run on: {date.today().isoformat()}",
             f"- Model: {', '.join(sorted(models or {_model()}))}",
             f"- Items: {n_signs} single photos, {n_pairs} crack photo pairs "
             f"({by_src['real']} our own, {by_src['web']} from the web, {by_src['synthetic']} AI-generated test images)",
             f"- Photos sent at most {MAX_SIDE} px on the long side, as the app does", ""]
    groups = [("All photos", rows)]
    for src in ("real", "web", "synthetic"):
        part = [r for r in rows if r.get("source") == src]
        if part and len(part) != len(rows):
            groups.append((f"Only {src} photos", part))
    for title, part in groups:
        lines += [f"# {title}", ""] + _summary_block(part)
    secs = [float(r["seconds"]) for r in rows if r.get("seconds") not in ("", None)]
    if secs:
        lines.append(f"Average time per Gemini call: {sum(secs) / len(secs):.1f} s")
    lines += ["", "Gemini only describes what it sees. The level is set by fixed rules "
              "(tests/test_rules.py), so these numbers measure the AI part only."]
    return "\n".join(lines) + "\n"


def _summary_block(rows: list[dict]) -> list[str]:
    signs = [r for r in rows if r["task"] == "signs"]
    comp = [r for r in rows if r["task"] == "compare"]
    lines = []

    if signs:
        pos = [r for r in signs if r["sign_expected"]]
        neg = [r for r in signs if r["expected"] == "none"]
        minor = [r for r in signs if r["expected"] == "minor"]
        tp = sum(r["sign_found"] for r in pos)
        false_alarm = sum(r["gemini_strong"] == "yes" for r in neg)
        any_flag = sum(r["sign_found"] for r in neg)
        usable_ok = sum(r["usable_expected"] == r["usable_gemini"] for r in signs)
        typed = [r for r in pos if r["expected"] not in ("any",)]
        type_hit = sum(not r["types_missed"] for r in typed)
        lines += [
            f"## Warning signs in one photo ({len(signs)} photos)", "",
            "| Measure | Result |", "|---|---|",
            f"| Photos WITH a sign where Gemini found one (sensitivity) | {_pct(tp, len(pos))} |",
            f"| Photos with NO sign where Gemini raised a medium/high sign (false alarm) | {_pct(false_alarm, len(neg))} |",
            f"| Photos with NO sign where Gemini mentioned any sign, even low | {_pct(any_flag, len(neg))} |",
            f"| Small/old cracks that Gemini rated medium/high (over-reaction) | {_pct(sum(r['gemini_strong'] == 'yes' for r in minor), len(minor))} |",
            f"| Right sign type named (photos labelled with a type) | {_pct(type_hit, len(typed))} |",
            f"| 'Photo usable?' agreed with the person | {_pct(usable_ok, len(signs))} |",
            "",
        ]
    if comp:
        correct = sum(r["correct"] for r in comp)
        grew = [r for r in comp if r["expected"] in GROWTH]
        missed = sum(r["missed_growth"] for r in comp)
        unsure = sum(r["gemini"] == "cannot_tell" for r in comp)
        false_g = sum(r["false_growth"] for r in comp)
        lines += [
            f"## Has the crack changed? ({len(comp)} photo pairs)", "",
            "| Measure | Result |", "|---|---|",
            f"| Exactly right | {_pct(correct, len(comp))} |",
            f"| Crack grew and Gemini said 'no change' (dangerous miss) | {_pct(missed, len(grew))} |",
            f"| Nothing changed and Gemini said it grew (false alarm) | {_pct(false_g, len(comp) - len(grew))} |",
            f"| Gemini said 'cannot tell' (app asks for a better photo) | {_pct(unsure, len(comp))} |",
            "",
        ]
    return lines


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--fresh", action="store_true", help="ask Gemini again, ignore saved answers")
    p.add_argument("--pause", type=float, default=4.0, help="seconds between Gemini calls")
    p.add_argument("--only", help="run just one id")
    a = p.parse_args()

    with open(LABELS, encoding="utf-8-sig", newline="") as f:
        labels = [r for r in csv.DictReader(f) if (r.get("id") or "").strip()]
    if a.only:
        labels = [r for r in labels if r["id"] == a.only]

    rows, problems = [], []
    for i, row in enumerate(labels, 1):
        row = {k: (v or "").strip() for k, v in row.items()}
        need = [row["photo"]] + ([row["before_photo"]] if row["task"] == "compare" else [])
        missing = [n for n in need if not (PHOTOS / n).exists()]
        if row["task"] not in ("signs", "compare") or missing:
            problems.append(f"{row['id']}: bad task or missing photo {missing}")
            continue
        print(f"[{i}/{len(labels)}] {row['id']} ...", flush=True)
        try:
            rows.append(_check_row(row, _ask_gemini(row, a.fresh, a.pause)))
        except Exception as e:
            problems.append(f"{row['id']}: {type(e).__name__}: {e}")

    OUT.mkdir(parents=True, exist_ok=True)
    if rows:
        keys = sorted({k for r in rows for k in r}, key=lambda k: (k != "id", k != "task", k))
        with open(OUT / "results.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
    models = set()
    for r in rows:
        f = RAW / f"{r['id']}.json"
        if f.exists():
            models.add(json.loads(f.read_text(encoding="utf-8")).get("_model") or "unknown")
    summary = summarise(rows, models)
    if problems:
        summary += "\n## Skipped\n" + "\n".join(f"- {p}" for p in problems) + "\n"
    (OUT / "summary.md").write_text(summary, encoding="utf-8")
    print("\n" + summary)


if __name__ == "__main__":
    sys.exit(main())
