"""pages/4_Map.py — the landslide map: NBRI warning by DS division, rain, reports and road blocks."""

import streamlit as st

from core.hazards import public_hazards
from core.map_view import severity_map
from core.storage import load_reports
from core.ui import brand_header, tr

ss = st.session_state
lang = ss["lang"]
brand_header(f"🗺️ {tr('map_page', lang)}")

officer = ss.get("role") == "officer"
reports = load_reports()
if not officer:
    # residents see report dots only near their chosen place, without who reported them
    loc = ss.get("loc")
    if loc:
        from core.geo import distance_km
        reports = [r for r in reports if r.get("lat") is not None
                   and distance_km(loc[0], loc[1], r["lat"], r["lng"]) <= 15]
    else:
        reports = []
severity_map(lang, reports, public_hazards(), show_reports=True, key="map_page",
             centre=ss.get("loc"))
