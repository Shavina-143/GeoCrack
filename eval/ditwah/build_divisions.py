"""Step 1 of the Cyclone Ditwah test: which DS divisions NBRO warned, when, and where they are.

Reads NBRO's landslide early-warning messages from the public `ditwahLandslide` dataset
(CRAN package by Talagala et al., built from the DMC's published PDF reports) and writes
`eval/ditwah/divisions.csv`: one row per DS division with its centre point and the times of its
first Level 2+ and first Level 3 (red) warning.

Also adds every DS division in the six hill districts that NBRO never named, so the test can count
false alarms in places that did NOT go red.

Run once (needs `pip install pyreadr pandas`):
    git clone --depth 1 https://github.com/cran/ditwahLandslide.git /tmp/ditwahLandslide
    python -m eval.ditwah.build_divisions /tmp/ditwahLandslide/data/ditwah_landslides_warnings.rda
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HILL_DISTRICTS = ["Badulla", "Kandy", "Kegalle", "Matale", "Nuwara Eliya", "Ratnapura"]

# NBRO's spellings -> the Survey Department's DS names used by GeoCrack (checked by hand).
ALIASES = {
    ("Badulla", "Kandaketiya"): "Kandeketiya", ("Badulla", "Meegahakivula"): "Meegahakiula",
    ("Colombo", "Kebewa"): "Kesbewa", ("Kalutara", "Bulathsinghala"): "Bulathsinhala",
    ("Kandy", "Pasbage Korale"): "Pasbagekorale", ("Kegalle", "Aranayaka"): "Aranayake",
    ("Kegalle", "Bulathkohupitiya"): "Bulathkohipitiya", ("Matale", "Laggala Pallegama"): "Laggala",
    ("Matale", "Pallegama"): "Laggala", ("Matara", "Dickwella"): "Dikwella",
    ("Matara", "Kamburupitiya"): "Kaburupitiya", ("Matara", "Pitabeddara"): "Pitabaddara",
    ("Monaragala", "Bibila"): "Bibile", ("Monaragala", "Madagama"): "Medagama",
    ("Nuwara Eliya", "Ambangamuwa"): "Ambagamuwa Korale", ("Nuwara Eliya", "Ambangamuwa Korale"): "Ambagamuwa Korale",
    ("Nuwara Eliya", "Kotmale"): "Kothmale West", ("Ratnapura", "Openayake"): "Opanayake",
}


def issue_time(row) -> str:
    """When the message was issued (Sri Lanka time, ISO). One row in the dataset says 2012; its
    message ID (LEWM-07-12-2025-1600-28) shows it is 7 Dec 2025."""
    d = row["Report_Date"]
    d = d.replace(year=2025) if d.year == 2012 else d
    return f"{d:%Y-%m-%d}T{row['Report_Time']}"


def main(rda: str) -> None:
    import pyreadr
    sys.path.insert(0, str(HERE.parents[1]))
    from core.geo import ds_centres
    from core.met_feed import _key

    df = pyreadr.read_r(rda)["ditwah_landslides_warnings"]
    df["issued"] = df.apply(issue_time, axis=1)
    centres = {(c["district"].lower(), _key(c["ds"])): c for c in ds_centres()}

    out: dict = {}
    unmatched = []
    skipped = int(df["Level"].isna().sum())         # one row has no level (Balangoda, 25 Nov 14:30)
    for _, r in df[df["Level"].notna()].iterrows():
        name = ALIASES.get((r["District"], r["Location"]), r["Location"])
        c = centres.get((r["District"].lower(), _key(name)))
        if not c:
            unmatched.append((r["District"], r["Location"]))
            continue
        k = (c["district"], c["ds"])
        d = out.setdefault(k, {"district": c["district"], "ds": c["ds"], "lat": round(c["lat"], 4),
                               "lng": round(c["lng"], 4), "nbro_listed": 1, "max_level": 0,
                               "first_l2": "", "first_red": ""})
        lvl = int(r["Level"])
        d["max_level"] = max(d["max_level"], lvl)
        if lvl >= 2 and (not d["first_l2"] or r["issued"] < d["first_l2"]):
            d["first_l2"] = r["issued"]
        if lvl == 3 and (not d["first_red"] or r["issued"] < d["first_red"]):
            d["first_red"] = r["issued"]
    for c in ds_centres():                     # hill divisions NBRO never named: the false-alarm check
        if c["district"] in HILL_DISTRICTS and (c["district"], c["ds"]) not in out:
            out[(c["district"], c["ds"])] = {"district": c["district"], "ds": c["ds"], "lat": round(c["lat"], 4),
                                             "lng": round(c["lng"], 4), "nbro_listed": 0, "max_level": 0,
                                             "first_l2": "", "first_red": ""}
    issued = sorted(set(df["issued"]))
    rows = sorted(out.values(), key=lambda d: (d["district"], d["ds"]))
    with open(HERE / "divisions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(HERE / "message_times.csv", "w", newline="", encoding="utf-8") as f:
        f.write("issued\n" + "\n".join(issued) + "\n")
    print(f"{len(rows)} divisions ({sum(d['nbro_listed'] for d in rows)} named by NBRO, "
          f"{sum(1 for d in rows if d['max_level'] == 3)} reached red); rows with no level skipped: {skipped}; "
          f"unmatched names: {sorted(set(unmatched)) or 'none'}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ditwahLandslide/data/ditwah_landslides_warnings.rda")
