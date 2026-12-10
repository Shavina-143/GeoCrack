"""tools/pack_gn.py — pre-pack the GN boundaries so the server never parses the 21 MB GeoJSON.

    python tools/pack_gn.py

Writes data_static/gn_lk.pack next to data_static/gn_lk.geojson. Same boundaries, same results,
but loading it needs far less memory (important on small free servers). Run it again whenever
the GeoJSON changes; the app ignores a pack that no longer matches the GeoJSON.
"""
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import geo  # noqa: E402

items = geo._parse_gn()
out = geo.GN_PACK
with open(out, "wb") as f:
    pickle.dump({"source_size": geo.GN_FILE.stat().st_size, "items": items}, f, protocol=pickle.HIGHEST_PROTOCOL)
print(f"{len(items)} GN boundaries -> {out} ({out.stat().st_size / 1e6:.1f} MB)")
