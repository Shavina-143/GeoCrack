"""core/conditions.py - weather and hazard conditions for a place (owner: Haritha).

Everything here is free and needs no key:
    rain_and_wind(lat, lng)  Open-Meteo forecast: rain last 24 h, next 24 h, wind gusts next 24 h
    flood(lat, lng)          Open-Meteo Flood API (GloFAS river model): river flow vs normal
    cyclone()                GDACS (EU Joint Research Centre) tropical-cyclone feed, Sri Lanka only

These are computer forecasts, NOT official warnings. The app always shows the official source
next to them (Department of Meteorology, Irrigation Department, DMC). Never says "safe".
"""

from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FLOOD_URL = "https://flood-api.open-meteo.com/v1/flood"
GDACS_TC_URL = "https://www.gdacs.org/xml/rss_tc_7d.xml"

OFFICIAL = {
    "met": "https://www.meteo.gov.lk",
    "irrigation": "https://www.irrigation.gov.lk",
    "dmc": "https://www.dmc.gov.lk",
    "gdacs": "https://www.gdacs.org",
}

# Gust levels (km/h) used only to pick the wording; the Met Department's warnings decide.
GUST_STRONG = 50
GUST_SEVERE = 70

_cache: dict = {}


def _cached(key, seconds, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < seconds:
        return hit[1]
    val = fn()
    _cache[key] = (time.time(), val)
    return val


def rain_and_wind(lat: float, lng: float) -> dict | None:
    """{rain_past_24h, rain_next_24h, rain_next_48h, gust_max_24h, hourly_next: [mm x 24]}, or None."""
    def fetch():
        r = requests.get(FORECAST_URL, params={
            "latitude": lat, "longitude": lng, "hourly": "precipitation,wind_gusts_10m",
            "past_days": 1, "forecast_days": 3, "timezone": "GMT"}, timeout=15)
        r.raise_for_status()
        h = r.json()["hourly"]
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        times = [datetime.fromisoformat(t) for t in h["time"]]
        rain = [x or 0.0 for x in h["precipitation"]]
        gust = [x or 0.0 for x in h["wind_gusts_10m"]]
        past = [m for t, m in zip(times, rain) if 0 <= (now - t).total_seconds() < 24 * 3600]
        nxt = [(t, m, g) for t, m, g in zip(times, rain, gust) if t > now]
        return {
            "rain_past_24h": round(sum(past), 1),
            "rain_next_24h": round(sum(m for _, m, _ in nxt[:24]), 1),
            "rain_next_48h": round(sum(m for _, m, _ in nxt[:48]), 1),
            "gust_max_24h": round(max([g for _, _, g in nxt[:24]] or [0]), 0),
            "hourly_next": [round(m, 1) for _, m, _ in nxt[:24]],
            "gust_hourly_next": [round(g) for _, _, g in nxt[:24]],
        }
    try:
        return _cached(("rw", round(lat, 2), round(lng, 2)), 1800, fetch)
    except Exception:
        return None


def flood(lat: float, lng: float) -> dict | None:
    """River flow near the place compared with its usual flow (GloFAS model, ~5 km grid).
    {level: 'high'|'raised'|'normal', ratio, peak_day, discharge_max, discharge_mean} or None."""
    def fetch():
        r = requests.get(FLOOD_URL, params={
            "latitude": lat, "longitude": lng, "daily": "river_discharge,river_discharge_mean",
            "forecast_days": 7, "past_days": 1}, timeout=15)
        r.raise_for_status()
        d = r.json()["daily"]
        rows = [(t, q or 0.0, m or 0.0) for t, q, m in zip(d["time"], d["river_discharge"], d["river_discharge_mean"])]
        if not rows:
            return None
        peak = max(rows, key=lambda x: x[1])
        mean = sum(m for _, _, m in rows) / len(rows) or 0.0
        ratio = round(peak[1] / mean, 2) if mean > 0.5 else 0.0   # tiny streams: too noisy to say
        level = "high" if ratio >= 2.5 else "raised" if ratio >= 1.5 else "normal"
        return {"level": level, "ratio": ratio, "peak_day": peak[0],
                "discharge_max": round(peak[1], 1), "discharge_mean": round(mean, 1)}
    try:
        return _cached(("fl", round(lat, 2), round(lng, 2)), 3 * 3600, fetch)
    except Exception:
        return None


def cyclone() -> dict:
    """Active tropical cyclones (last 7 days) that GDACS says affect Sri Lanka.
    {reachable, events: [{name, alert (Green/Orange/Red), title, link, from, to}]}"""
    def fetch():
        r = requests.get(GDACS_TC_URL, timeout=15, headers={"User-Agent": "GeoCrack/1.0"})
        r.raise_for_status()
        ns = {"gdacs": "http://www.gdacs.org"}
        root = ET.fromstring(r.content)
        events = []
        for it in root.iter("item"):
            country = (it.findtext("gdacs:country", "", ns) or "") + " " + (it.findtext("gdacs:iso3", "", ns) or "")
            text = (it.findtext("title") or "") + " " + (it.findtext("description") or "")
            if not re.search(r"Sri Lanka|\bLKA\b", country + " " + text):
                continue
            events.append({
                "name": it.findtext("gdacs:eventname", "", ns),
                "alert": it.findtext("gdacs:alertlevel", "", ns) or "Green",
                "title": (it.findtext("title") or "").strip(),
                "link": (it.findtext("link") or OFFICIAL["gdacs"]).strip(),
                "from": it.findtext("gdacs:fromdate", "", ns),
                "to": it.findtext("gdacs:todate", "", ns),
            })
        return {"reachable": True, "events": events}
    try:
        return _cached("tc", 1800, fetch)
    except Exception:
        return {"reachable": False, "events": []}
