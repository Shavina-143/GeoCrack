"""Final round (22 Dec 2026): what the judges asked for.

No sign-in for an emergency or a crack report, signals that help the GN spot fake reports
(same photo, photo found on the web, reCAPTCHA, a device's history), reports about one event grouped,
the GN entering a report from a phone call, phone notifications only after the GN confirms,
and Gemini through Vertex AI."""
import io
import time
import uuid

from test_security import COLOMBO, HATTON, JPEG, auth, login, resident
from conftest import wait_job


def _anon_report(client, where=HATTON, device=None, photo=JPEG, **data):
    headers = {"X-Device": device} if device else {}
    return client.post("/api/report", headers=headers, files={"photo": ("c.jpg", photo, "image/jpeg")},
                       data={"lat": str(where[0]), "lng": str(where[1]), "lang": "en",
                             "client_ref": uuid.uuid4().hex, **data})


def _stored(rid):
    from core.storage import load_reports
    return next(x for x in load_reports() if x["id"] == rid)


def _png(color, size=(320, 240), mark=True):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", size, color)
    d = ImageDraw.Draw(im)
    if mark:
        d.rectangle([20, 30, 180, 200], fill=(20, 20, 20))
        d.line([0, 0, size[0], size[1]], fill=(250, 250, 250), width=9)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def test_a_crack_report_needs_no_account_and_keeps_a_call_back_number(app):
    client, _ = app
    r = _anon_report(client, device="phone-A", contact_phone="077 123 4567")
    assert r.status_code == 200, r.text
    wait_job(client, r.json()["job"])
    rep = _stored(r.json()["report_id"])
    assert rep["anonymous"] is True and rep["reported_by"] is None
    assert rep["contact_phone"] == "0771234567"
    assert rep["device"] and "phone-A" not in rep["device"]            # only a salted hash is kept


def test_too_many_reports_from_one_device_get_a_friendly_limit(app, monkeypatch):
    client, api = app
    api.T.reset_limits()
    monkeypatch.setattr(api, "LIMIT_ANON", 2)
    codes = [_anon_report(client, device="flooder").status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert _anon_report(client, device="flooder").json()["error"] == "too_many"
    assert _anon_report(client, device="someone-else").status_code == 200   # other people are not affected
    api.T.reset_limits()


def test_an_emergency_is_never_limited_and_a_repeat_is_joined_to_the_first(app, monkeypatch):
    client, api = app
    monkeypatch.setattr(api, "LIMIT_ANON", 0)                    # even with every limit used up
    send = lambda: client.post("/api/sos", headers={"X-Device": "sos-phone"},
                               data={"lat": str(HATTON[0]), "lng": str(HATTON[1]), "lang": "en"})
    a, b = send(), send()
    assert a.status_code == b.status_code == 200
    assert b.json()["id"] == a.json()["id"] and b.json().get("already_sent")   # the GN is not alerted twice
    other = client.post("/api/sos", headers={"X-Device": "another-phone"},
                        data={"lat": str(HATTON[0]), "lng": str(HATTON[1]), "lang": "en"})
    assert other.json()["id"] != a.json()["id"]


def test_the_same_photo_is_found_again_even_resized():
    from core import trust as T
    from PIL import Image
    first = _png((120, 160, 90))
    im = Image.open(io.BytesIO(first)).resize((160, 120))
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=60)
    smaller = buf.getvalue()
    other = _png((40, 60, 200), mark=False)
    reports = [{"id": "r-old", "taken_at": "2026-12-20T08:00:00", "photo_fp": T.fingerprint(first)}]
    assert T.same_photo(reports, T.fingerprint(first))["id"] == "r-old"       # the same file
    assert T.same_photo(reports, T.fingerprint(smaller))["id"] == "r-old"     # resized and re-saved
    assert T.same_photo(reports, T.fingerprint(other)) is None


def test_a_photo_found_on_the_web_is_shown_to_the_gn(app, monkeypatch):
    client, api = app
    monkeypatch.setattr(api.T, "VISION_ON", True)
    monkeypatch.setattr(api.T, "_vision_post", lambda body: {"responses": [{"webDetection": {
        "fullMatchingImages": [{"url": "https://news.example/landslide.jpg"}],
        "pagesWithMatchingImages": [{"url": "https://news.example/story"}]}}]})
    r = _anon_report(client, device="web-photo", photo=_png((200, 100, 40)))
    rid = r.json()["report_id"]
    wait_job(client, r.json()["job"])
    for _ in range(50):
        if _stored(rid).get("web_check"):
            break
        time.sleep(0.1)
    hat = login(client, "7391", "gn-hatton").json()["token"]
    card = next(c for c in client.get("/api/officer/board", headers=auth(hat)).json()["cards"] if c["id"] == rid)
    assert card["trust"]["web_found"] and card["trust"]["web_pages"] == ["https://news.example/story"]


def test_a_likely_script_is_flagged_but_still_reaches_the_gn(app, monkeypatch):
    client, api = app
    monkeypatch.setattr(api.T, "recaptcha_score", lambda token, action="": 0.1)
    r = _anon_report(client, device="bot-ish", recaptcha="token")
    assert r.status_code == 200                                    # never refused
    hat = login(client, "7391", "gn-hatton").json()["token"]
    card = next(c for c in client.get("/api/officer/board", headers=auth(hat)).json()["cards"]
                if c["id"] == r.json()["report_id"])
    assert card["trust"]["maybe_automated"] and card["trust"]["anonymous"]


def test_reports_about_one_event_are_grouped_and_counted_by_person():
    from core.incidents import area_groups
    def row(i, gn, at, who, level="amber"):
        item = {"id": f"r-{i}", "gn": gn, "taken_at": at, "reported_by": who, "photo_path": "p" if i % 2 else None}
        return item, {"id": item["id"], "kind": "report", "level": level, "stage": "new"}
    rows = [row(1, "Hatton South", "2026-12-22T08:00:00", "u1"),
            row(2, "Hatton South", "2026-12-22T09:30:00", "u2", "red"),
            row(3, "Hatton South", "2026-12-22T10:00:00", "u1"),            # same person again
            row(4, "Hatton South", "2026-12-22T20:00:00", "u3"),            # 10 hours later: a new event
            row(5, "Dickoya", "2026-12-22T09:00:00", "u4")]
    groups = area_groups(rows)
    assert len(groups) == 1
    g = groups[0]
    assert g["count"] == 3 and g["people"] == 2 and g["worst"] == "red" and g["ids"] == ["r-1", "r-2", "r-3"]
    cards = {c["id"]: c for _, c in rows}
    assert cards["r-1"]["group_size"] == 3 and cards["r-1"]["corroborated_by"] == 1
    assert "group_id" not in cards["r-4"] and "group_id" not in cards["r-5"]


def test_reports_far_apart_in_one_division_are_two_events():
    from core.incidents import area_groups
    def row(i, lat, who, **more):
        item = {"id": f"d-{i}", "gn": "Big estate", "taken_at": f"2027-01-02T08:0{i}:00", "reported_by": who, "lat": lat, "lng": 80.6, **more}
        return item, {"id": item["id"], "kind": "report", "level": "amber", "stage": "new"}
    rows = [row(1, 6.9000, "a"), row(2, 6.9050, "b"),                # 560 m apart: one event
            row(3, 6.9300, "c"), row(4, 6.9320, "d"),                # 3.3 km away: another slope
            row(5, None, "e")]                                       # phoned in, no place on the map: joins the first group
    assert sorted(g["ids"] for g in area_groups(rows)) == [["d-1", "d-2", "d-5"], ["d-3", "d-4"]]


def test_the_board_shows_the_group_and_puts_it_first(app):
    client, _ = app
    for d in ("g-phone-1", "g-phone-2"):
        wait_job(client, _anon_report(client, device=d).json()["job"])
    hat = login(client, "7391", "gn-hatton").json()["token"]
    board = client.get("/api/officer/board", headers=auth(hat)).json()
    g = next(g for g in board["groups"] if g["gn"] == "Hatton South")
    assert g["count"] >= 2 and g["people"] >= 2
    members = [c for c in board["cards"] if c.get("group_id") == g["id"]]
    assert len(members) == g["count"] and all(c["corroborated_by"] >= 1 for c in members)


def test_the_gn_enters_a_phone_report_only_in_their_own_division(app):
    client, _ = app
    hat = login(client, "7391", "gn-hatton").json()["token"]
    body = {"type": "sign_seen", "lat": HATTON[0], "lng": HATTON[1], "note": "Caller: new crack behind the temple",
            "caller_name": "Mrs Perera", "caller_phone": "0712345678"}
    r = client.post("/api/officer/enter_report", headers=auth(hat), json=body)
    assert r.status_code == 200, r.text
    card = next(c for c in client.get("/api/officer/board", headers=auth(hat)).json()["cards"] if c["id"] == r.json()["id"])
    assert card["trust"]["entered_by"] and card["trust"]["contact_phone"] == "0712345678"
    away = client.post("/api/officer/enter_report", headers=auth(hat), json={**body, "lat": COLOMBO[0], "lng": COLOMBO[1]})
    assert away.status_code == 403
    assert client.post("/api/officer/enter_report", json=body).status_code == 401      # officers only
    assert client.post("/api/officer/enter_report", headers=auth(hat), json={**body, "note": ""}).status_code == 400


class _FakeMessaging:
    sent = []
    class MulticastMessage:
        def __init__(self, tokens, data, webpush=None):
            self.tokens, self.data = tokens, data
    class WebpushConfig:
        def __init__(self, headers=None):
            self.headers = headers
    class _Res:
        def __init__(self, n):
            self.success_count, self.failure_count = n, 0
            self.responses = [type("R", (), {"success": True, "exception": None})() for _ in range(n)]
    @classmethod
    def send_each_for_multicast(cls, msg):
        cls.sent.append(msg)
        return cls._Res(len(msg.tokens))


def test_phones_are_notified_only_after_the_gn_confirms(app, monkeypatch):
    client, api = app
    monkeypatch.setattr(api.PUSH, "is_on", lambda: True)
    monkeypatch.setattr(api.PUSH, "_messaging", lambda: _FakeMessaging)
    _FakeMessaging.sent = []
    ok = client.post("/api/push/subscribe", json={"token": "tok-hatton", "lat": HATTON[0], "lng": HATTON[1], "lang": "si"})
    assert ok.status_code == 200 and ok.json()["gn"] == "Hatton South"
    client.post("/api/push/subscribe", json={"token": "tok-colombo", "lat": COLOMBO[0], "lng": COLOMBO[1], "lang": "en"})
    sos = client.post("/api/sos", headers={"X-Device": "push-test"},
                      data={"lat": str(HATTON[0]), "lng": str(HATTON[1]), "lang": "en"}).json()
    assert _FakeMessaging.sent == []                               # an emergency alone notifies nobody
    hat = login(client, "7391", "gn-hatton").json()["token"]
    r = client.post(f"/api/officer/alerts/{sos['alert']}/confirm", headers=auth(hat), json={"safe_place": ""})
    assert r.status_code == 200 and r.json()["pushed"] == 1
    msg = _FakeMessaging.sent[-1]
    assert msg.tokens == ["tok-hatton"] and msg.data["title"] == "GeoCrack" and msg.data["body"]


def test_push_is_hidden_when_firebase_is_not_set_up(app):
    client, _ = app
    meta = client.get("/api/meta").json()
    assert meta["push"] == {"on": False} and meta["recaptcha_site_key"] == ""
    assert client.post("/api/push/subscribe", json={"token": "x", "lat": HATTON[0], "lng": HATTON[1]}).status_code == 404
    assert "self.GEOCRACK_FIREBASE = null" in client.get("/api/push/sw-config.js").text


def test_gemini_can_run_through_vertex_ai(monkeypatch):
    import core.ai as ai
    seen = {}
    monkeypatch.setattr(ai.genai, "Client", lambda **kw: seen.update(kw) or "client")
    monkeypatch.setattr(ai, "USE_VERTEX", True)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "geocrack-project")
    monkeypatch.delenv("GOOGLE_CLOUD_LOCATION", raising=False)
    assert ai._new_client() == "client"
    assert seen["vertexai"] is True and seen["project"] == "geocrack-project" and seen["location"] == "global"
    assert "api_key" not in seen and ai.backend_name() == "Vertex AI"


def test_firebase_settings_can_be_four_plain_values(monkeypatch):
    from core import push
    for k, v in {"FIREBASE_API_KEY": "k", "FIREBASE_PROJECT_ID": "geocrack", "FIREBASE_SENDER_ID": "123",
                 "FIREBASE_APP_ID": "1:123:web:a"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("FIREBASE_WEB_CONFIG", raising=False)
    assert push.web_config() == {"apiKey": "k", "projectId": "geocrack", "messagingSenderId": "123", "appId": "1:123:web:a"}
    monkeypatch.delenv("FIREBASE_APP_ID")
    assert push.web_config() is None                       # all four, or push stays off
