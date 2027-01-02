"""Many people at the same moment, and a slow Google. Both happened on the test copy on 2 January 2027:
one answer took 147 seconds and every other photo waited behind it."""
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as N

import pytest

PHOTO = b"\xff\xd8\xff\xe0" + b"0" * 400


def _models(monkeypatch, answer):
    from core import ai
    monkeypatch.setattr(ai, "MODEL", "best")
    monkeypatch.setattr(ai, "FALLBACK_MODELS", ["gone", "backup"])
    monkeypatch.setattr(ai, "USE_VERTEX", False)
    monkeypatch.setattr(ai, "client", N(models=N(generate_content=answer)))
    monkeypatch.setattr(ai, "PHOTO_SLOW_S", 0.1)
    return ai


def _gone():
    from google.genai import errors
    return errors.ClientError(404, {"error": {"code": 404, "status": "NOT_FOUND", "message": "no such model"}})


def test_a_slow_photo_check_asks_the_next_model(monkeypatch):
    asked = []

    def answer(model, **k):
        asked.append(model)
        if model == "gone":
            raise _gone()
        time.sleep(2 if model == "best" else 0)
        return N(text='{"from": "%s"}' % model, function_calls=None)
    ai = _models(monkeypatch, answer)
    t = time.time()
    assert "backup" in ai._photo_now(["x"], None).text and time.time() - t < 1
    assert asked == ["best", "gone", "backup"]                # a model Google does not offer is passed over at once


def test_a_quick_photo_check_costs_one_call(monkeypatch):
    asked = []
    ai = _models(monkeypatch, lambda model, **k: asked.append(model) or N(text="{}", function_calls=None))
    ai._photo_now(["x"], None)
    assert asked == ["best"]


def test_a_silent_google_ends_in_a_check_by_hand(monkeypatch):
    ai = _models(monkeypatch, lambda model, **k: time.sleep(1.5))
    monkeypatch.setattr(ai, "PHOTO_LIMIT_S", 0.5)
    t = time.time()
    with pytest.raises(Exception):                            # the app then tells the officer: Level 2, not checked by AI
        ai._photo_now(["x"], None)
    assert time.time() - t < 1.2


def test_five_people_send_at_once_and_nobody_waits_for_the_others(app, monkeypatch):
    client, api = app
    from core import ai, alerts
    quick = ai.check_signs

    def slow(b, m="image/jpeg"):
        time.sleep(0.6)
        return quick(b, m)
    monkeypatch.setattr(ai, "check_signs", slow)

    def send(i):
        r = client.post("/api/report", files={"photo": ("a.jpg", PHOTO + bytes([i]), "image/jpeg")},
                        data={"lang": "en", "lat": 6.80 + i / 50, "lng": 80.70}, headers={"X-Device": f"busy-{i}"}).json()
        while client.get(f"/api/jobs/{r['job']}").json()["state"] == "running":
            time.sleep(.05)
        return r["report_id"], client.get(f"/api/jobs/{r['job']}").json()
    t = time.time()
    with ThreadPoolExecutor(5) as pool:
        out = list(pool.map(send, range(5)))
    assert time.time() - t < 2.4                              # one after the other would take at least 3 seconds
    assert all(j["state"] == "done" and j["result"]["level"] == "red" for _, j in out)
    waiting = [i for a in alerts.list_alerts("awaiting_gn") for i in a["report_ids"]]
    assert {rid for rid, _ in out} <= set(waiting)            # every red report reached the officer


def test_twenty_calls_for_help_at_once_are_all_saved(app):
    from core import alerts, incidents
    with ThreadPoolExecutor(20) as pool:
        helps = list(pool.map(lambda i: incidents.add_assist("medical", 1, f"n{i}", {}, 6.9, 80.6, None)["id"], range(20)))
        sos = list(pool.map(lambda i: alerts.raise_sos({"id": f"busy-sos-{i}", "spot_id": "x"})["id"], range(20)))
    assert set(helps) <= {a["id"] for a in incidents.list_assist()}
    assert set(sos) <= {a["id"] for a in alerts.list_alerts()}


def test_no_internet_is_never_shown_as_no_danger():
    """Found on 2 January 2027: offline, Hazard Watch said "No warning names your area right now"."""
    from pathlib import Path
    from core.web_text5 import WEB_TEXT5
    src = Path(__file__).resolve().parent.parent / "web" / "src"
    assert all(WEB_TEXT5[l][k] for l in ("en", "si", "ta") for k in ("net_off", "list_unknown"))
    for name in ("Home.jsx", "Citizen2.jsx", "MapView.jsx"):
        text = (src / name).read_text(encoding="utf-8")
        for path in ("/api/shelters", "/api/notices"):
            assert all("setList([])" not in line for line in text.splitlines() if path in line), name
    home = (src / "Home.jsx").read_text(encoding="utf-8")
    assert "hub_lv_${overall}" in home and "!wr.ok" in home and "'hub_lv_0'" in home
    assert "(!lvl && !!wr.pending)" in home, "while the official warnings are still being fetched, Home says loading"


def test_chat_never_keeps_a_person_waiting(app, monkeypatch):
    """Found on 2 January 2027: 'I see a new crack, what should I do?' took 20 seconds online and had no limit."""
    from core import ai, assistant as A
    asked = []

    def adk(role, q, lang, ctx, history, model=None):
        asked.append(model)
        time.sleep(3 if model == ai.MODEL else .05)
        return f"from {model}"
    monkeypatch.setattr(A, "USE_ADK", True)
    monkeypatch.setattr(A, "_ask_adk", adk)
    monkeypatch.setattr(A, "CHAT_SLOW_S", .2)
    t = time.monotonic()
    assert A.real_ask("resident", "a crack", "en", {}) == f"from {ai.FALLBACK_MODELS[0]}"
    assert time.monotonic() - t < 2 and asked[0] == ai.MODEL

    monkeypatch.setattr(A, "_ask_adk", lambda *a: time.sleep(3))
    monkeypatch.setattr(A, "CHAT_LIMIT_S", .6)
    t = time.monotonic()
    for lang in ("en", "si", "ta"):
        assert "117" in A.real_ask("resident", "a crack", lang, {})
    assert time.monotonic() - t < 2.9, "nobody answers: the app's own words, in time"
