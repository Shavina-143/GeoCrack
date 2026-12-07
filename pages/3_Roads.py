"""pages/3_Roads.py — public road alerts: "traffic ahead – earth slip" (owner: Haritha).

Google Maps shows that a road is slow. BimSanna says why. Only hazards a GN officer has
checked are shown here (verified / clearing, for 24 h; cleared, for 6 h).
"""

import pandas as pd
import streamlit as st

from core.hazards import public_hazards, hazards_near
from core.ui import brand_header, tr
from core.ui_extra import hazard_card

ss = st.session_state
lang = ss["lang"]

brand_header(f"🚧 {tr('road_alerts', lang)}")

loc = ss.get("loc")
items = hazards_near(loc[0], loc[1], km=50) if loc else public_hazards()

left, right = st.columns([3, 2])
with left:
    if not items:
        st.success(tr("no_road_alerts", lang))
    for h in items:
        hazard_card(h, lang)
with right:
    colours = {"completely_blocked": "#D32F2Fee", "one_lane_blocked": "#E68A00ee",
               "passable_with_caution": "#C9A200ee"}
    rows = [{"lat": h["lat"], "lon": h["lng"],
             "color": "#2E7D32ee" if h["status"] == "cleared" else colours.get(h.get("blockage"), "#777777ee")}
            for h in items]
    if loc:
        rows.append({"lat": loc[0], "lon": loc[1], "color": "#1565C0ee"})
    if rows:
        st.map(pd.DataFrame(rows), latitude="lat", longitude="lon", color="color", size=300, zoom=9)
