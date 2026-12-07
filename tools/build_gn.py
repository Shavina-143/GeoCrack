"""Cut the 127 MB national GN boundary file down to the hill-country districts.

1. Download lka_admin_boundaries.geojson.zip from
   https://data.humdata.org/dataset/cod-ab-lka  (Survey Department of Sri Lanka, COD-AB)
2. Put the zip next to the bimsanna folder (NOT inside it - it is too big for GitHub)
3. From the bimsanna folder run:
       python tools/build_gn.py ..\\lka_admin_boundaries.geojson.zip
   -> writes data_static/gn_hill.geojson (small enough to commit)

Districts kept: the landslide-prone ones in NBRI bulletins (edit DISTRICTS if needed).
"""

import json
import sys
import zipfile
from pathlib import Path

DISTRICTS = {"Badulla", "Nuwara Eliya", "Kandy", "Kegalle", "Ratnapura", "Matale",
             "Kalutara", "Galle", "Matara", "Hambantota", "Monaragala", "Kurunegala", "Colombo"}
ROUND = 5          # decimal places kept (~1 m)
SIMPLIFY_EVERY = 1  # keep every Nth point (1 = keep all)


def pick(props: dict, *starts) -> str:
    """Find a property by name prefix, e.g. ADM4_EN / adm4_name - files differ between versions."""
    for k, v in props.items():
        kl = k.lower()
        if any(kl.startswith(s) for s in starts) and v not in (None, ""):
            return str(v)
    return ""


def main(zip_path: str) -> None:
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith((".geojson", ".json"))]
        adm4 = [n for n in names if "adm4" in n.lower()] or names
        print("Using:", adm4[0])
        data = json.loads(z.read(adm4[0]))
    print("Example properties:", data["features"][0]["properties"])

    out = []
    for f in data["features"]:
        p = f["properties"]
        district = pick(p, "adm2_en", "adm2_name", "adm2name")
        if district not in DISTRICTS:
            continue
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        polys = [[[[round(x, ROUND), round(y, ROUND)] for x, y, *_ in ring[::SIMPLIFY_EVERY]]
                  for ring in poly] for poly in polys]
        out.append({"type": "Feature",
                    "geometry": {"type": "MultiPolygon", "coordinates": polys},
                    "properties": {
                        "gn": pick(p, "adm4_en", "adm4_name", "adm4name"),
                        "gn_si": pick(p, "adm4_si"), "gn_ta": pick(p, "adm4_ta"),
                        "gn_code": pick(p, "adm4_pcode"),
                        "ds": pick(p, "adm3_en", "adm3_name", "adm3name"),
                        "district": district,
                        "province": pick(p, "adm1_en", "adm1_name", "adm1name"),
                    }})
    Path("data_static").mkdir(exist_ok=True)
    target = Path("data_static") / "gn_hill.geojson"
    target.write_text(json.dumps({"type": "FeatureCollection", "features": out},
                                 ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(out)} GN divisions to {target} ({target.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../lka_admin_boundaries.geojson.zip")
