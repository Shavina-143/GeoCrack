"""GeoCrack - how much rain has fallen (owner: Heashalla).

We ask Open-Meteo, a free weather service (no key needed), how much rain fell
at a spot. Two versions:

    get_rainfall(lat, lng)         - LIVE: rain in the last 24 and 72 hours
    get_ditwah_rainfall(lat, lng)  - DEMO: the rain during Cyclone Ditwah
                                     (25-29 Nov 2025), for the demo video

Both return the same shape:
    {"rain_24h": 42.5, "rain_72h": 118.0, "source": "Open-Meteo ..."}

Numbers come from weather models, not rain gauges, so they can differ a little
from what fell at one exact spot. Data: Open-Meteo.com (CC BY 4.0).

Try it in the terminal:   python -m core.rainfall
"""

from datetime import datetime, timezone

import requests

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# If Open-Meteo can't be reached during the demo, these Ditwah-level numbers are used
# and clearly labelled, so the demo still works.
DITWAH_FALLBACK = {"rain_24h": 160.0, "rain_72h": 310.0,
                   "source": "Saved Ditwah demo numbers (Open-Meteo not reachable)"}


def get_rainfall(lat, lng):
    """LIVE rain at this spot: total for the last 24 hours and the last 72 hours."""
    try:
        reply = requests.get(FORECAST_URL, params={
            "latitude": lat, "longitude": lng,
            "hourly": "precipitation",   # rain per hour, in mm
            "past_days": 3,              # include the last 3 days
            "forecast_days": 1,
            "timezone": "GMT",           # times in GMT so we can compare with "now"
        }, timeout=15)
        reply.raise_for_status()
        hourly = reply.json()["hourly"]
    except Exception as e:
        # No internet or Open-Meteo is down: say so instead of guessing.
        return {"rain_24h": 0.0, "rain_72h": 0.0,
                "source": "Rainfall unavailable (not counted)", "error": str(e)}

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    # Keep only hours that have already happened (not the forecast for later today)
    past = [(datetime.fromisoformat(t), mm or 0.0)
            for t, mm in zip(hourly["time"], hourly["precipitation"])
            if datetime.fromisoformat(t) <= now]

    last_24 = past[-24:]   # the 24 most recent hours
    last_72 = past[-72:]   # the 72 most recent hours
    return {
        "rain_24h": round(sum(mm for _, mm in last_24), 1),
        "rain_72h": round(sum(mm for _, mm in last_72), 1),
        "source": "Open-Meteo (live, weather model)",
    }


def get_ditwah_rainfall(lat, lng):
    """DEMO: the heaviest rain at this spot during Cyclone Ditwah (25-29 Nov 2025).

    rain_24h = the wettest single day; rain_72h = the wettest 3 days in a row.
    """
    try:
        reply = requests.get(ARCHIVE_URL, params={
            "latitude": lat, "longitude": lng,
            "start_date": "2025-11-25", "end_date": "2025-11-29",
            "daily": "precipitation_sum",   # total rain per day, in mm
            "timezone": "Asia/Colombo",
        }, timeout=15)
        reply.raise_for_status()
        days = [mm or 0.0 for mm in reply.json()["daily"]["precipitation_sum"]]
    except Exception:
        return dict(DITWAH_FALLBACK)

    if not days:
        return dict(DITWAH_FALLBACK)
    wettest_day = max(days)
    wettest_3_days = max(sum(days[i:i + 3]) for i in range(max(1, len(days) - 2)))
    return {
        "rain_24h": round(wettest_day, 1),
        "rain_72h": round(wettest_3_days, 1),
        "source": "Open-Meteo archive, Cyclone Ditwah 25-29 Nov 2025",
    }


# ---------- Rain watch: heavy rain FORECAST for the next 24 hours (added Tue 8 Dec) ----------

def get_forecast_24h(lat, lng):
    """Forecast rain for the next 24 hours, in mm. None if Open-Meteo can't be reached."""
    try:
        reply = requests.get(FORECAST_URL, params={
            "latitude": lat, "longitude": lng, "hourly": "precipitation",
            "forecast_days": 2, "timezone": "GMT"}, timeout=15)
        reply.raise_for_status()
        hourly = reply.json()["hourly"]
    except Exception:
        return None
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    future = [mm or 0.0 for t, mm in zip(hourly["time"], hourly["precipitation"])
              if datetime.fromisoformat(t) > now][:24]
    return round(sum(future), 1)


def rain_watch(places, threshold_mm=75):
    """Which open spots expect heavy rain in the next 24 hours?

    places: [{"spot_id", "place", "lat", "lng", ...}]  (e.g. the latest report of each open spot)
    Returns the ones at or above threshold_mm (NBRO Level 1 = 75 mm), wettest first,
    each with "forecast_24h" added. For the GN dashboard "Rain watch" panel.
    """
    out = []
    for p in places:
        mm = get_forecast_24h(p["lat"], p["lng"])
        if mm is not None and mm >= threshold_mm:
            out.append({**p, "forecast_24h": mm})
    return sorted(out, key=lambda p: -p["forecast_24h"])


# ---------- Rain map: many places in ONE request (added Tue 8 Dec) ----------

def rain_grid(points, mode="live"):
    """Rain at many places at once, for the map.

    points: [(lat, lng), ...]  (e.g. the middle of each DS division)
    mode "live":   last 24 h + next 24 h forecast, in mm
    mode "ditwah": wettest day during Cyclone Ditwah (25-29 Nov 2025), in mm
    Returns [{"lat", "lng", "rain_24h", "forecast_24h"}]; [] if Open-Meteo can't be reached.
    One request for up to ~200 places (Open-Meteo accepts comma-separated coordinates).
    """
    if not points:
        return []
    lats = ",".join(f"{la:.3f}" for la, _ in points)
    lngs = ",".join(f"{lo:.3f}" for _, lo in points)
    try:
        if mode == "ditwah":
            reply = requests.get(ARCHIVE_URL, params={
                "latitude": lats, "longitude": lngs, "start_date": "2025-11-25", "end_date": "2025-11-29",
                "daily": "precipitation_sum", "timezone": "Asia/Colombo"}, timeout=40)
        else:
            reply = requests.get(FORECAST_URL, params={
                "latitude": lats, "longitude": lngs, "hourly": "precipitation",
                "past_days": 1, "forecast_days": 2, "timezone": "GMT"}, timeout=40)
        reply.raise_for_status()
        data = reply.json()
    except Exception:
        return []
    data = data if isinstance(data, list) else [data]
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    out = []
    for (la, lo), d in zip(points, data):
        if mode == "ditwah":
            days = [mm or 0.0 for mm in d["daily"]["precipitation_sum"]]
            out.append({"lat": la, "lng": lo, "rain_24h": round(max(days or [0]), 1), "forecast_24h": None})
            continue
        hours = list(zip(d["hourly"]["time"], d["hourly"]["precipitation"]))
        past = [mm or 0.0 for t, mm in hours if datetime.fromisoformat(t) <= now][-24:]
        future = [mm or 0.0 for t, mm in hours if datetime.fromisoformat(t) > now][:24]
        out.append({"lat": la, "lng": lo, "rain_24h": round(sum(past), 1),
                    "forecast_24h": round(sum(future), 1)})
    return out


# ---------- Quick check from the terminal ----------
if __name__ == "__main__":
    for name, lat, lng in [("Badulla", 6.98, 81.05), ("Nuwara Eliya", 6.97, 80.78)]:
        print(name, "live:  ", get_rainfall(lat, lng))
        print(name, "Ditwah:", get_ditwah_rainfall(lat, lng))

