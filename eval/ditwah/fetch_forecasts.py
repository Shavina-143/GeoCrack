"""Step 2 of the Cyclone Ditwah test: download the rain forecasts as they were made at the time.

For every division in `divisions.csv`, asks Open-Meteo's Previous Runs API for hourly rain that was
FORECAST one day ahead (`precipitation_previous_day1`) and two days ahead (`..._day2`) - not the rain
that later fell. Writes `eval/ditwah/forecasts.csv` (division, hour in UTC, mm).

Standard library only. Run it on a computer with normal internet access:
    python -m eval.ditwah.fetch_forecasts                 # 1 Nov - 19 Dec 2025 (the storm and around it)
    python -m eval.ditwah.fetch_forecasts --year          # all of 2025, for the false-alarm check (slower)
"""
from __future__ import annotations

import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = "https://previous-runs-api.open-meteo.com/v1/forecast"
BATCH = 20          # places per request


def fetch(points, start, end):
    q = urllib.parse.urlencode({
        "latitude": ",".join(f"{p['lat']:.4f}" for p in points),
        "longitude": ",".join(f"{p['lng']:.4f}" for p in points),
        "hourly": "precipitation_previous_day1,precipitation_previous_day2",
        "start_date": start, "end_date": end, "timezone": "GMT"})
    req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": "GeoCrack eval (DevFest 2026)"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8"))
            return data if isinstance(data, list) else [data]
        except Exception as e:                       # rate limit or network: wait and retry
            print(f"  retry {attempt + 1}: {type(e).__name__}: {e}", flush=True)
            time.sleep(15 * (attempt + 1))
    raise SystemExit("Open-Meteo could not be reached. Check the internet connection and try again.")


def main() -> None:
    year = "--year" in sys.argv
    start, end = ("2025-01-01", "2025-12-31") if year else ("2025-11-01", "2025-12-19")
    divisions = list(csv.DictReader(open(HERE / "divisions.csv", encoding="utf-8")))
    for d in divisions:
        d["lat"], d["lng"] = float(d["lat"]), float(d["lng"])
    out = HERE / ("forecasts_2025.csv" if year else "forecasts.csv")
    n = 0
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["district", "ds", "hour_utc", "day1_mm", "day2_mm"])
        for i in range(0, len(divisions), BATCH):
            part = divisions[i:i + BATCH]
            print(f"divisions {i + 1}-{i + len(part)} of {len(divisions)} ...", flush=True)
            for d, res in zip(part, fetch(part, start, end)):
                h = res["hourly"]
                for t, a, b in zip(h["time"], h["precipitation_previous_day1"], h["precipitation_previous_day2"]):
                    w.writerow([d["district"], d["ds"], t, "" if a is None else a, "" if b is None else b])
                    n += 1
            time.sleep(2)
    print(f"Saved {n} hourly values to {out}")


if __name__ == "__main__":
    main()
