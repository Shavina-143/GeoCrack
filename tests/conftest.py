"""Test setup: every test runs in a throw-away folder, with Gemini and the internet replaced by fakes.

So tests are fast and free, never touch the real data/ folder, never use a real API key, and give the
same answer on a laptop and on GitHub Actions. The fakes are switched on only for tests that use the
`app` fixture (tests/test_security.py); the rule and Met-feed tests use the real code.
"""
from __future__ import annotations

import atexit
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FAKE_KEY = "test-key-never-real-0000"

# Officer accounts used by the tests (the real ones live in a Cloud Run secret).
ACCOUNTS = {
    "gn-demo-1": {"pin": "4821", "name": "Demo supervisor", "gn": "__all__"},
    "gn-hatton": {"pin": "7391", "name": "Hatton South GN", "gn": "Hatton South"},
}

# Set before any app module is imported; values already set are never overwritten by a local .env file.
os.environ.update({
    "GEMINI_API_KEY": FAKE_KEY, "GEMINI_API_KEY_BACKUP": "", "OFFICER_PIN": "",
    "ROAR_API_KEY": "", "ROAR_BASE_URL": "",               # never the real Roar AI key from .env
    "GOOGLE_GENAI_USE_VERTEXAI": "", "GOOGLE_CLOUD_PROJECT": "",      # and never the real Vertex AI project
    "OFFICER_ACCOUNTS": json.dumps(ACCOUNTS), "API_SECRET": "test-secret-only",
    "GEOCRACK_MET_FEED_FILE": str(ROOT / "tests" / "fixtures" / "met_warnings.json"),
    "GEOCRACK_ROAD_NEWS": "0", "SMTP_HOST": "",
})


class FakeGemini:
    """What the fake 'Gemini' returns; `down = True` makes every call fail like a used-up quota."""
    down = False


def _work_dir() -> Path:
    d = Path(tempfile.mkdtemp(prefix="geocrack-test-"))
    atexit.register(shutil.rmtree, d, ignore_errors=True)
    for name in ("data_static",):
        try:
            os.symlink(ROOT / name, d / name, target_is_directory=True)
        except (OSError, NotImplementedError):      # Windows without symlink rights: copy instead
            shutil.copytree(ROOT / name, d / name)
    return d


def _install_fakes():
    # generous limits in tests (one test lowers them on purpose); the app's defaults are 6 and 30 an hour
    os.environ.setdefault("BIMSANNA_LIMIT_ANON", "1000")
    os.environ.setdefault("BIMSANNA_LIMIT_USER", "1000")
    from google.genai import errors
    import core.ai as ai

    def maybe_down():
        if FakeGemini.down:
            raise errors.ClientError(429, {"error": {"code": 429, "message": "quota (test)", "status": "RESOURCE_EXHAUSTED"}})

    def check_signs(b, m="image/jpeg"):
        maybe_down()
        return {"image_usable": True, "quality_issue": "none", "scale_reference_visible": True,
                "signs": [{"type": "ground_crack", "severity": "high", "confidence": 0.9, "evidence": "open crack"}]}

    def compare_crack(*a, **k):
        maybe_down()
        return {"same_spot": "yes", "change": "wider", "confidence": 0.8, "evidence": "gap wider"}

    def call_gemini(*a, **k):
        maybe_down()
        raise RuntimeError("no real Gemini in tests")

    ai.check_signs = check_signs
    ai.compare_crack = compare_crack
    ai.summarise = lambda r, l="si": (maybe_down(), f"[{l}] summary")[1]
    ai.translate = lambda t, to, fr=None: t
    ai.check_road_hazard = lambda b, m="image/jpeg": {"image_usable": True, "hazard_type": "fallen_tree",
                                                       "blockage": "one_lane_blocked", "confidence": 0.8, "evidence": "tree"}
    ai.transcribe_note = lambda b, m="audio/wav": {"text": "test note", "language": "en"}
    ai._call_gemini = call_gemini

    import core.pipeline as P
    P.get_rainfall = lambda lat, lng: {"rain_24h": 160.0, "rain_72h": 300.0, "source": "test"}
    import core.rainfall as RF
    RF.get_forecast_24h = lambda lat, lng: 20.0
    RF.get_rainfall = lambda lat, lng: {"rain_24h": 12.0, "rain_72h": 30.0, "source": "test"}
    RF.get_ditwah_rainfall = lambda lat, lng: {"rain_24h": 160.0, "rain_72h": 310.0, "source": "test"}
    import core.conditions as C
    C.rain_and_wind = lambda lat, lng: {"rain_past_24h": 12.0, "rain_next_24h": 8.0, "rain_next_48h": 15.0,
                                        "gust_max_24h": 30, "hourly_next": [0.5] * 24, "gust_hourly_next": [30] * 24}
    C.flood = lambda lat, lng: None
    C.cyclone = lambda: {"reachable": True, "events": []}
    import core.voice as V
    V.real_speak = getattr(V, 'real_speak', V._speak)
    V._speak = call_gemini                               # no test asks Google for a voice
    import core.nbro_feed as NF
    NF.latest_notice = lambda *a, **k: {}
    NF.refresh_in_background = lambda *a, **k: ""
    import core.news as N
    N.get_landslide_news = lambda *a, **k: []
    import core.assistant as AS
    AS.real_ask = getattr(AS, "real_ask", AS.ask)
    AS.ask = lambda *a, **k: "(test answer)"


@pytest.fixture(scope="session")
def app():
    """(TestClient, api module) running in a throw-away folder with fakes."""
    old = os.getcwd()
    os.chdir(_work_dir())
    sys.path.insert(0, str(ROOT))
    _install_fakes()
    import api
    from fastapi.testclient import TestClient
    with TestClient(api.app) as client:
        yield client, api
    os.chdir(old)


@pytest.fixture()
def gemini():
    FakeGemini.down = False
    yield FakeGemini
    FakeGemini.down = False


def wait_job(client, job: str, timeout: float = 20.0) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        s = client.get(f"/api/jobs/{job}").json()
        if s.get("state") in ("done", "error"):
            return s
        time.sleep(0.2)
    raise AssertionError(f"job {job} did not finish")
