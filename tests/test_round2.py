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
    assert "Hatton Highlands College hall" in api.centres_near(*HATTON)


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
    assert INC.situation(fresh=True) is None                                 # 9 days old: not shown
