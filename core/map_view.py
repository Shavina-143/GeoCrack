"""core/map_view.py — the landslide map (owner: Haritha).

    severity_map(lang, reports, hazards, show_reports=True)

Layers (each can be switched on/off):
    NBRI warning  — DS divisions shaded by today's NBRI level (yellow / orange / red)
    Rain          — blue circles: rain in the last 24 h at the middle of each DS division
                    (live from Open-Meteo, or the Cyclone Ditwah replay in demo mode)
    Reports       — GeoCrack reports, coloured by level (officers only, or the resident's own area)
    Road hazards  — checked road blocks
Boundaries: Survey Department of Sri Lanka (COD-AB), via data_static/ds_hill.geojson.
"""

from __future__ import annotations

import json
import time
from functools import lru_cache
from pathlib import Path

import pydeck as pdk
import streamlit as st

from core.ui import tr

DS_FILE = next((f for f in (Path("data_static") / "ds_lk.geojson", Path("data_static") / "ds_hill.geojson")
                if f.exists()), Path("data_static") / "ds_hill.geojson")
LEVEL_RGBA = {3: [211, 47, 47, 120], 2: [230, 138, 0, 110], 1: [230, 200, 0, 100], 0: [0, 0, 0, 0]}
REPORT_RGB = {"red": [198, 40, 40], "amber": [224, 142, 11], "yellow": [212, 176, 0], "green": [46, 125, 79]}
HAZARD_RGB = {"completely_blocked": [90, 14, 36], "one_lane_blocked": [160, 60, 20],
              "passable_with_caution": [120, 100, 20]}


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


@st.cache_data(ttl=3600, show_spinner=False)
def _rain(mode: str) -> list[dict]:
    from core.rainfall import rain_grid
    centres = ds_centres()
    grid = rain_grid([(c["lat"], c["lng"]) for c in centres], mode)
    return [{**c, **g} for c, g in zip(centres, grid)]


def _shaded_ds() -> list[dict]:
    """DS outlines with the NBRI level of each one (0 = no warning)."""
    try:
        from core.nbro_feed import load_bulletin, is_valid, nbro_level
        b = load_bulletin()
        ok = is_valid(b)
    except Exception:
        b, ok = None, False
    feats = []
    for f in _ds_shapes()["features"]:
        p = f["properties"]
        lvl = nbro_level(p["district"], p["ds"], b) if ok else 0
        feats.append({**f, "properties": {**p, "level": lvl, "fill": LEVEL_RGBA[lvl],
                                          "label": f"{p['ds']} DS · {p['district']} · NBRI "
                                                   + ({3: 'Level 3', 2: 'Level 2', 1: 'Level 1'}.get(lvl, 'no warning'))}})
    return feats


def severity_map(lang: str, reports: list[dict], hazards: list[dict], show_reports: bool = True,
                 key: str = "map", centre: tuple[float, float] | None = None) -> None:
    demo = st.session_state.get("demo_mode", False)
    c = st.columns(4)
    show_nbri = c[0].toggle(f"🏛️ {tr('map_nbri', lang)}", value=True, key=f"{key}_nbri")
    show_rain = c[1].toggle(f"🌧️ {tr('map_rain', lang)}", value=True, key=f"{key}_rain")
    show_rep = c[2].toggle(f"📍 {tr('map_reports', lang)}", value=show_reports, key=f"{key}_rep")
    show_road = c[3].toggle(f"🚧 {tr('road_alerts', lang)}", value=True, key=f"{key}_road")

    layers = []
    if show_nbri:
        feats = _shaded_ds()
        layers.append(pdk.Layer(
            "GeoJsonLayer", {"type": "FeatureCollection", "features": feats}, pickable=True,
            stroked=True, filled=True, get_fill_color="properties.fill", get_line_color=[120, 90, 60, 90],
            line_width_min_pixels=0.5))
    if show_rain:
        rain = _rain("ditwah" if demo else "live")
        rows = [{"lat": r["lat"], "lng": r["lng"], "mm": r["rain_24h"],
                 "label": f"{r['ds']} DS · rain 24 h: {r['rain_24h']:.0f} mm"
                          + (f" · next 24 h: {r['forecast_24h']:.0f} mm" if r.get("forecast_24h") is not None else "")}
                for r in rain if r.get("rain_24h") is not None]
        if rows:
            layers.append(pdk.Layer(
                "ScatterplotLayer", rows, pickable=True, get_position=["lng", "lat"],
                get_radius="200 + mm * 40", get_fill_color=[21, 101, 192, 70], get_line_color=[21, 101, 192, 160],
                stroked=True, line_width_min_pixels=1))
        st.caption("🌧️ " + (tr("map_rain_ditwah", lang) if demo else tr("map_rain_live", lang))
                   + ("" if rows else f" · {tr('map_rain_unavailable', lang)}"))
    if show_rep:
        latest = {}
        for r in sorted(reports, key=lambda r: r.get("taken_at", "")):
            if r.get("lat") is not None:
                latest[r.get("spot_id")] = r
        rows = [{"lat": r["lat"], "lng": r["lng"], "color": REPORT_RGB.get(r.get("level"), [120, 120, 120]),
                 "label": f"{r.get('place', '')} · {tr('level_' + str(r.get('level')), lang)} · "
                          f"{(r.get('rain') or {}).get('rain_24h', 0):.0f} mm"} for r in latest.values()]
        if rows:
            layers.append(pdk.Layer(
                "ScatterplotLayer", rows, pickable=True, get_position=["lng", "lat"], get_radius=900,
                radius_min_pixels=7, get_fill_color="color", get_line_color=[255, 255, 255],
                stroked=True, line_width_min_pixels=2))
    if show_road:
        rows = [{"lat": h["lat"], "lng": h["lng"], "color": HAZARD_RGB.get(h.get("blockage"), [90, 90, 90]),
                 "label": f"🚧 {(h.get('hazard_type') or '').replace('_', ' ')} · {h.get('road') or ''} · "
                          f"{tr('hz_' + h.get('status', 'verified'), lang)}"} for h in hazards]
        if rows:
            layers.append(pdk.Layer(
                "ScatterplotLayer", rows, pickable=True, get_position=["lng", "lat"], get_radius=500,
                radius_min_pixels=6, get_fill_color="color", get_line_color=[255, 230, 120],
                stroked=True, line_width_min_pixels=2))

    lat, lng = centre or (7.05, 80.75)
    st.pydeck_chart(pdk.Deck(
        layers=layers, initial_view_state=pdk.ViewState(latitude=lat, longitude=lng, zoom=7.6 if not centre else 10),
        tooltip={"text": "{label}"}, map_style=None), height=520, key=key)
    st.markdown(
        "<div style='display:flex;flex-wrap:wrap;gap:.9rem;font-size:.85rem;color:#4a4036'>"
        f"<span><b style='color:#D32F2F'>■</b> NBRI L3</span><span><b style='color:#E68A00'>■</b> NBRI L2</span>"
        f"<span><b style='color:#E6C800'>■</b> NBRI L1</span>"
        f"<span><b style='color:#1565C0'>●</b> {tr('map_rain', lang)}</span>"
        f"<span><b style='color:#C62828'>●</b><b style='color:#E08E0B'>●</b><b style='color:#D4B000'>●</b>"
        f"<b style='color:#2E7D4F'>●</b> {tr('map_reports', lang)}</span>"
        f"<span><b style='color:#163A2A'>●</b> {tr('road_alerts', lang)}</span></div>"
        "<div style='font-size:.75rem;color:#8a7f72;margin-top:.3rem'>Boundaries: Survey Department of Sri Lanka "
        "(COD-AB). Rain: Open-Meteo (CC BY 4.0).</div>", unsafe_allow_html=True)
