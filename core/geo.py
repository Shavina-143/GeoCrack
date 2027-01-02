"""GeoCrack - where is this? GN division from a phone location (owner: Haritha).

    find_gn(lat, lng)  -> {"gn", "gn_code", "ds", "district", "province", "source"}
    spot_id_for(lat, lng, reports) -> reuse the spot of an earlier report within 30 m,
                                      so photos of the same crack get compared
    distance_km(lat1, lng1, lat2, lng2)

GN boundaries: Survey Department of Sri Lanka, "Sri Lanka - Subnational Administrative
Boundaries" (COD-AB, admin level 4 = Grama Niladhari divisions), via HDX.
The full file is 127 MB, so tools/build_gn.py cuts it down to the hill-country
districts and saves data_static/gn_hill.geojson (a few MB), which this file reads.

If that file is missing, the nearest demo spot is used and "source" says so.

Try it:   python -m core.geo 6.98 81.05
"""

import json
import math
import sys
from array import array
from functools import lru_cache
from pathlib import Path

from core.spots import SPOTS

# All-island file when it has been built (tools/build_gn.py), else the 13 hill districts.
GN_FILE = next((f for f in (Path("data_static") / "gn_lk.geojson", Path("data_static") / "gn_hill.geojson")
                if f.exists()), Path("data_static") / "gn_hill.geojson")
SAME_SPOT_M = 30   # two reports closer than this are treated as the same crack


def distance_km(lat1, lng1, lat2, lng2) -> float:
    """Straight-line distance on the Earth (Haversine)."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _rings(geometry):
    """All outer rings of a Polygon/MultiPolygon as lists of (lng, lat)."""
    if geometry["type"] == "Polygon":
        return [geometry["coordinates"]]
    if geometry["type"] == "MultiPolygon":
        return geometry["coordinates"]
    return []


def _flat(ring):
    """[[lng, lat], ...] -> array('d', [lng0, lat0, lng1, lat1, ...]): about 10x less memory
    than nested Python lists, which matters with 14,000 GN boundaries on a small server."""
    a = array("d")
    for p in ring:
        a.append(p[0])
        a.append(p[1])
    return a


def _in_ring(lng, lat, ring) -> bool:
    """Ray casting. ring is a flat array (see _flat) or a list of [lng, lat] points."""
    if not isinstance(ring, array):
        ring = _flat(ring)
    n = len(ring) // 2
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = ring[2 * i], ring[2 * i + 1]
        xj, yj = ring[2 * j], ring[2 * j + 1]
        if (yi > lat) != (yj > lat) and lng < (xj - xi) * (lat - yi) / (yj - yi + 1e-15) + xi:
            inside = not inside
        j = i
    return inside


def _in_polygon(lng, lat, polygon) -> bool:
    """polygon = [outer ring, hole, hole, ...]"""
    if not polygon or not _in_ring(lng, lat, polygon[0]):
        return False
    return not any(_in_ring(lng, lat, hole) for hole in polygon[1:])


GN_PACK = GN_FILE.with_suffix(".pack")    # made by tools/pack_gn.py from GN_FILE


@lru_cache(maxsize=1)
def _load_gn():
    """All GN boundaries as (min_lng, min_lat, max_lng, max_lat, polygons, properties).

    Uses the pre-packed file when it is there and up to date: reading it never builds the
    big nested lists the GeoJSON needs, so the server stays far below free-hosting memory limits."""
    if GN_FILE.exists() and GN_PACK.exists():      # matched by size below (git checkouts reset file dates)
        try:
            import pickle
            with open(GN_PACK, "rb") as f:
                packed = pickle.load(f)     # our own file, shipped with the app (never user data)
            if packed.get("source_size") == GN_FILE.stat().st_size:
                return packed["items"]
        except Exception:
            pass
    return _parse_gn()


def _parse_gn():
    if not GN_FILE.exists():
        return []
    data = json.loads(GN_FILE.read_text(encoding="utf-8"))
    out = []
    for f in data["features"]:
        polys = [[_flat(r) for r in poly] for poly in _rings(f["geometry"])]
        xs = [poly[0][k] for poly in polys for k in range(0, len(poly[0]), 2)]
        ys = [poly[0][k] for poly in polys for k in range(1, len(poly[0]), 2)]
        out.append((min(xs), min(ys), max(xs), max(ys), polys, f["properties"]))
        f["geometry"] = None          # drop the big nested lists as we go
    del data
    import gc
    gc.collect()
    return out


def find_gn(lat: float, lng: float) -> dict:
    """The GN division that contains this point."""
    for x0, y0, x1, y1, polys, props in _load_gn():
        if x0 <= lng <= x1 and y0 <= lat <= y1 and any(_in_polygon(lng, lat, p) for p in polys):
            return {**props, "source": "Survey Department GN boundaries (COD-AB)"}
    # Fallback: nearest demo spot (clearly labelled)
    sid, spot = min(SPOTS.items(), key=lambda kv: distance_km(lat, lng, kv[1]["lat"], kv[1]["lng"]))
    return {"gn": spot["gn_division"], "gn_code": sid, "ds": spot.get("ds", ""),
            "district": spot.get("district", ""), "province": "",
            "source": "nearest demo spot (GN boundary file not found)" if not _load_gn()
            else "outside the hill-country GN file - nearest demo spot used"}


def gn_tree() -> dict:
    """{district: {ds: [gn, ...]}} for the sign-up dropdowns.

    From the GN boundary file when it exists, else from the demo spots.
    """
    tree: dict = {}
    for *_, props in _load_gn():
        tree.setdefault(props.get("district", ""), {}).setdefault(props.get("ds", ""), set()).add(props.get("gn", ""))
    if not tree:
        for s in SPOTS.values():
            tree.setdefault(s.get("district", ""), {}).setdefault(s.get("ds", ""), set()).add(s["gn_division"])
    return {d: {ds: sorted(g for g in gns if g) for ds, gns in sorted(dss.items())}
            for d, dss in sorted(tree.items())}


_TREE = None


def places_tree() -> dict:
    """Province -> District -> DS, with Sinhala/Tamil names, for the sign-up dropdowns.
    {provinces: [{en, si, ta, districts: [{en, si, ta, ds: [{en, si, ta}]}]}], all_island: bool}"""
    global _TREE
    if _TREE is not None:
        return _TREE
    prov: dict = {}
    for *_, p in _load_gn():
        pr = prov.setdefault(p.get("province") or "", {"en": p.get("province") or "", "si": p.get("province_si") or "",
                                                       "ta": p.get("province_ta") or "", "districts": {}})
        d = pr["districts"].setdefault(p.get("district") or "", {"en": p.get("district") or "",
                                                                  "si": p.get("district_si") or "",
                                                                  "ta": p.get("district_ta") or "", "ds": {}})
        d["ds"].setdefault(p.get("ds") or "", {"en": p.get("ds") or "", "si": p.get("ds_si") or "",
                                               "ta": p.get("ds_ta") or ""})
    out = []
    for pr in sorted(prov.values(), key=lambda x: x["en"]):
        dists = []
        for d in sorted(pr["districts"].values(), key=lambda x: x["en"]):
            dists.append({**{k: d[k] for k in ("en", "si", "ta")}, "ds": sorted(d["ds"].values(), key=lambda x: x["en"])})
        out.append({**{k: pr[k] for k in ("en", "si", "ta")}, "districts": dists})
    _TREE = {"provinces": out, "all_island": GN_FILE.name == "gn_lk.geojson"}
    return _TREE


def gn_home(gn: str, district: str = "", ds: str = "") -> dict:
    """Where an officer's own GN division sits: {province, district, ds, gn}, or {} if not found.
    GN names repeat across the island, so an account's district/DS (when set) narrows it down."""
    for *_, p in _load_gn():
        if (p.get("gn") or "").lower() == gn.lower() and (not district or p.get("district") == district) \
                and (not ds or p.get("ds") == ds):
            return {"province": p.get("province") or "", "district": p.get("district") or "",
                    "ds": p.get("ds") or "", "gn": p.get("gn")}
    return {}


def _area(rows: list, whole_ds: bool = False) -> dict:
    """Names and middle point of one GN division, or of a whole DS division (rows from _load_gn)."""
    if not rows:
        return {}
    x0, y0 = min(r[0] for r in rows), min(r[1] for r in rows)
    x1, y1 = max(r[2] for r in rows), max(r[3] for r in rows)
    p = rows[0][5]
    out = {**p, "lat": round((y0 + y1) / 2, 5), "lng": round((x0 + x1) / 2, 5)}
    if whole_ds:
        out = {k: v for k, v in out.items() if not k.startswith("gn")}
    return out


def find_area(district: str, ds: str, gn: str = "") -> dict:
    """A GN division by its names, or the whole DS division when gn is empty. {} if there is no such place."""
    rows = [r for r in _load_gn() if r[5].get("district") == district and r[5].get("ds") == ds
            and (not gn or r[5].get("gn") == gn)]
    return _area(rows[:1] if gn else rows, whole_ds=not gn)


def areas_in(district: str, ds: str) -> list[dict]:
    """Every GN division of a DS division, by name."""
    rows = [r for r in _load_gn() if r[5].get("district") == district and r[5].get("ds") == ds and r[5].get("gn")]
    return sorted((_area([r]) for r in rows), key=lambda p: p["gn"])


@lru_cache(maxsize=4096)
def gn_by_code(code: str) -> dict:
    return _area([r for r in _load_gn() if r[5].get("gn_code") == code][:1])


def gn_list(district: str, ds: str) -> list[dict]:
    """GN divisions of one DS division: [{en, si, ta}] (Tamil GN names are often missing in the source)."""
    seen = {}
    for *_, p in _load_gn():
        if p.get("district") == district and p.get("ds") == ds and p.get("gn"):
            seen.setdefault(p["gn"], {"en": p["gn"], "si": p.get("gn_si") or "", "ta": p.get("gn_ta") or "", "code": p.get("gn_code", "")})
    return sorted(seen.values(), key=lambda x: x["en"])


def spot_id_for(lat: float, lng: float, reports: list[dict], gn_code: str = "") -> str:
    """Reuse the spot_id of an earlier report within SAME_SPOT_M metres, else make a new one."""
    best, best_m = None, SAME_SPOT_M
    for r in reports:
        if r.get("lat") is None or r.get("lng") is None:
            continue
        m = distance_km(lat, lng, r["lat"], r["lng"]) * 1000
        if m <= best_m:
            best, best_m = r.get("spot_id"), m
    return best or f"{gn_code or 'spot'}-{lat:.5f},{lng:.5f}"


if __name__ == "__main__":
    lat, lng = (float(sys.argv[1]), float(sys.argv[2])) if len(sys.argv) > 2 else (6.98, 81.05)
    print(json.dumps(find_gn(lat, lng), ensure_ascii=False, indent=2))


# ---------- DS division outlines (for the rain map); moved here from the old Streamlit map view ----------

DS_FILE = next((f for f in (Path("data_static") / "ds_lk.geojson", Path("data_static") / "ds_hill.geojson")
                if f.exists()), Path("data_static") / "ds_hill.geojson")


@lru_cache(maxsize=1)
def _ds_shapes() -> dict:
    if not DS_FILE.exists():
        return {"type": "FeatureCollection", "features": []}
    return json.loads(DS_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def ds_centres() -> list[dict]:
    """Middle point of each DS division (average of its outline points)."""
    out = []
    for f in _ds_shapes()["features"]:
        pts = [pt for poly in f["geometry"]["coordinates"] for pt in poly[0]]
        if pts:
            out.append({"ds": f["properties"]["ds"], "district": f["properties"]["district"],
                        "lng": sum(p[0] for p in pts) / len(pts), "lat": sum(p[1] for p in pts) / len(pts)})
    return out
