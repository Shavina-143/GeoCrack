"""Cut the 127 MB national GN boundary file down to what GeoCrack needs (all 25 districts).

1. Download lka_admin_boundaries.geojson.zip from
   https://data.humdata.org/dataset/cod-ab-lka  (Survey Department of Sri Lanka, COD-AB)
2. Put the zip next to the bimsanna folder (NOT inside it - it is too big for GitHub)
3. From the bimsanna folder run:
       python tools/build_gn.py ..\\lka_admin_boundaries.geojson.zip
   -> writes data_static/gn_lk.geojson (all GN divisions, simplified) and data_static/ds_lk.geojson (map)
   Add --hill to keep only the 13 NBRI landslide districts (old gn_hill/ds_hill files).
"""

import json
import re
import sys
import zipfile
from pathlib import Path

HILL_DISTRICTS = {"Badulla", "Nuwara Eliya", "Kandy", "Kegalle", "Ratnapura", "Matale",
             "Kalutara", "Galle", "Matara", "Hambantota", "Monaragala", "Kurunegala", "Colombo"}
ROUND = 4          # decimal places kept (~10 m)
SIMPLIFY_EVERY = 8  # keep every Nth point (all-island file stays ~25 MB; GN edges move by a few metres)
DISTRICTS = None    # None = all 25 districts; set by --hill
SUFFIX = "lk"


def pick(props: dict, *starts) -> str:
    """Find a property by name prefix, e.g. ADM4_EN / adm4_name - files differ between versions."""
    for k, v in props.items():
        kl = k.lower()
        if any(kl.startswith(s) for s in starts) and v not in (None, ""):
            return str(v)
    return ""


def thin(ring: list, every: int = 0) -> list:
    """Keep every Nth point, rounded; always keep the last point so the ring stays closed."""
    pts = ring[::every or SIMPLIFY_EVERY]
    if pts[-1] != ring[-1]:
        pts = pts + [ring[-1]]
    out = []
    for x, y, *_ in pts:
        p = [round(x, ROUND), round(y, ROUND)]
        if not out or out[-1] != p:
            out.append(p)
    if out[0] != out[-1]:
        out.append(out[0])
    return out


def main(zip_path: str) -> None:
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith((".geojson", ".json"))]
        adm4 = [n for n in names if "adm4" in n.lower() or "admin4" in n.lower()] or names
        print("Using:", adm4[0])
        data = json.loads(z.read(adm4[0]))
    print("Example properties:", {k: v for k, v in list(data["features"][0]["properties"].items())[:8]})

    out = []
    for f in data["features"]:
        p = f["properties"]
        district = pick(p, "adm2_en", "adm2_name", "adm2name").replace(" District", "").strip()
        if DISTRICTS and district not in DISTRICTS:
            continue
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        polys = [[thin(ring) for ring in poly] for poly in polys]
        polys = [[r for r in poly if len(r) >= 4] for poly in polys]
        polys = [poly for poly in polys if poly]
        out.append({"type": "Feature",
                    "geometry": {"type": "MultiPolygon", "coordinates": polys},
                    "properties": {
                        "gn": pick(p, "adm4_en", "adm4_name", "adm4name"),
                        "gn_si": p.get("adm4_name1") or "", "gn_ta": p.get("adm4_name2") or "",
                        "gn_code": pick(p, "adm4_pcode"),
                        "ds": pick(p, "adm3_en", "adm3_name", "adm3name"),
                        "ds_si": p.get("adm3_name1") or "", "ds_ta": p.get("adm3_name2") or "",
                        "district": district,
                        "district_si": (p.get("adm2_name1") or "").split(" ")[0].strip(),
                        "district_ta": re.sub(r"\s*மாவ\S*$", "", p.get("adm2_name2") or "").strip(),
                        "province": pick(p, "adm1_en", "adm1_name", "adm1name").replace(" Province", "").strip(),
                        "province_si": re.sub(r"\s*පළාත$", "", p.get("adm1_name1") or "").strip(),
                        "province_ta": re.sub(r"\s*மாகாணம்$", "", p.get("adm1_name2") or "").strip(),
                    }})
    Path("data_static").mkdir(exist_ok=True)
    target = Path("data_static") / f"gn_{SUFFIX}.geojson"
    target.write_text(json.dumps({"type": "FeatureCollection", "features": out},
                                 ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(out)} GN divisions to {target} ({target.stat().st_size / 1e6:.1f} MB)")
    build_ds(zip_path)


def build_ds(zip_path: str) -> None:
    """DS division outlines (NBRI warns per DS division) for the map, simplified more."""
    with zipfile.ZipFile(zip_path) as z:
        name = next(n for n in z.namelist() if "admin3" in n.lower() or "adm3" in n.lower())
        data = json.loads(z.read(name))
    out = []
    for f in data["features"]:
        p = f["properties"]
        district = pick(p, "adm2_en", "adm2_name", "adm2name").replace(" District", "").strip()
        if DISTRICTS and district not in DISTRICTS:
            continue
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        polys = [[thin(ring, 12) for ring in poly] for poly in polys]
        polys = [[r for r in poly if len(r) >= 4] for poly in polys]
        out.append({"type": "Feature",
                    "geometry": {"type": "MultiPolygon", "coordinates": [q for q in polys if q]},
                    "properties": {"ds": pick(p, "adm3_en", "adm3_name", "adm3name"),
                                   "ds_si": p.get("adm3_name1") or "", "ds_ta": p.get("adm3_name2") or "",
                                   "district": district}})
    target = Path("data_static") / f"ds_{SUFFIX}.geojson"
    target.write_text(json.dumps({"type": "FeatureCollection", "features": out},
                                 ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(out)} DS divisions to {target} ({target.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--hill" in sys.argv:
        DISTRICTS, SUFFIX, SIMPLIFY_EVERY = HILL_DISTRICTS, "hill", 6
    main(args[0] if args else "../lka_admin_boundaries.geojson.zip")
