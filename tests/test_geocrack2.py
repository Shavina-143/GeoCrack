"""GeoCrack 2.0 (31 Dec 2026): Drive Mode, one card per hazard, the one-time sign-in, and the report tracker.

The AI is always a fake here. These tests check the rules around it: what is kept, who is told, and when."""
import io
import time
import uuid

import pytest

from test_security import JPEG, auth, login

ROAD = (6.9497, 80.7891)            # near Nuwara Eliya
ROCKS = {"image_usable": True, "hazard_type": "rocks_or_rockfall", "blockage": "one_lane_blocked",
         "confidence": 0.9, "evidence": "rocks on the lane", "model": "fake", "seconds": 0.1}
CLEAR = {"image_usable": True, "hazard_type": "none", "blockage": None, "confidence": 0.95, "evidence": "clear road"}


def _look(client, where, device="phone-a", **data):
    r = client.post("/api/drive/look", headers={"X-Device": device}, files={"photo": ("f.jpg", JPEG, "image/jpeg")},
                    data={"lat": str(where[0]), "lng": str(where[1]), "lang": "en", **data})
    assert r.status_code == 200, r.text
    return r.json()


def _until(fn, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        x = fn()
        if x:
            return x
        time.sleep(0.05)
    raise AssertionError("it did not happen in time")


@pytest.fixture()
def road(app, monkeypatch):
    """(client, api, sees): `sees[0]` is what the quick look answers. The stronger check says rocks too.
    Every test starts with an empty hazard list, so 'one card' really means one."""
    client, api = app
    from core import ai, hazards as hz
    sees = [ROCKS]
    monkeypatch.setattr(api.DRIVE, "quick_look", lambda b, m="image/jpeg": dict(sees[0]))
    monkeypatch.setattr(ai, "check_road_hazard", lambda b, m="image/jpeg": dict(ROCKS))
    monkeypatch.delenv("ROAR_API_KEY", raising=False)
    hz._save([])
    yield client, api, sees
    _until(lambda: all(h.get("evidence") for h in hz.list_hazards() if h.get("source") == "drive"),
           timeout=25)   # let the checks end; they ask the live rain service, which may take up to 15 s
    hz._save([])


# ---------- Drive Mode ----------

def test_a_photo_without_a_hazard_is_not_kept(road):
    client, api, sees = road
    from core import hazards as hz
    sees[0] = CLEAR
    before = set(api.Path("data").rglob("*"))
    assert _look(client, ROAD)["state"] == "clear"
    assert hz.list_hazards() == []
    assert {p for p in set(api.Path("data").rglob("*")) - before if p.suffix.lower() in (".jpg", ".jpeg", ".png")} == set()


def test_an_unsure_look_is_not_reported(road):
    client, api, sees = road
    from core import hazards as hz
    sees[0] = {**ROCKS, "confidence": 0.3}
    _look(client, ROAD)
    assert hz.list_hazards() == []


def test_one_rockfall_is_one_card_however_many_photos(road):
    client, api, _ = road
    from core import hazards as hz
    first = _look(client, ROAD)
    assert first["state"] == "reported"
    same_phone = _look(client, (ROAD[0] + 0.0001, ROAD[1]))
    other_phone = _look(client, (ROAD[0], ROAD[1] + 0.0002), device="phone-b")
    assert same_phone["id"] == other_phone["id"] == first["id"] and other_phone["state"] == "joined"
    assert len(hz.list_hazards()) == 1
    assert len(hz.get(first["id"])["devices"]) == 2              # the officer sees that two phones saw it


def test_a_hazard_further_down_the_road_is_its_own_card(road):
    client, api, _ = road
    a, b = _look(client, ROAD), _look(client, (ROAD[0] + 0.01, ROAD[1]))      # about 1.1 km apart
    assert a["id"] != b["id"]


def test_drivers_are_warned_only_after_the_officer_confirms(road):
    client, api, _ = road
    hid = _look(client, ROAD)["id"]
    ahead = lambda: client.get("/api/drive/ahead", params={"lat": ROAD[0], "lng": ROAD[1], "lang": "en"}).json()["ahead"]
    assert ahead() == []
    sup = login(client, "4821").json()["token"]
    r = client.post(f"/api/officer/hazards/{hid}/verify", headers=auth(sup), json={"blockage": "one_lane_blocked"})
    assert r.status_code == 200, r.text
    w = ahead()
    assert [x["id"] for x in w] == [hid]
    assert w[0]["what"] == "Rocks on the road ahead." and "Slow down" in w[0]["do"]
    for lang in ("si", "ta"):
        x = client.get("/api/drive/ahead", params={"lat": ROAD[0], "lng": ROAD[1], "lang": lang}).json()["ahead"][0]
        assert x["what"] and x["what"] != w[0]["what"]


def test_no_driver_warning_for_a_dismissed_report(road):
    client, api, _ = road
    hid = _look(client, ROAD)["id"]
    sup = login(client, "4821").json()["token"]
    assert client.post(f"/api/officer/hazards/{hid}/dismiss", headers=auth(sup), json={"reason": "Shadow"}).status_code == 200
    assert client.get("/api/drive/ahead", params={"lat": ROAD[0], "lng": ROAD[1]}).json()["ahead"] == []


def test_a_hazard_behind_the_car_is_not_announced(road):
    client, api, _ = road
    from core import drive
    hid = _look(client, ROAD)["id"]
    sup = login(client, "4821").json()["token"]
    client.post(f"/api/officer/hazards/{hid}/verify", headers=auth(sup), json={"blockage": "one_lane_blocked"})
    south = (ROAD[0] - 0.009, ROAD[1])                          # 1 km south of the rocks
    assert [h["id"] for h in drive.ahead(*south, heading=0)] == [hid]      # driving north, towards them
    assert drive.ahead(*south, heading=180) == []                          # driving away
    assert [h["id"] for h in drive.ahead(*south)] == [hid]                 # direction unknown: warn


def test_drive_mode_keeps_going_when_the_ai_is_busy(road, monkeypatch):
    client, api, _ = road

    def busy(*a, **k):
        raise RuntimeError("quota")
    monkeypatch.setattr(api.DRIVE, "quick_look", busy)
    assert _look(client, ROAD)["state"] == "ai_busy"


def test_a_test_video_is_marked_and_never_sends_a_notification(road, monkeypatch):
    client, api, _ = road
    sent = []
    monkeypatch.setattr(api.PUSH, "is_on", lambda: True)
    monkeypatch.setattr(api.PUSH, "send", lambda *a, **k: sent.append(a))
    hid = _look(client, ROAD, test="true")["id"]
    sup = login(client, "4821").json()["token"]
    client.post(f"/api/officer/hazards/{hid}/verify", headers=auth(sup), json={"blockage": "one_lane_blocked"})
    assert client.get("/api/drive/ahead", params={"lat": ROAD[0], "lng": ROAD[1]}).json()["ahead"][0]["test"] is True
    assert next(h for h in client.get("/api/hazards_public").json() if h["id"] == hid)["test"] is True
    time.sleep(0.3)
    assert sent == []


def test_the_officer_is_told_when_the_stronger_check_disagrees(road, monkeypatch):
    client, api, _ = road
    from core import ai, hazards as hz
    monkeypatch.setattr(ai, "check_road_hazard", lambda b, m="image/jpeg": {**CLEAR, "blockage": "passable_with_caution"})
    hid = _look(client, ROAD)["id"]
    _until(lambda: (hz.get(hid) or {}).get("doubt"))
    sup = login(client, "4821").json()["token"]
    assert client.get(f"/api/officer/hazard/{hid}", headers=auth(sup)).json()["checks"]["doubt"] is True


def test_a_road_photo_copied_from_the_web_is_shown_to_the_officer(road, monkeypatch):
    client, api, _ = road
    from core import hazards as hz
    asked = []
    monkeypatch.setattr(api.T, "VISION_ON", True)
    monkeypatch.setattr(api.T, "web_check", lambda image: asked.append(1) or {"full": 2, "partial": 1, "pages": [], "found": True})
    sent = client.post("/api/road", files={"photo": ("r.jpg", JPEG, "image/jpeg")}, headers={"X-Device": "web-photo-phone"},
                       data={"lat": "6.95", "lng": "80.79", "lang": "en"}).json()
    assert "hazard_id" in sent, sent
    hid = sent["hazard_id"]
    _until(lambda: (hz.get(hid) or {}).get("web_check") and (hz.get(hid) or {}).get("evidence"), timeout=25)
    sup = login(client, "4821").json()["token"]
    checks = client.get(f"/api/officer/hazard/{hid}", headers=auth(sup)).json()["checks"]
    assert checks["web_found"] == 3 and checks["web_checked"] is True
    drive = _look(client, ROAD)["id"]                             # Drive Mode took this photo itself: not looked up
    _until(lambda: (hz.get(drive) or {}).get("evidence"), timeout=25)
    assert len(asked) == 1


def test_a_web_photo_that_joins_a_report_is_not_a_second_witness(road, monkeypatch):
    """It joins the report 20 m away as before, but its photo is looked up too and that phone is not counted."""
    client, api, _ = road
    from core import hazards as hz
    found = [False]
    monkeypatch.setattr(api.T, "VISION_ON", True)
    monkeypatch.setattr(api.T, "web_check", lambda image: {"full": int(found[0]), "partial": 0, "pages": [], "found": found[0]})
    def send(phone, lat):
        r = client.post("/api/road", files={"photo": ("r.jpg", JPEG, "image/jpeg")}, headers={"X-Device": phone},
                        data={"lat": str(lat), "lng": "80.7600", "lang": "en"}).json()
        _until(lambda: (hz.get(r["hazard_id"]) or {}).get("web_check") is not None, timeout=25)
        return r["hazard_id"]
    sup = login(client, "4821").json()["token"]
    checks = lambda: client.get(f"/api/officer/hazard/{lead}", headers=auth(sup)).json()["checks"]
    lead = send("join-phone-1", 6.9300)
    send("join-phone-2", 6.9301)
    assert checks()["phones"] == 2 and checks()["joined_web"] == 0          # an own photo: a real second witness
    found[0] = True
    copy = send("join-phone-3", 6.9302)
    _until(lambda: checks()["joined_web"] == 1)
    assert hz.get(copy)["merged_into"] == lead and checks()["phones"] == 2 and checks()["web_found"] == 0


def test_an_officers_alert_never_looks_like_an_nbri_warning():
    from core.messages import area_alert_message
    for lang in ("en", "si", "ta"):
        last = area_alert_message(lang, "Badulla").rstrip(".").split(". ")[-1]
        assert "NBRI" in last, lang
    assert area_alert_message("en", "Badulla").endswith("not an official NBRI warning.")


# ---------- the officer's screen ----------

def test_the_queue_changes_as_soon_as_a_hazard_arrives(road):
    client, api, _ = road
    sup = login(client, "4821").json()["token"]
    pulse = lambda: client.get("/api/officer/pulse", headers=auth(sup)).json()["v"]
    a = pulse()
    assert pulse() == a                                          # nothing happened: the list is not loaded again
    hid = _look(client, ROAD)["id"]
    assert pulse() != a
    todo = client.get("/api/officer/dashboard", headers=auth(sup), params={"lang": "en"}).json()["todo"]
    mine = next(x for x in todo if x["id"] == hid)
    assert {"kind", "id", "level", "head", "place", "lines"} <= set(mine)
    assert client.get("/api/officer/pulse").status_code == 401


def test_roar_ai_only_counts_known_answers():
    from core import roar
    x = roar._clean({"hazard_type": "alien", "blockage": "?", "confidence": 7})
    assert x["hazard_type"] is None and x["blockage"] is None and x["confidence"] == 1.0
    assert roar.agrees({"hazard_type": "rocks_or_rockfall"}, {"hazard_type": "mud_or_landslide_debris"}) == "yes"
    assert roar.agrees({"hazard_type": "rocks_or_rockfall"}, {"hazard_type": "none"}) == "no"
    assert roar.agrees({"hazard_type": "rocks_or_rockfall"}, None) == ""
    # a model that could not see a road has no opinion: that is not a disagreement
    assert roar.agrees({"hazard_type": "rocks_or_rockfall"}, {"hazard_type": "none", "image_usable": False}) == ""


def test_a_busy_answer_from_vertex_ai_does_not_switch_the_ai_off(monkeypatch):
    from types import SimpleNamespace
    from google.genai import errors
    from core import ai
    asked = []

    def busy_once(model, contents, **k):
        asked.append(model)
        if len(asked) <= 2:
            raise errors.ClientError(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "busy"}})
        return SimpleNamespace(text="{}")
    monkeypatch.setattr(ai, "USE_VERTEX", True)
    monkeypatch.setattr(ai, "API_KEYS", [])
    monkeypatch.setattr(ai, "_key_rest_until", {})
    monkeypatch.setattr(ai, "_active_model", ai.MODEL)
    monkeypatch.setattr(ai, "client", SimpleNamespace(models=SimpleNamespace(generate_content=busy_once)))
    monkeypatch.setattr(ai.time, "sleep", lambda s: None)
    assert not ai._key_problem(errors.ClientError(429, {"error": {"status": "RESOURCE_EXHAUSTED"}}))
    assert ai._call_gemini_models(["x"]).text == "{}"
    assert len(set(asked)) == 2                                     # the busy model was retried, then the next one answered


def test_paid_ai_stops_at_the_daily_limit(monkeypatch, tmp_path):
    import pytest
    from core import ai, drive
    monkeypatch.setattr(ai, "USE_VERTEX", True)
    monkeypatch.setattr(ai, "DAY_LIMIT_USD", 0.004)          # Drive Mode may use half of it: 3 photos
    monkeypatch.setattr(ai, "SPENT_FILE", tmp_path / "ai_spend.json")      # never the real count on this computer
    monkeypatch.setattr(ai, "spent", {"day": "", "usd": 0.0, "saved": 0.0})
    for _ in range(3):
        ai.spend("quick")
    with pytest.raises(ai.KeysResting):
        ai.spend("quick")
    monkeypatch.setattr(ai, "client", None)                  # the limit must stop the photo before Google is asked
    with pytest.raises(ai.KeysResting):
        drive.quick_look(b"x")
    ai.spent["day"] = "2020-01-01"                           # a new day starts at 0 again
    ai.spend("quick")
    monkeypatch.setattr(ai, "USE_VERTEX", False)
    for _ in range(9):
        ai.spend("check")                                    # the free key is not counted
    assert ai.spent["usd"] < 0.001


def test_a_busy_road_day_leaves_ai_money_for_residents_photos(app, monkeypatch, tmp_path, capsys):
    import pytest
    from core import ai, drive
    from test_security import auth, login
    client, _ = app
    monkeypatch.setattr(ai, "USE_VERTEX", True)
    monkeypatch.setattr(ai, "DAY_LIMIT_USD", 1.0)
    monkeypatch.setattr(ai, "SPENT_FILE", tmp_path / "ai_spend.json")
    monkeypatch.setattr(ai, "spent", {"day": "", "usd": 0.0, "saved": 0.0})

    def until_stop(kind):
        n = 0
        with pytest.raises(ai.BudgetStop):
            while True:
                ai.spend(kind)
                n += 1
        return n
    see = lambda: client.get("/api/officer/dashboard", headers=auth(login(client, "4821").json()["token"])).json()["ai_budget"]
    assert until_stop("quick") == 833 and round(ai.spent["usd"], 2) == 0.5          # Drive Mode: half, then it stops
    assert see() == {"usd": 0.5, "limit": 1.0, "pct": 50, "drive": False, "chat": True, "photos": True}
    monkeypatch.setattr(drive, "QUICK_MODELS", ["any"])
    assert _look(client, (6.89, 80.59), device="phone-budget")["state"] == "ai_rest"   # the phone then sends no photos for 5 minutes
    until_stop("chat"), until_stop("other"), until_stop("voice"), until_stop("agent")
    assert ai.spent["usd"] <= 0.8 and "AI BUDGET" not in capsys.readouterr().err
    assert until_stop("check") >= 33                                                # the last 20% is for residents' photos only
    assert "AI BUDGET: 80%" in capsys.readouterr().err
    last = see()
    assert last["photos"] is False and last["pct"] == 100
    monkeypatch.setattr(ai, "USE_VERTEX", False)
    assert ai.budget() == {}                                                        # free keys: nothing to limit


def test_the_daily_limit_survives_a_restart(monkeypatch, tmp_path):
    import pytest
    from core import ai
    monkeypatch.setattr(ai, "USE_VERTEX", True)
    monkeypatch.setattr(ai, "DAY_LIMIT_USD", 0.1)
    monkeypatch.setattr(ai, "SPENT_FILE", tmp_path / "ai_spend.json")
    fresh = lambda: monkeypatch.setattr(ai, "spent", {"day": "", "usd": 0.0, "saved": 0.0})
    fresh()
    for _ in range(9):
        ai.spend("check")                                    # $0.054, so it is saved once
    fresh()                                                  # the server slept and woke up
    ai.spend("check")
    assert ai.spent["usd"] == pytest.approx(0.06)
    for _ in range(6):
        ai.spend("check")
    with pytest.raises(ai.KeysResting):
        ai.spend("check")
    ai.SPENT_FILE.write_text("broken", encoding="utf-8")     # a damaged file must not stop the app
    fresh()
    ai.spend("check")


def test_a_slow_first_model_does_not_hold_up_the_driver(monkeypatch):
    import time
    from types import SimpleNamespace as N
    from core import ai, drive
    monkeypatch.setattr(ai, "USE_VERTEX", False)
    monkeypatch.setattr(drive, "QUICK_MODELS", ["slow", "fast"])
    monkeypatch.setattr(drive, "SLOW_S", 0.1)
    asked = []

    def answer(model, **k):
        asked.append(model)
        time.sleep(2 if model == "slow" else 0)
        return N(text='{"image_usable": true, "hazard_type": "none", "confidence": 0.9}')
    monkeypatch.setattr(ai, "client", N(models=N(generate_content=answer)))
    t = time.time()
    assert drive.quick_look(b"x")["model"] == "fast" and time.time() - t < 1
    monkeypatch.setattr(drive, "QUICK_MODELS", ["fast", "slow"])
    asked.clear()
    assert drive.quick_look(b"x")["model"] == "fast" and asked == ["fast"]      # a quick answer costs one call only


def test_the_chat_never_repeats_a_report_nobody_has_checked(monkeypatch):
    from core import alerts, assistant, rainfall, storage
    rep = {"id": "r-1", "lat": 7.0, "lng": 80.7, "level": "red", "status": "new", "gn_alert_id": "a-1", "taken_at": "2027-01-02T10:00"}
    monkeypatch.setattr(storage, "load_reports", lambda: [rep])
    monkeypatch.setattr(rainfall, "get_rainfall", lambda *a: {})
    said = {}
    for state in ("awaiting_gn", "confirmed", "dismissed"):
        monkeypatch.setattr(alerts, "list_alerts", lambda *a, s=state: [{"id": "a-1", "status": s}])
        area = next(f for f in assistant._resident_tools({"lat": 7.0, "lng": 80.7, "gn": {}}) if f.__name__ == "area_status")()
        said[state] = (bool(area["latest_checked_report_within_1km"]), area["reports_waiting_for_the_officer_within_1km"])
    assert said == {"awaiting_gn": (False, 1), "confirmed": (True, 0), "dismissed": (False, 0)}


def test_a_slow_chat_answer_does_not_stop_the_server(app, monkeypatch):
    """The answer runs in its own thread, each question is limited per phone, and the limit still gives the 117 answer."""
    import threading
    client, api = app
    from core import assistant, trust
    main, used = threading.get_ident(), []

    def answer(*a, **k):
        import asyncio
        asyncio.run(asyncio.sleep(0))                 # ADK needs this; it fails when the server's own loop is running here
        used.append(threading.get_ident())
        return "ok"
    monkeypatch.setattr(assistant, "ask", answer)
    monkeypatch.setattr(api, "CHAT_LIMIT", 2)
    trust._hits.clear()
    got = [client.post("/api/chat", json={"role": "resident", "lang": "en", "question": "hi"}, headers={"X-Device": "chat-phone"}).json()["answer"] for _ in range(3)]
    assert got[:2] == ["ok", "ok"] and "117" in got[2] and len(used) == 2


def test_words_are_sent_compressed():
    from fastapi.testclient import TestClient
    import api
    r = TestClient(api.app).get("/api/labels?lang=ta", headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("content-encoding") == "gzip" and r.json()["lg_title"]


def test_an_empty_answer_is_asked_once_more(monkeypatch):
    from types import SimpleNamespace as N
    from core import ai
    answers = [N(text=None), N(text='{"hazard_type": "none"}')]
    monkeypatch.setattr(ai, "client", N(models=N(generate_content=lambda **k: answers.pop(0))))
    assert "hazard_type" in ai._call_gemini_models(["x"]).text and not answers
    only_a_tool_call = [N(text=None, function_calls=["nearest_centre"]), N(text="not reached")]
    monkeypatch.setattr(ai, "client", N(models=N(generate_content=lambda **k: only_a_tool_call.pop(0))))
    assert ai._call_gemini_models(["x"]).function_calls and len(only_a_tool_call) == 1


def test_a_voice_is_made_without_the_style_note_when_google_refuses_it(monkeypatch):
    from types import SimpleNamespace as N
    from core import ai, voice
    sent = []

    def speak(model, contents, config):
        sent.append(contents[0]["parts"][0])
        if "speech_metadata" in sent[-1]:
            raise RuntimeError('400 INVALID_ARGUMENT. Unknown name "speechMetadata" at contents[0].parts[0]: Cannot find field.')
        return N(candidates=[N(content=N(parts=[N(inline_data=N(data=b"RIFFsound"))]))])
    monkeypatch.setattr(ai, "client", N(models=N(generate_content=speak)))
    assert voice.real_speak("Rocks on the road ahead.") == b"RIFFsound" and len(sent) == 2


def test_nbri_saying_no_warning_is_an_answer_but_an_old_copy_is_not(monkeypatch):
    from core import evidence, nbro_feed
    monkeypatch.setattr(nbro_feed, "load_bulletin", lambda *a: None)
    for notice, want in (({"no_warning": True, "_at": time.time()}, {"known": True, "level": 0}),
                         ({"no_warning": True, "_at": time.time() - 7 * 3600}, {"known": False}),
                         ({"no_warning": False, "_at": time.time()}, {"known": False}), ({}, {"known": False})):
        monkeypatch.setattr(nbro_feed, "latest_notice", lambda n=notice: n)
        assert evidence.nbri("Kandy", "Gangawata Korale") == want


def test_both_ais_get_the_same_rule_about_old_cracks_and_potholes(monkeypatch):
    from core import ai, drive, roar
    sent = {}

    class R:
        def raise_for_status(self): pass
        def json(self): return {"choices": [{"message": {"content": '{"hazard_type": "none", "blockage": "not_blocked", "confidence": 0.9}'}}]}
    monkeypatch.setenv("ROAR_API_KEY", "test-key")
    monkeypatch.setenv("ROAR_BASE_URL", "http://roar.test/v1")
    monkeypatch.setattr(roar.requests, "post", lambda url, **k: sent.update(k["json"]) or R())
    assert roar.second_opinion(b"x")["hazard_type"] == "none"
    assert ai.NOT_HAZARDS in sent["messages"][0]["content"][0]["text"] and ai.NOT_HAZARDS in drive.QUICK_PROMPT


# ---------- one-time sign-in ----------

def _signup(client, name, nic, phone, code=None, **extra):
    code = code or client.post("/api/signup/code", json={"name": name, "nic": nic, "phone": phone}).json().get("code")
    return client.post("/api/signup", json={"name": name, "nic": nic, "phone": phone, "code": code, "agree": True, **extra})


def test_signing_in_needs_only_name_nic_phone_and_consent(app):
    client, _ = app
    nic, phone = "199912345001", "0770000101"
    r = _signup(client, "Test Person", nic, phone)
    assert r.status_code == 200 and r.json()["token"]
    assert nic not in r.text                                     # the full NIC never goes back to the phone
    assert client.get("/api/me", headers=auth(r.json()["token"])).status_code == 200
    assert _signup(client, "Test Person", nic, phone, agree=False).status_code == 400
    assert _signup(client, "Test Person", nic, phone, code="000000x").status_code == 400


def test_knowing_someones_nic_does_not_open_their_account(app):
    client, _ = app
    nic = "199912345002"
    assert _signup(client, "Owner", nic, "0770000102").status_code == 200
    r = _signup(client, "Someone else", nic, "0770000199")
    assert r.status_code == 400 and "bad_nic_phone" in r.text and "token" not in r.json()


# ---------- report tracker ----------

def test_the_tracker_follows_a_road_report_from_the_phone_that_sent_it(road):
    client, api, _ = road
    dev = "phone-" + uuid.uuid4().hex
    hid = _look(client, ROAD, device=dev)["id"]
    mine = lambda d=dev: client.get("/api/my_track", headers={"X-Device": d}).json()
    step = lambda: next(x for x in mine() if x["id"] == hid)["track"]
    start = step()
    assert mine("other-" + uuid.uuid4().hex) == [] and client.get("/api/my_track").json() == []     # only this phone sees it
    sup = login(client, "4821").json()["token"]
    seen = [start["step"]]
    for act, body in (("verify", {"blockage": "one_lane_blocked"}), ("clearing", {"team": "RDA team, Hatton"}), ("cleared", {})):
        r = client.post(f"/api/officer/hazards/{hid}/{act}", headers=auth(sup), json=body)
        assert r.status_code == 200, r.text
        seen.append(step()["step"])
    assert len(set(map(str, seen))) == 4, seen                   # Submitted, Assigned, Dispatched, Resolved


# ---------- the read-only hazard service ----------

def test_the_hazard_service_shares_no_personal_details(road):
    client, api, _ = road
    from mcp_server import tools
    hid = _look(client, ROAD)["id"]
    sup = login(client, "4821").json()["token"]
    client.post(f"/api/officer/hazards/{hid}/verify", headers=auth(sup), json={"blockage": "one_lane_blocked"})
    test_run = _look(client, (ROAD[0] + 0.02, ROAD[1]), test="true")["id"]
    client.post(f"/api/officer/hazards/{test_run}/verify", headers=auth(sup), json={"blockage": "one_lane_blocked"})
    waiting = _look(client, (ROAD[0] + 0.04, ROAD[1]))["id"]
    out = tools.confirmed_hazards(ROAD[0], ROAD[1], 50, fetch=lambda lang: client.get("/api/hazards_public", params={"lang": lang}).json())
    ids = [h["id"] for h in out["hazards"]]
    assert ids == [hid] and test_run not in ids and waiting not in ids
    assert set(out["hazards"][0]) == set(tools.FIELDS) | {"distance_km"}
    assert "not mean" in out["note"] and "117" in out["note"]    # an empty list must never read as "safe"
    far = tools.confirmed_hazards(9.66, 80.02, 5, fetch=lambda lang: client.get("/api/hazards_public").json())
    assert far["hazards"] == [] and far["note"] == out["note"]


def test_the_hazard_service_refuses_bad_input():
    from mcp_server import tools
    for bad in ((99, 80, 10), (6.9, 200, 10), (6.9, 80.7, 0), (6.9, 80.7, 900)):
        with pytest.raises(ValueError):
            tools.confirmed_hazards(*bad, fetch=lambda lang: [])
    with pytest.raises(ValueError):
        tools.confirmed_hazards(6.9, 80.7, 10, lang="fr", fetch=lambda lang: [])


# ---------- the road photo test ----------

def test_the_road_photo_report_lists_every_mistake():
    from eval import run_road as R
    rows = [R.judge({"photo": "a.jpg", "expect": "rocks_or_rockfall", "source": "real"}, dict(ROCKS)),
            R.judge({"photo": "b.jpg", "expect": "fallen_tree", "source": "real"}, dict(CLEAR)),
            R.judge({"photo": "c.jpg", "expect": "none", "source": "real"}, dict(ROCKS)),
            R.judge({"photo": "d.jpg", "expect": "none", "source": "real"}, dict(CLEAR))]
    assert [r["result"] for r in rows] == ["caught", "missed", "false alarm", "correct, no hazard"]
    text = R.report({"Gemini quick look": rows})
    assert "b.jpg" in text and "c.jpg" in text and "1 of 2" in text
