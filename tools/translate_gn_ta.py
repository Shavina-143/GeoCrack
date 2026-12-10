"""tools/translate_gn_ta.py — make proper Tamil names for every GN division, once.

The GN boundary data has Sinhala names but no Tamil ones. This asks Gemini for the Tamil
names, one DS division at a time (so each answer is short and checked), and saves them to
data_static/gn_ta.json. The app then shows these names everywhere without any waiting.

Run from the project folder (needs GEMINI_API_KEY in .env):
    python tools/translate_gn_ta.py

It can be stopped and started again: names already saved are skipped. Takes about
10-20 minutes for the whole island (about 330 DS divisions).
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from core import ai  # noqa: E402
from core.geo import _load_gn  # noqa: E402
from core.localize import NAMES_PROMPT, tamil_name_ok  # noqa: E402

OUT = Path("data_static") / "gn_ta.json"



def main() -> None:
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    by_ds: dict[tuple, list[str]] = {}
    for *_, p in _load_gn():
        if p.get("gn"):
            by_ds.setdefault((p.get("district"), p.get("ds")), [])
            if p["gn"] not in by_ds[(p.get("district"), p.get("ds"))]:
                by_ds[(p.get("district"), p.get("ds"))].append(p["gn"])
    todo = [(k, [n for n in names if n not in done]) for k, names in sorted(by_ds.items(), key=lambda x: str(x[0]))]
    todo = [(k, names) for k, names in todo if names]
    total = sum(len(n) for _, n in todo)
    print(f"{len(done)} names already saved; {total} to do in {len(todo)} DS divisions.")
    for i, ((district, ds), names) in enumerate(todo, 1):
        context = f"(These are in {ds} DS division, {district} district.)\n"
        for attempt in range(3):
            try:
                text = ai._call_gemini(context + NAMES_PROMPT.format(lang="Tamil") + json.dumps(names, ensure_ascii=False)).text
                m = re.search(r"\{.*\}", text, re.S)
                got = json.loads(m.group(0)) if m else {}
                break
            except Exception as e:  # quota / network: wait and try again
                if "PerDay" in str(e) or "per day" in str(e).lower():
                    print(f"\nGemini's daily free limit is used up. {len(done)} names are saved.")
                    print("Stopped so the app keeps its quota. Run this again after the limit resets.")
                    return
                print(f"  {ds}: {type(e).__name__}: {str(e)[:120]} - retrying in {10 * (attempt + 1)} s")
                time.sleep(10 * (attempt + 1))
        else:
            print(f"  skipped {ds} for now (run the script again later)")
            continue
        added = 0
        for n in names:
            v = str(got.get(n) or "").strip()
            if v and tamil_name_ok(v):
                done[n] = v
                added += 1
        OUT.write_text(json.dumps(done, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
        print(f"[{i}/{len(todo)}] {district} / {ds}: {added}/{len(names)} names  e.g. {names[0]} -> {done.get(names[0], '?')}")
    print(f"Done. {len(done)} Tamil GN names in {OUT}. Restart the app to use them.")


if __name__ == "__main__":
    main()
