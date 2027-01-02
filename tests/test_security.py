"""The promises GeoCrack makes in its README, checked on every push:
officer sign-in and GN areas, private photos, saving reports when AI is down, NIC privacy,
officer confirmation before residents are alerted, and the API key never leaving the server."""
import base64
import hashlib
import hmac
import json
import os
import time
import uuid

import pytest

from conftest import ACCOUNTS, FAKE_KEY, wait_job

HATTON = (6.8915, 80.5955)      # Hatton South GN division
COLOMBO = (6.9271, 79.8612)     # a GN division in Colombo
JPEG = (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + b"\x00" * 64 + b"\xff\xd9")


def login(client, pin, officer_id=None, **extra):
    body = {"pin": pin, **extra}
    if officer_id:
        body["officer_id"] = officer_id
    return client.post("/api/officer/login", json=body)


def clear_pins():
    from core import pin_guard
    pin_guard.FILE.unlink(missing_ok=True)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def resident(client):
    return client.post("/api/demo_signin", json={"lang": "en"}).json()["token"]


def send_report(client, token, where):
    r = client.post("/api/report", headers=auth(token),
                    files={"photo": ("crack.jpg", JPEG, "image/jpeg")},
                    data={"lat": str(where[0]), "lng": str(where[1]), "lang": "en", "client_ref": uuid.uuid4().hex})
    assert r.status_code == 200, r.text
    j = r.json()
    wait_job(client, j["job"])
    return j["report_id"]


@pytest.fixture(scope="module")
def setup(app):
    client, api = app
    sup = login(client, "4821").json()["token"]
    hat = login(client, "7391", "gn-hatton").json()["token"]
    res = resident(client)
    return {"client": client, "api": api, "sup": sup, "hat": hat, "res": res,
            "r_hatton": send_report(client, res, HATTON), "r_colombo": send_report(client, res, COLOMBO)}


# ---------- demo sign-in ----------

def test_a_second_judge_does_not_sign_out_the_first(app):
    client, _ = app
    first, second = resident(client), resident(client)
    for token in (first, second):
        assert client.get("/api/me", headers=auth(token)).status_code == 200


def test_a_real_resident_is_still_signed_in_on_one_phone_only(app):
    import core.users as U
    a = U.register("Test Person", "199912345678", "0770000001", "Hatton South")["token"]
    b = U.register("Test Person", "199912345678", "0770000001", "Hatton South")["token"]
    assert a != b and U.user_by_token(a) is None and U.user_by_token(b)


# ---------- the secret key for NIC numbers ----------

def test_a_nic_fingerprint_needs_the_secret_key(app):
    import hashlib
    import core.users as U
    U.register("Key Person", "198812345678", "0770000011", "Hatton South")
    u = next(x for x in U._load() if x["name"] == "Key Person")
    assert u["nic_hash"].startswith("k1:") and "198812345678" not in json.dumps(u)
    guess = hashlib.sha256((U.OLD_SALT + "198812345678").encode()).hexdigest()      # what anyone with the code can work out
    assert guess not in u["nic_hash"]


def test_old_fingerprints_are_locked_with_the_key_and_the_person_is_still_recognised(app):
    import core.users as U
    a = U.register("Old Person", "197712345678", "0770000012", "Hatton South")
    users = U._load()
    next(x for x in users if x["id"] == a["id"])["nic_hash"] = U._old_hash("197712345678")     # as saved before
    U._save(users)
    assert U.protect_old_hashes() == 1 and U.protect_old_hashes() == 0
    assert next(x for x in U._load() if x["id"] == a["id"])["nic_hash"].startswith("k1:")
    assert U.register("Old Person", "197712345678", "0770000012")["id"] == a["id"]


def test_a_server_without_the_key_stops_sign_ups_but_nothing_else(app, monkeypatch):
    client, _ = app
    monkeypatch.setenv("K_SERVICE", "geocrack")
    monkeypatch.setenv("NIC_HASH_KEY", "too-short")
    body = {"name": "New Person", "nic": "196612345678", "phone": "0770000013"}
    r = client.post("/api/signup/code", json=body)
    assert r.status_code == 503 and r.json()["error"] == "signup_off"
    assert client.post("/api/signup", json={**body, "code": "000000"}).status_code in (400, 403, 503)
    assert client.get("/api/meta").json()["signup_on"] is False
    token = resident(client)                                                       # the judges' demo account
    assert client.get("/api/me", headers=auth(token)).status_code == 200
    assert send_report(client, token, HATTON)                                      # and reports still arrive
    monkeypatch.setenv("NIC_HASH_KEY", "k" * 64)
    assert client.get("/api/meta").json()["signup_on"] is True
    assert client.post("/api/signup/code", json=body).status_code == 200


# ---------- officer sign-in ----------

def test_login_is_off_when_no_accounts_are_set(app, monkeypatch):
    client, _ = app
    monkeypatch.setenv("OFFICER_ACCOUNTS", "")
    monkeypatch.setenv("OFFICER_PIN", "")
    r = login(client, "4821")
    assert r.status_code == 503 and r.json()["error"] == "officer_login_off"


def test_wrong_pin_and_unknown_officer_are_refused_the_same_way(app):
    client, api = app
    clear_pins()
    for r in (login(client, "0000"), login(client, "0000", "gn-nobody"), login(client, "4821", "gn-hatton")):
        assert r.status_code == 403 and r.json()["error"] == "wrong_login"
    clear_pins()


def test_the_area_comes_from_the_account_not_the_request(app):
    client, _ = app
    j = login(client, "7391", "gn-hatton", gn="__all__", name="Someone else").json()
    assert j["gn"] == "Hatton South" and j["name"] == ACCOUNTS["gn-hatton"]["name"]
    assert login(client, "4821").json()["gn"] == "__all__"          # the PIN alone also works


def test_a_name_typed_in_the_officer_id_box_still_signs_in_with_the_pin(app):
    """Judges were given only the PIN; typing their own name in the ID box must not lock them out."""
    client, api = app
    clear_pins()
    j = login(client, "4821", "Judge Perera").json()
    assert j["gn"] == "__all__" and j["officer_id"] == "gn-demo-1"
    j = login(client, "7391", "my name").json()
    assert j["gn"] == "Hatton South"                                 # area still from the account
    assert login(client, "4821", "gn-hatton").status_code == 403     # a real ID needs its own PIN


def test_five_wrong_pins_lock_that_account_only(app):
    client, _ = app
    clear_pins()
    for _ in range(5):
        assert login(client, "1111", "gn-hatton").status_code == 403
    r = login(client, "7391", "gn-hatton")                            # not even the right PIN while waiting
    assert r.status_code == 429 and r.json()["error"] == "too_many_tries" and 0 < r.json()["wait_s"] <= 60
    assert login(client, "4821", "gn-demo-1").status_code == 200      # the other officers are not locked out
    assert login(client, "4821").status_code == 200                   # nor is the PIN-alone sign-in
    clear_pins()


def test_the_wait_grows_to_15_minutes_and_never_longer(app):
    from core import pin_guard as PG
    clear_pins()
    now, waits, tries = time.time(), [], 0
    while len(waits) < 5:
        tries += 1
        w = PG.wrong("gn-hatton", now=now)
        if w:
            waits.append(w // 60)
            assert PG.wait_s("gn-hatton", now=now) == w
            now += w + 1
    assert waits == [1, 5, 15, 15, 15] and tries == 5 + 5 + 3 * 3
    assert PG.wait_s("gn-hatton", now=now + 2) == 0
    assert PG.wrong("gn-hatton", now=now + 25 * 3600) == 0            # a day later it starts from the first step again
    clear_pins()


def test_a_remembered_phone_still_gets_in_when_a_stranger_locks_the_account(app):
    client, _ = app
    clear_pins()
    key = login(client, "7391", "gn-hatton").json()["device"]
    for _ in range(5):
        login(client, "0000", "gn-hatton")
    assert login(client, "7391", "gn-hatton").status_code == 429                  # a new phone waits
    assert login(client, "7391", "gn-hatton", device=key).status_code == 200      # the officer's own phone does not
    assert login(client, "7391", "gn-hatton", device="0" * 16 + "." + "0" * 32).status_code == 429   # a made-up key
    for _ in range(5):
        assert login(client, "0000", "gn-hatton", device=key).status_code == 403  # the key never replaces the PIN
    assert login(client, "7391", "gn-hatton", device=key).status_code == 429      # and it has a limit of its own
    clear_pins()


def test_only_a_supervisor_can_see_and_unlock_sign_ins(setup):
    client = setup["client"]
    clear_pins()
    for _ in range(5):
        login(client, "0000", "gn-hatton")
    assert client.get("/api/officer/sign_ins", headers=auth(setup["hat"])).status_code == 403
    assert client.post("/api/officer/sign_ins/gn-hatton/unlock", headers=auth(setup["hat"])).status_code == 403
    d = client.get("/api/officer/sign_ins", headers=auth(setup["sup"])).json()
    row = next(a for a in d["accounts"] if a["officer_id"] == "gn-hatton")
    assert row["wait_s"] > 0 and row["short_pin"] and d["log"][0]["event"] == "locked"
    assert "7391" not in json.dumps(d) and "4821" not in json.dumps(d)            # never a PIN
    assert client.post("/api/officer/sign_ins/gn-hatton/unlock", headers=auth(setup["sup"])).status_code == 200
    assert login(client, "7391", "gn-hatton").status_code == 200
    d = client.get("/api/officer/sign_ins", headers=auth(setup["sup"])).json()
    assert d["log"][0]["event"] == "unlocked" and d["log"][0]["by"] == ACCOUNTS["gn-demo-1"]["name"]
    assert client.post("/api/officer/sign_ins/nobody/unlock", headers=auth(setup["sup"])).status_code == 404
    clear_pins()


def _forged(api, payload):
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    sig = hmac.new(api._secret(), body.encode(), hashlib.sha256).hexdigest()[:32]
    return f"o.{body}.{sig}"


def test_expired_and_stale_officer_sessions_are_refused(setup):
    client, api = setup["client"], setup["api"]
    now = int(time.time())
    expired = _forged(api, {"n": "Hatton South GN", "g": "Hatton South", "a": "gn-hatton", "t": now - 50000, "e": now - 10})
    wrong_area = _forged(api, {"n": "x", "g": "__all__", "a": "gn-hatton", "t": now, "e": now + 3600})
    old_style = _forged(api, {"n": "x", "g": "__all__", "t": now})                     # before accounts existed
    for tok in (expired, wrong_area, old_style, "o.bad.token"):
        assert client.get("/api/officer/all_reports", headers=auth(tok)).status_code == 401


# ---------- GN areas ----------

def test_an_officer_only_sees_their_own_area(setup):
    client = setup["client"]
    ids = lambda tok: json.dumps(client.get("/api/officer/all_reports", headers=auth(tok)).json())
    assert setup["r_hatton"] in ids(setup["hat"]) and setup["r_colombo"] not in ids(setup["hat"])
    assert setup["r_hatton"] in ids(setup["sup"]) and setup["r_colombo"] in ids(setup["sup"])


def test_an_officer_cannot_open_another_areas_report_photo_or_voice(setup):
    client, rid = setup["client"], setup["r_colombo"]
    for url in (f"/api/officer/reports/{rid}", f"/api/photo/report/{rid}"):
        assert client.get(url, headers=auth(setup["hat"])).status_code == 403
        assert client.get(url, headers=auth(setup["sup"])).status_code == 200
    r = client.post(f"/api/officer/reports/{rid}/review", headers=auth(setup["hat"]),
                    json={"level": "green", "note": "not mine"})
    assert r.status_code == 403


def test_photos_need_a_sign_in(setup):
    client = setup["client"]
    assert client.get(f"/api/photo/report/{setup['r_hatton']}").status_code in (401, 403)
    assert client.get(f"/api/photo/report/{setup['r_hatton']}", headers=auth(setup["res"])).status_code == 200


def test_another_resident_cannot_open_my_photo(setup):
    client = setup["client"]
    stranger = client.post("/api/signup/code", json={"name": "T", "nic": "199012345678", "phone": "0711111111"}).json()
    s = client.post("/api/signup", json={"agree": True, "phone": "0711111111", "code": stranger["code"], "name": "Test stranger",
                                          "nic": "199012345678", "gn": "Hatton South", "ds": "Norwood",
                                          "district": "Nuwara Eliya", "lang": "en"}).json()
    assert client.get(f"/api/photo/report/{setup['r_hatton']}", headers=auth(s["token"])).status_code == 403


# ---------- reports and AI ----------

def test_a_report_is_saved_for_manual_review_when_gemini_is_down(app, gemini):
    client, api = app
    gemini.down = True
    rid = send_report(client, resident(client), HATTON)
    r = next(x for x in api.load_reports() if x["id"] == rid)
    assert r["level"] == "amber"
    assert r["assessment_status"] == "AI_UNAVAILABLE" and r["verification_status"] == "PENDING_MANUAL_REVIEW"


def test_only_the_last_4_characters_of_a_nic_are_stored(setup):
    client = setup["client"]
    code = client.post("/api/signup/code", json={"name": "N", "nic": "198765432109", "phone": "0722222222"}).json()["code"]
    client.post("/api/signup", json={"agree": True, "phone": "0722222222", "code": code, "name": "NIC test",
                                     "nic": "198765432109", "gn": "Hatton South", "lang": "en"})
    stored = open(os.path.join("data", "users.json"), encoding="utf-8").read()
    assert "198765432109" not in stored and "2109" in stored


def test_residents_are_not_alerted_until_the_officer_confirms(setup):
    client, api = setup["client"], setup["api"]
    from core.alerts import list_alerts
    alert = next(a for a in list_alerts("awaiting_gn") if setup["r_hatton"] in a.get("report_ids", []))
    assert not alert.get("notifications")                       # red report: GN alerted, residents not yet
    assert client.post(f"/api/officer/alerts/{alert['id']}/confirm", headers=auth(setup["hat"]), json={}).status_code == 200
    confirmed = next(a for a in list_alerts() if a["id"] == alert["id"])
    assert confirmed["status"] == "confirmed" and confirmed["decided_by"] == ACCOUNTS["gn-hatton"]["name"]


def test_the_api_key_never_appears_in_a_response(setup):
    client = setup["client"]
    urls = ["/api/meta?lang=en", "/api/health", f"/api/where?lat={HATTON[0]}&lng={HATTON[1]}&lang=en",
            f"/api/warnings?lat={HATTON[0]}&lng={HATTON[1]}&lang=en", "/api/labels?lang=en"]
    for u in urls:
        assert FAKE_KEY not in client.get(u).text
    for u in ("/api/officer/all_reports", "/api/officer/dashboard?lang=en"):
        assert FAKE_KEY not in client.get(u, headers=auth(setup["sup"])).text
