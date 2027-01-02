"""Round 2 changes (17 Dec 2026): nearby safety centres only, the pin's address as a note, "someone is
missing" goes only to the GN officer, the rain watch list, fixed assistant answers, and a private key status."""
from conftest import ACCOUNTS
from test_security import COLOMBO, HATTON, auth, login, resident, send_report


def test_only_safety_centres_within_15_km_are_offered(app):
    client, api = app
    far = client.get("/api/shelters", params={"lat": COLOMBO[0], "lng": COLOMBO[1]}).json()
    assert far == []                                              # the nearest demo centre is ~80 km away
    near = client.get("/api/shelters", params={"lat": HATTON[0], "lng": HATTON[1]}).json()
    assert near and all(s["km"] <= 15 for s in near)
    assert api.centres_near(*COLOMBO) == []
    assert api.centres_near(*HATTON) == []                        # only examples there: never offered for a real warning


def test_an_example_centre_is_shown_but_never_used_in_a_warning(app):
    from core.alerts import raise_sos
    client, api = app
    sup = login(client, "4821").json()["token"]
    near = {"lat": HATTON[0], "lng": HATTON[1]}
    assert all(s["demo"] for s in client.get("/api/shelters", params=near).json())
    a = raise_sos({"id": "r-demo1", "spot_id": "HAT-01", "gn": "Hatton South", "place": "Hatton"})
    url = f"/api/officer/alerts/{a['id']}/confirm"
    r = client.post(url, headers=auth(sup), json={"safe_place": " hatton highlands COLLEGE hall "})
    assert r.status_code == 400 and r.json()["error"] == "demo_shelter"
    mine = client.post("/api/officer/shelters", headers=auth(sup), json={"name": "Test hall A", "capacity": 50, **near}).json()
    assert api.centres_near(*HATTON) == ["Test hall A"]
    shown = client.get("/api/shelters", params=near).json()       # a real centre: the examples near it disappear
    assert [s["name"] for s in shown] == ["Test hall A"] and "verified_by" not in shown[0]
    assert client.post(url, headers=auth(sup), json={"safe_place": "Test hall A"}).status_code == 200
    client.post(f"/api/officer/shelters/{mine['id']}/closed", headers=auth(sup))


def test_an_officer_changes_centres_only_in_their_own_ds_division(app):
    client, _ = app
    sup, hat = login(client, "4821").json()["token"], login(client, "7391", "gn-hatton").json()["token"]
    add = lambda tok, at, name: client.post("/api/officer/shelters", headers=auth(tok), json={"name": name, "lat": at[0], "lng": at[1]})
    r = add(hat, COLOMBO, "Far hall")
    assert r.status_code == 403 and r.json()["error"] == "not_your_area"
    own, far = add(hat, HATTON, "Own hall").json(), add(sup, COLOMBO, "Far hall").json()
    url = "/api/officer/shelters/{}/{}".format
    assert client.post(url(far["id"], "closed"), headers=auth(hat)).status_code == 403
    assert client.post(url(own["id"], "closed"), headers=auth(hat)).status_code == 200
    assert client.post(url(own["id"], "nonsense"), headers=auth(hat)).status_code == 404      # used to close the centre
    assert client.post(url("s-nobody", "open"), headers=auth(sup)).status_code == 404
    rows = {s["id"]: s for s in client.get("/api/officer/shelters", headers=auth(hat)).json()}
    assert rows[own["id"]]["mine"] and not rows[far["id"]]["mine"] and rows[own["id"]]["open"] is False
    assert all(s["mine"] for s in client.get("/api/officer/shelters", headers=auth(sup)).json())
    client.post(url(far["id"], "closed"), headers=auth(sup))


def test_residents_see_when_a_centre_was_last_checked(app):
    from datetime import datetime, timedelta
    from core import incidents as INC
    client, _ = app
    sup = login(client, "4821").json()["token"]
    near = {"lat": HATTON[0], "lng": HATTON[1]}
    s = client.post("/api/officer/shelters", headers=auth(sup), json={"name": "Clock hall", **near}).json()
    seen = lambda: next(x for x in client.get("/api/shelters", params=near).json() if x["id"] == s["id"])
    assert seen()["checked_h"] == 0 and not seen()["check_old"]

    def last_checked(hours):
        items = INC.list_shelters()
        row = next(x for x in items if x["id"] == s["id"])
        row["checked_at"] = (datetime.now() - timedelta(hours=hours, minutes=5)).isoformat(timespec="seconds")
        INC._save(INC.SHELTER_FILE, items)
    last_checked(3)
    assert seen()["checked_h"] == 3 and not seen()["check_old"]
    last_checked(13)
    assert seen()["check_old"]                                                   # still shown, with a warning
    assert client.post(f"/api/officer/shelters/{s['id']}/checked", headers=auth(sup)).status_code == 200
    row = next(x for x in INC.list_shelters() if x["id"] == s["id"])
    assert row["open"] and row["checked_by"] == ACCOUNTS["gn-demo-1"]["name"] and not seen()["check_old"]
    assert INC.check_is_old({"verified": True}) and INC.checked_hours({}) is None   # an old record without any time
    client.post(f"/api/officer/shelters/{s['id']}/closed", headers=auth(sup))


def test_the_typed_address_is_kept_but_the_gn_still_comes_from_the_pin(app):
    client, api = app
    tok = resident(client)
    from core.storage import load_reports
    import uuid
    from test_security import JPEG, wait_job
    r = client.post("/api/report", headers=auth(tok), files={"photo": ("c.jpg", JPEG, "image/jpeg")},
                    data={"lat": str(HATTON[0]), "lng": str(HATTON[1]), "lang": "en", "client_ref": uuid.uuid4().hex,
                          "address": "  Near the   temple, Colombo 7  "}).json()
    wait_job(client, r["job"])
    rep = next(x for x in load_reports() if x["id"] == r["report_id"])
    assert rep["address_note"] == "Near the temple, Colombo 7"
    assert rep["gn"] == "Hatton South"                           # the typed "Colombo" changes nothing


def test_someone_missing_goes_to_the_top_of_that_gn_only(app):
    client, _ = app
    tok = resident(client)
    a = client.post("/api/assist", headers=auth(tok), json={"type": "missing", "people": 2, "note": "last seen 3 pm",
                                                             "lat": HATTON[0], "lng": HATTON[1]}).json()
    hat = login(client, "7391", "gn-hatton").json()["token"]
    board = client.get("/api/officer/board", headers=auth(hat)).json()
    cards = board if isinstance(board, list) else board.get("cards") or board.get("items") or []
    me = next((c for c in cards if c["id"] == a["id"]), None)
    assert me and me["level"] == "red"
    assert all(c["level"] == "red" for c in cards[:cards.index(me)])   # nothing less urgent above it
    other = client.post("/api/officer/login", json={"pin": "7391"}).json()["token"]
    assert other                                                  # (same officer; area scoping is tested elsewhere)
    assert "last seen" not in client.get("/api/shelters").text     # never in a public list


def test_rain_watch_list_uses_nbro_lines_and_puts_open_reports_first(app, monkeypatch):
    client, api = app
    rows = [{"ds": "Norwood", "district": "Nuwara Eliya", "lat": 6.9, "lng": 80.6, "rain_24h": 10, "forecast_24h": 120},
            {"ds": "Badulla", "district": "Badulla", "lat": 7.0, "lng": 81.0, "rain_24h": 5, "forecast_24h": 160},
            {"ds": "Kandy Four Gravets", "district": "Kandy", "lat": 7.3, "lng": 80.6, "rain_24h": 5, "forecast_24h": 80},
            {"ds": "Colombo", "district": "Colombo", "lat": 6.9, "lng": 79.9, "rain_24h": 0, "forecast_24h": 20}]
    monkeypatch.setattr(api, "_rain", lambda mode: rows)
    sup = login(client, "4821").json()["token"]
    j = client.get("/api/officer/rain_divisions", headers=auth(sup)).json()
    assert [(x["ds_en"], x["level"]) for x in j["rows"]] == [("Badulla", 3), ("Norwood", 2), ("Kandy Four Gravets", 1)]
    hat = login(client, "7391", "gn-hatton").json()["token"]
    j = client.get("/api/officer/rain_divisions", headers=auth(hat)).json()
    assert j["mine"] and j["mine"]["ds_en"] == "Norwood"
    assert all(x["district_en"] == "Nuwara Eliya" for x in j["rows"])
    assert client.get("/api/officer/rain_divisions").status_code == 401


def test_suggested_questions_still_get_an_answer_when_gemini_is_down(app):
    from core.assistant import fixed_answer
    ctx = {"lat": HATTON[0], "lng": HATTON[1], "gn": {"gn": "Hatton South", "ds": "Ambagamuwa Korale", "district": "Nuwara Eliya"}}
    for key in ("R1", "R3", "R5", "R6", "R7", "R8", "R9", "R10"):
        for lang in ("en", "si", "ta"):
            text = fixed_answer("resident", key, lang, ctx)
            assert text and "is safe" not in text.lower() and "are safe" not in text.lower(), (key, lang)
    assert "117" in fixed_answer("resident", "R10", "en", ctx)
    assert fixed_answer("officer", "G1", "en", {})


def test_whether_the_ai_key_is_resting_is_not_public(app):
    client, _ = app
    assert "gemini_keys" not in client.get("/api/health").json()
    sup = login(client, "4821").json()["token"]
    assert "gemini_keys" in client.get("/api/health", headers=auth(sup)).json()


def test_the_last_real_dmc_report_stays_for_a_week_when_gemini_finds_nothing_new(app, monkeypatch, tmp_path):
    import datetime as dt
    import core.incidents as INC
    from core import ai
    monkeypatch.setattr(INC, "DATA", tmp_path)
    monkeypatch.setattr(INC, "_load", lambda name: {"at": 0, "item": None, "last_good": {
        "event": "Cyclone Kaani", "as_of": (dt.date.today() - dt.timedelta(days=4)).isoformat(), "people_affected": 90410}})
    def down(*a, **k):
        raise RuntimeError("quota")
    monkeypatch.setattr(ai, "_call_gemini", down)
    assert INC.situation(fresh=True)["event"] == "Cyclone Kaani"            # 4 days old: still shown, with its date
    monkeypatch.setattr(INC, "_load", lambda name: {"at": 0, "item": None, "last_good": {
        "event": "Old storm", "as_of": (dt.date.today() - dt.timedelta(days=9)).isoformat()}})
    assert INC._situation_live(fresh=True) is None                           # 9 days old: not shown


def test_the_situation_card_is_the_same_in_demo_and_live_mode(app, monkeypatch, tmp_path):
    import datetime as dt
    import core.incidents as INC
    from core import ai
    monkeypatch.setattr(INC, "DATA", tmp_path)
    monkeypatch.setattr(INC, "_load", lambda name: {})
    monkeypatch.setattr(ai, "_call_gemini", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("quota")))
    checked = {**INC.CHECKED_SITUATION, "as_of": (dt.date.today() - dt.timedelta(days=5)).isoformat()}
    monkeypatch.setattr(INC, "CHECKED_SITUATION", checked)
    live, demo = INC.situation(fresh=True), INC.situation(fresh=True, demo=True)
    assert live == demo and live["people_affected"] == 90410 and live["source_url"].startswith("https://")
    assert not live["demo"]                                                  # a real report, never labelled demo
    monkeypatch.setattr(INC, "CHECKED_SITUATION", {**checked, "as_of": (dt.date.today() - dt.timedelta(days=9)).isoformat()})
    assert INC.situation(fresh=True) is None                                 # too old: the card goes away


def test_demo_mode_keeps_the_real_official_warnings(app, monkeypatch):
    from core import official_warnings as OW
    real = {"hazard": "strong_wind", "level": "yellow", "title": "Sea area bulletin", "summary": "s",
            "issuer": "Department of Meteorology", "areas": {}, "source_url": "https://www.meteo.gov.lk", "id": "w-real", "demo": False}
    monkeypatch.setattr(OW, "_load", lambda: {"at": 9e18, "items": [real], "source": "met"})
    items = OW.current(demo=True)["items"]
    assert items[0]["id"] == "w-real" and not items[0]["demo"]               # today's real warning stays first
    assert len(items) > 1 and all(it["demo"] for it in items[1:])            # the samples are added, labelled demo


def test_the_demo_switch_only_swaps_the_rain_that_fell(app):
    client, _ = app
    q = {"lat": 6.89, "lng": 79.86, "lang": "en"}
    live = client.get("/api/conditions", params=q).json()["rain"]
    demo = client.get("/api/conditions", params={**q, "demo": "true"}).json()["rain"]
    assert live["rain_past_24h"] == 12.0 and demo["rain_past_24h"] == 160.0 and demo["rain_mode"] == "ditwah"
    drop = ("rain_past_24h", "rain_mode")
    assert {k: v for k, v in demo.items() if k not in drop} == {k: v for k, v in live.items() if k not in drop}  # forecast, wind: today's


def test_tremor_reports_reach_the_gn_grouped_and_the_gn_decides(app):
    client, _ = app
    tok = resident(client)
    def felt(strength, damage, action="outside"):
        return client.post("/api/assist", headers=auth(tok), json={
            "type": "tremor", "lat": HATTON[0], "lng": HATTON[1],
            "tremor": {"strength": strength, "damage": damage, "action": action}}).json()
    felt("weak", "none"); felt("strong", "cracks"); house = felt("fell", "house")
    odd = felt("huge!", "<script>")                                       # answers are checked against fixed choices
    hat = login(client, "7391", "gn-hatton").json()["token"]
    board = client.get("/api/officer/board", headers=auth(hat)).json()
    g = board["tremors"][0]
    assert g["count"] >= 4 and g["strong"] >= 2 and g["damage"] >= 2 and g["gn"]
    card = next(c for c in board["cards"] if c["id"] == house["id"])
    assert card["level"] == "red"                                         # a damaged house goes to the top
    d = client.get(f"/api/officer/incident/{odd['id']}", headers=auth(hat)).json()
    assert d["tremor"] == {"strength": "weak", "damage": "none", "action": "outside"}
    assert "tremors" not in client.get("/api/shelters").text             # never in a public list


def test_tremor_reports_an_hour_apart_are_separate_events():
    import datetime as dt
    import core.incidents as INC
    t0 = dt.datetime(2026, 12, 16, 19, 29)
    row = lambda i, mins: {"id": f"as-{i}", "assist_type": "tremor", "gn": "Hali-Ela", "ds": "Hali-Ela",
                           "taken_at": (t0 + dt.timedelta(minutes=mins)).isoformat(), "tremor": {"strength": "strong", "damage": "none"}}
    groups = INC.tremor_groups([row(1, 0), row(2, 6), row(3, 200)], now=t0 + dt.timedelta(hours=4))
    assert [g["count"] for g in groups] == [1, 2]                         # newest event first
    assert INC.tremor_groups([row(1, 0)], now=t0 + dt.timedelta(days=2)) == []   # older than a day: gone


def test_gn_notice_form_starts_on_the_officers_own_division(app):
    client, _ = app
    hat = login(client, "7391", "gn-hatton").json()["token"]
    h = client.get("/api/officer/home_area", headers=auth(hat)).json()
    assert h["gn"] == "Hatton South" and h["district"] and h["ds"] and h["province"]
    sup = login(client, "4821").json()["token"]
    assert client.get("/api/officer/home_area", headers=auth(sup)).json() == {}   # supervisor picks by hand
    assert client.get("/api/officer/home_area").status_code == 401


def test_photo_check_is_timed_and_the_officer_summary_comes_after(app):
    import time as _t
    client, _ = app
    from test_security import JPEG, wait_job
    from core.storage import load_reports
    tok = resident(client)
    r = client.post("/api/report", headers=auth(tok), data={"lat": HATTON[0], "lng": HATTON[1], "lang": "en"},
                    files={"photo": ("a.jpg", JPEG, "image/jpeg")}).json()
    res = wait_job(client, r["job"])["result"]
    assert res["checked_in_s"] is not None and res["checked_in_s"] >= 0          # shown to the resident
    for _i in range(50):                                                          # summary written afterwards
        rep = next(x for x in load_reports() if x["id"] == res["id"])
        if not rep.get("summary_pending"):
            break
        _t.sleep(0.1)
    assert not rep.get("summary_pending") and rep["officer_summary"]
    assert {"photo_check", "rain", "total"} <= set(rep["timings"])


def test_low_thinking_falls_back_when_a_model_has_no_thinking_setting(monkeypatch):
    import core.ai as ai
    calls = []
    class R:
        text = '{"ok": true}'
    def fake(parts, config=None, tries=2, kind="other"):
        calls.append(getattr(config, "thinking_config", None))
        if len(calls) == 1 and calls[0] is not None:
            raise RuntimeError("400 thinking_level is not supported for this model")
        return R()
    monkeypatch.setattr(ai, "_call_gemini", fake)
    assert ai._ask(["x"], "p", {"type": "object"}, fast=True) == {"ok": True}
    if calls[0] is not None:                                                      # this SDK knows thinking settings
        assert len(calls) == 2 and calls[1] is None


def test_a_repeat_photo_gets_its_result_before_the_crack_comparison(app, monkeypatch):
    """19 Dec: a slow comparison with the earlier photo (208 s on a busy day) no longer delays the resident."""
    import time as _t
    import core.ai as ai
    client, _ = app
    from test_security import JPEG, wait_job
    from core.storage import load_reports
    tok = resident(client)
    first = client.post("/api/report", headers=auth(tok), data={"lat": HATTON[0], "lng": HATTON[1], "lang": "en"},
                        files={"photo": ("a.jpg", JPEG, "image/jpeg")}).json()
    wait_job(client, first["job"])
    slow = []
    def compare(*a, **k):
        _t.sleep(1.5); slow.append(1)
        return {"same_spot": "yes", "change": "wider", "confidence": 0.8, "evidence": "gap wider"}
    monkeypatch.setattr(ai, "compare_crack", compare)
    t0 = _t.monotonic()
    r = client.post("/api/report", headers=auth(tok), data={"lat": HATTON[0], "lng": HATTON[1], "lang": "en"},
                    files={"photo": ("b.jpg", JPEG, "image/jpeg")}).json()
    res = wait_job(client, r["job"])["result"]
    assert _t.monotonic() - t0 < 1.4 and not slow                                # the resident did not wait
    for _i in range(60):
        rep = next(x for x in load_reports() if x["id"] == res["id"])
        if not rep.get("compare_pending"):
            break
        _t.sleep(0.1)
    assert slow and not rep.get("compare_pending") and rep["crack"]["change"] == "wider"
    assert "crack_compare_after" in rep["timings"]


def test_a_crack_the_ai_thinks_grew_is_near_the_top_of_the_officers_queue(app, tmp_path):
    from core.storage import save_report, update_report
    client, _ = app
    sup = login(client, "4821").json()["token"]
    photo = tmp_path / "p.jpg"
    photo.write_bytes(b"x")
    for rid, at, more in (("r-grow1", "2026-12-28T08:00:00", {}), ("r-grow2", "2026-12-29T08:00:00", {"growth_check": True})):
        save_report({"id": rid, "spot_id": "s-grow", "level": "amber", "reasons": ["x"], "status": "new", "taken_at": at, "photo_path": str(photo),
                     "gn": "Hatton South", "ds": "Norwood", "district": "Nuwara Eliya", "place": "Hatton", "lat": HATTON[0], "lng": HATTON[1], **more})
    todo = client.get("/api/officer/dashboard", headers=auth(sup)).json()["todo"]
    i = next(n for n, x in enumerate(todo) if x["id"] == "r-grow2")
    assert todo[i]["kind"] == "growth" and todo[i]["before_id"] == "r-grow1"
    assert all(x["kind"] == "alert" for x in todo[:i])                                 # only Level 3 and emergencies come first
    r = client.post("/api/officer/reports/r-grow2/review", headers=auth(sup), json={"level": "yellow", "note": "Same width, other angle"})
    assert r.status_code == 200
    todo = client.get("/api/officer/dashboard", headers=auth(sup)).json()["todo"]
    assert not any(x["id"] == "r-grow2" and x["kind"] == "growth" for x in todo)
    update_report("r-grow1", status="closed"), update_report("r-grow2", status="closed")


def test_the_later_comparison_can_raise_the_level_but_never_lower_it(monkeypatch):
    import core.pipeline as P
    import core.ai as ai
    monkeypatch.setattr(P, "last_photo_for_spot", lambda spot, exclude_id=None: (b"old", "2026-12-10T08:00:00"))
    base = {"id": "r-t", "spot_id": "s", "place": "Hatton", "language": "en", "taken_at": "2026-12-19T08:00:00",
            "signs": {"image_usable": True, "signs": [{"type": "ground_crack", "severity": "low", "confidence": 0.9}]},
            "rain": {"rain_24h": 120.0}, "nbro": {"level": 0}, "level_history": [], "timings": {}}
    monkeypatch.setattr(ai, "compare_crack", lambda *a, **k: {"same_spot": "yes", "change": "wider", "confidence": 0.8})
    up = P.finish_crack_compare({**base, "level": "yellow"}, b"new", create_alerts=False)
    assert up["level"] == "amber" and up["level_history"][-1]["from_level"] == "yellow" and not up["compare_pending"]
    assert up["growth_check"]                                                          # the officer compares the photos
    same = P.finish_crack_compare({**base, "level": "amber"}, b"new", create_alerts=False)
    assert "level" not in same and same["growth_check"] and "officer must compare" in " ".join(same["reasons"])
    monkeypatch.setattr(ai, "compare_crack", lambda *a, **k: {"same_spot": "yes", "change": "no_visible_change",
                                                               "confidence": 0.9})
    up = P.finish_crack_compare({**base, "level": "red"}, b"new", create_alerts=False)
    assert "level" not in up and up["crack"]["change"] == "no_visible_change"         # never lowered
    def down(*a, **k): raise RuntimeError("503 overloaded")
    monkeypatch.setattr(ai, "compare_crack", down)
    up = P.finish_crack_compare({**base, "level": "yellow"}, b"new", create_alerts=False)
    assert "level" not in up and up["compare_error"] and not up["compare_pending"]
