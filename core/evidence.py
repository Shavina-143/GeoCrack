"""core/evidence.py - the hazard agent: gathers what an officer would otherwise look up in four places.

For one road hazard it collects rain, the NBRI warning level and other reports close by, then writes two short
sentences for the officer. The facts are read by plain code and always shown, so they are there without AI. The
sentences come from a Google ADK agent that may only use its three tools. It never confirms or dismisses anything.
"""
from __future__ import annotations

import os
import time
import uuid
from datetime import datetime, timedelta

from core.geo import distance_km

NEAR_KM = 1.0
NEAR_DAYS = 3
USE_AGENT = os.getenv("HAZARD_AGENT", "1") == "1"


def rain(lat: float, lng: float) -> dict:
    """Rain in the last and next 24 hours at this place, in mm."""
    from core import conditions as C
    r = C.rain_and_wind(lat, lng) or {}
    if not r:
        return {"known": False}
    return {"known": True, "past_24h_mm": round(r.get("rain_past_24h") or 0), "next_24h_mm": round(r.get("rain_next_24h") or 0)}


def nbri(district: str, ds: str) -> dict:
    """The official NBRI landslide warning level (0 to 3) for this DS division: from a valid bulletin, or 0 when NBRI's
    own page says that no warning is in force. The page must have been read in the last 6 hours: an old copy proves nothing."""
    from core.nbro_feed import is_valid, latest_notice, load_bulletin, nbro_level
    b = load_bulletin()
    if not (b and is_valid(b)):
        n = latest_notice()
        if n.get("no_warning") and time.time() - n.get("_at", 0) < 6 * 3600:
            return {"known": True, "level": 0}
        return {"known": False}
    return {"known": True, "level": nbro_level(district or "", ds or "", b)}


def nearby(lat: float, lng: float, not_id: str = "") -> dict:
    """How many other reports were made within 1 km in the last 3 days."""
    from core import hazards as hz
    from core.storage import load_reports
    since = (datetime.now() - timedelta(days=NEAR_DAYS)).isoformat(timespec="seconds")
    close = lambda x: x.get("lat") is not None and distance_km(lat, lng, x["lat"], x["lng"]) <= NEAR_KM
    roads = [h for h in hz.list_hazards(merged=True) if h["id"] != not_id and h.get("merged_into") != not_id
             and h.get("status") != "dismissed" and (h.get("created_at") or "") >= since and close(h)]
    slopes = [r for r in load_reports() if not r.get("dismissed") and (r.get("taken_at") or "") >= since and close(r)]
    return {"known": True, "road_reports": len(roads), "slope_reports": len(slopes),
            "red_slope_reports": sum(1 for r in slopes if r.get("level") == "red")}


def facts(h: dict) -> dict:
    def safe(fn, *a):
        try:
            return fn(*a)
        except Exception:
            return {"known": False}
    return {"rain": safe(rain, h["lat"], h["lng"]), "nbri": safe(nbri, h.get("district"), h.get("ds")),
            "nearby": safe(nearby, h["lat"], h["lng"], h["id"]), "at": datetime.now().isoformat(timespec="seconds")}


INSTRUCTION = (
    "You help a Grama Niladhari officer in Sri Lanka decide what to check first about a road hazard report. Call all three "
    "tools once. Then write at most two short plain English sentences: what the evidence says together, and what to check. "
    "Use only numbers the tools returned. If a tool answers known=false, say that it could not be checked. Never say that a "
    "place or road is safe, never tell the officer to confirm or dismiss, and never give a cause you cannot see in the data."
)


def write_note(h: dict, f: dict) -> str:
    """The agent's two sentences. Raises when the AI is not available."""
    from google.adk.agents import Agent
    from google.adk.runners import InMemoryRunner
    from google.genai import types
    import asyncio
    from core import ai
    ai.spend("agent")

    def get_rain() -> dict:
        """Rain at the hazard in the last and next 24 hours, in mm."""
        return f["rain"]

    def get_nbri_level() -> dict:
        """Official NBRI landslide warning level for the hazard's division: 0 none, 1 watch, 2 be ready, 3 evacuate."""
        return f["nbri"]

    def get_nearby_reports() -> dict:
        """Other road and slope reports within 1 km in the last 3 days."""
        return f["nearby"]

    agent = Agent(name="hazard_agent", model=ai._active_model or ai.MODEL, description="Gathers evidence about one road hazard",
                  instruction=INSTRUCTION, tools=[get_rain, get_nbri_level, get_nearby_reports])
    runner = InMemoryRunner(agent=agent, app_name="geocrack")
    sid = uuid.uuid4().hex
    asyncio.run(runner.session_service.create_session(app_name="geocrack", user_id="officer", session_id=sid))
    ai_ = h.get("ai") or {}
    ask = f"Report: {h.get('hazard_type') or 'unknown hazard'}, {h.get('blockage') or 'blockage unknown'}. Photo check: {ai_.get('evidence') or 'none'}"
    text = ""
    for ev in runner.run(user_id="officer", session_id=sid, new_message=types.Content(role="user", parts=[types.Part(text=ask)])):
        if ev.is_final_response() and ev.content and ev.content.parts:
            text = "".join(p.text or "" for p in ev.content.parts).strip()
    if not text:
        raise RuntimeError("the agent gave no answer")
    return text[:500]


def gather(h: dict) -> dict:
    f = facts(h)
    if USE_AGENT:
        try:
            f["note"] = write_note(h, f)
        except Exception as e:
            print("hazard agent:", str(e)[:160], flush=True)
    return f
