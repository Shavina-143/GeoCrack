"""Whole stories, from the person who sends a report to the officer who closes it.

The other files test one rule at a time. These follow a case all the way, the way it happens in a village:
who is told, when, and what each person sees afterwards. Gemini and the internet are fakes (tests/conftest.py)."""
import uuid

import pytest

from conftest import wait_job
from test_security import COLOMBO, HATTON, JPEG, auth, login, resident

OFF_SEA = (5.2, 80.6)          # in the sea, south of the island


@pytest.fixture()
def w(app, gemini):
    """Everything a story needs: the client, the supervisor, the Hatton South officer and a signed-in resident."""
    client, api = app
    api.T.reset_limits()

    class World:
        c = client
        sup = auth(login(client, "4821").json()["token"])
        gn = auth(login(client, "7391", "gn-hatton").json()["token"])
        me = auth(resident(client))

        def report(self, where=HATTON, who=None, **data):
            r = client.post("/api/report", headers=who or self.me, files={"photo": ("c.jpg", JPEG, "image/jpeg")},
                            data={"lat": str(where[0]), "lng": str(where[1]), "lang": "en",
                                  "client_ref": uuid.uuid4().hex, **data})
            assert r.status_code == 200, r.text
            wait_job(client, r.json()["job"])
            return r.json()["report_id"]

        def road(self, device):
            r = client.post("/api/road", headers={"X-Device": device}, files={"photo": ("r.jpg", JPEG, "image/jpeg")},
                            data={"lat": str(HATTON[0]), "lng": str(HATTON[1]), "lang": "en", "client_ref": uuid.uuid4().hex})
            assert r.status_code == 200, r.text
            wait_job(client, r.json()["job"])
            return r.json()["hazard_id"]

        def post(self, path, body=None, who=None):
            return client.post(path, headers=who or self.gn, json=body or {})

        def alert_of(self, rid):
            from core.alerts import list_alerts
            return next(a for a in list_alerts() if rid in (a.get("report_ids") or [a.get("report_id")]))

        def queue(self, kind, id_, who=None):
            d = client.get("/api/officer/dashboard", headers=who or self.gn, params={"lang": "en"}).json()
            return [x for x in d["todo"] if x["kind"] == kind and x["id"] == id_]

        def card(self, rid, who=None):
            cards = client.get("/api/officer/board", headers=who or self.gn).json()["cards"]
            return next((c for c in cards if c["id"] == rid), None)

        def close(self, rid, **more):
            r = self.post(f"/api/officer/incident/{rid}/move", {"to": "resolved", "note": "Checked", **more})
            assert r.status_code == 200, r.text

    yield World()
    from core import hazards as hz
    hz._save([])
    api.T.reset_limits()


def _stored(rid):
    from core.storage import load_reports
    return next(x for x in load_reports() if x["id"] == rid)


# ---------- a dangerous crack ----------

def test_a_real_danger_from_the_photo_to_going_home(w):
    rid = w.report()
    assert _stored(rid)["level"] == "red"                                   # a serious crack in heavy rain
    alert = w.alert_of(rid)
    assert w.queue("alert", alert["id"]) and not alert.get("notifications")  # the officer knows, residents do not yet

    r = w.post(f"/api/officer/alerts/{alert['id']}/confirm", {"safe_place": "Hatton town hall"})
    assert r.status_code == 200
    alert = w.alert_of(rid)
    assert alert["status"] == "confirmed" and r.json()["sent"] == len(alert["notifications"])
    assert all("simulated" in m["channel"] for m in alert["notifications"])  # no real SMS leaves the app
    assert not w.queue("alert", alert["id"])

    w.close(rid)
    assert w.queue("return", rid)                                            # somebody must decide when people go home
    path = f"/api/officer/reports/{rid}/allow_return"
    assert w.post(path, {"note": "", "sure": True}).status_code == 400       # a note is needed
    assert w.post(path, {"note": "Slope checked"}).status_code == 400        # and the officer must say officials looked
    assert w.queue("return", rid)
    assert w.post(path, {"note": "Slope checked", "sure": True}).status_code == 200
    assert not w.queue("return", rid)


def test_a_false_alarm_warns_nobody_and_asks_for_no_return_decision(w):
    rid = w.report()
    alert = w.alert_of(rid)
    path = f"/api/officer/alerts/{alert['id']}/dismiss"
    assert w.post(path, {"reason": " "}).status_code == 400                  # a reason is always written down
    assert w.post(path, {"reason": "Old crack"}).status_code == 200
    alert = w.alert_of(rid)
    assert alert["status"] == "dismissed" and alert["dismiss_reason"] == "Old crack" and not alert.get("notifications")
    w.close(rid, dismissed=True)
    assert not w.queue("return", rid)                                        # nobody left home, so nobody has to go back
    assert not w.queue("visit", rid)


def test_people_who_were_warned_always_get_a_return_decision(w):
    """Closed as 'not confirmed' AFTER the warning went out: those people are still away from home."""
    rid = w.report()
    w.post(f"/api/officer/alerts/{w.alert_of(rid)['id']}/confirm", {"safe_place": "Hatton town hall"})
    w.close(rid, dismissed=True)
    assert w.queue("return", rid)


def test_a_warning_is_sent_once_even_if_the_button_is_pressed_twice(w):
    aid = w.alert_of(w.report())["id"]
    first = w.post(f"/api/officer/alerts/{aid}/confirm", {"safe_place": "Hatton town hall"}).json()["sent"]
    from core.alerts import list_alerts
    before = next(a for a in list_alerts() if a["id"] == aid)
    w.post(f"/api/officer/alerts/{aid}/confirm", {"safe_place": "Another place"})
    after = next(a for a in list_alerts() if a["id"] == aid)
    assert after["safe_place"] == before["safe_place"] and len(after["notifications"]) == first


# ---------- the officer's own judgement ----------

def test_the_officer_can_change_the_level_but_must_say_why(w):
    rid = w.report()
    path = f"/api/officer/reports/{rid}/review"
    assert w.post(path, {"level": "yellow", "note": ""}).status_code == 400
    assert w.post(path, {"level": "purple", "note": "x"}).status_code == 400
    assert w.post(path, {"level": "yellow", "note": "Only the plaster"}).json()["level"] == "yellow"
    history = _stored(rid)["level_history"]
    assert len(history) >= 2 and "Only the plaster" in str(history[-1])      # what it was before is kept


def test_an_officer_who_sets_level_3_still_has_to_confirm_the_warning(w, gemini):
    gemini.down = True                                                       # no AI: the report waits at Level 2
    rid = w.report()
    assert _stored(rid)["level"] == "amber" and not _stored(rid).get("gn_alert_id")
    assert w.post(f"/api/officer/reports/{rid}/review", {"level": "red", "note": "House is leaning"}).status_code == 200
    alert = w.alert_of(rid)
    assert alert["status"] == "awaiting_gn" and not alert.get("notifications")


def test_a_case_moves_one_step_at_a_time_with_a_note(w):
    rid = w.report()
    move = lambda to, note="Looked at it": w.post(f"/api/officer/incident/{rid}/move", {"to": to, "note": note}).status_code
    assert move("monitoring") == 400                                         # no jumping ahead
    assert move("verification", "") == 400                                   # no step without a note
    assert [move(s) for s in ("verification", "action", "monitoring", "resolved")] == [200] * 4
    assert w.card(rid)["stage"] == "resolved"
    assert [h["action"] for h in _stored(rid)["history"]][-4:] == [
        "moved:new->verification", "moved:verification->action", "moved:action->monitoring", "moved:monitoring->resolved"]


def test_the_officer_asks_and_only_that_resident_can_answer(w):
    rid = w.report()
    assert w.post(f"/api/officer/incident/{rid}/ask", {"question": ""}).status_code == 400
    assert w.post(f"/api/officer/incident/{rid}/ask", {"question": "How wide is it?"}).status_code == 200
    answer = lambda who: w.c.post(f"/api/reports/{rid}/reply", headers=who, data={"text": "Two fingers", "lang": "en"}).status_code
    assert answer({}) == 404                                                 # a stranger without an account
    assert not _stored(rid)["info_request"]["answered"]
    assert answer(w.me) == 200
    info = _stored(rid)["info_request"]
    assert info["answered"] and info["answer"] == "Two fingers"


def test_a_case_is_found_by_its_number_only_by_officers_of_that_area(w):
    near, far = w.report(), w.report(COLOMBO)
    from core.incidents import ref_of
    find = lambda rid, who: [x["id"] for x in w.c.get("/api/officer/find", headers=who, params={"q": ref_of({"id": rid})}).json()]
    assert near in find(near, w.gn) and far in find(far, w.sup)
    assert far not in find(far, w.gn)
    assert w.c.get("/api/officer/find", params={"q": ref_of({"id": near})}).status_code == 401


# ---------- an emergency ----------

def test_an_emergency_reaches_the_officer_without_photo_account_or_ai(w, gemini):
    gemini.down = True
    r = w.c.post("/api/sos", headers={"X-Device": "story-sos"}, data={"lat": str(HATTON[0]), "lng": str(HATTON[1]), "lang": "en"})
    assert r.status_code == 200 and r.json()["ref"].startswith("GC-")
    item = w.queue("alert", r.json()["alert"])
    assert item and item[0]["sos"] and item[0]["level"] == "red"
    assert not w.alert_of(r.json()["id"]).get("notifications")               # neighbours wait for the officer, as always


def test_an_emergency_is_kept_even_when_no_gn_division_matches(w):
    r = w.c.post("/api/sos", headers={"X-Device": "story-sea"}, data={"lat": str(OFF_SEA[0]), "lng": str(OFF_SEA[1]), "lang": "en"})
    assert r.status_code == 200, r.text
    assert _stored(r.json()["id"])["level"] == "red"
    assert w.card(r.json()["id"], w.sup)                                     # the supervisor sees it


# ---------- a blocked road ----------

def test_a_blocked_road_from_the_photo_to_the_road_being_open(w):
    hid = w.road("story-road")
    public = lambda: {h["id"]: h["status"] for h in w.c.get("/api/closed_roads", params={"lang": "en", "news": False}).json()["verified"]}
    drivers = lambda: [h["id"] for h in w.c.get("/api/drive/ahead", params={"lat": HATTON[0], "lng": HATTON[1], "lang": "en"}).json()["ahead"]]
    step = lambda action, **b: w.post(f"/api/officer/hazards/{hid}/{action}", b).status_code
    track = lambda: next(x for x in w.c.get("/api/my_track", headers={"X-Device": "story-road"}).json() if x["id"] == hid)
    assert hid not in public() and w.queue("road", hid)                      # nobody else sees it before the officer
    start = track()["track"]
    assert step("verify", blockage="completely_blocked") == 200
    assert public()[hid] == "verified" and hid in drivers() and not w.queue("road", hid)
    assert step("clearing", team="RDA") == 200
    assert public()[hid] == "clearing" and hid in drivers()                  # still blocked while people work on it
    assert step("cleared", note="Open again") == 200
    assert public()[hid] == "cleared" and hid not in drivers()               # shown as open for a while, drivers hear nothing
    assert track()["track"] != start                                         # and the person who reported it can follow that


def test_a_dismissed_road_report_tells_the_reporter_why(w):
    hid = w.road("story-not-a-hazard")
    path = f"/api/officer/hazards/{hid}/dismiss"
    assert w.post(path, {"reason": ""}).status_code == 400
    assert w.post(path, {"reason": "Only a shadow"}).status_code == 200
    assert w.c.get("/api/closed_roads", params={"lang": "en", "news": False}).json()["verified"] == []
    mine = next(x for x in w.c.get("/api/my_track", headers={"X-Device": "story-not-a-hazard"}).json() if x["id"] == hid)
    assert mine["reason"] == "Only a shadow"


# ---------- asking for help, and notices ----------

@pytest.mark.parametrize("kind", ["food_water", "transport", "medical", "shelter", "other"])
def test_every_kind_of_help_request_reaches_the_officer(w, kind):
    r = w.c.post("/api/assist", headers=w.me, json={"type": kind, "people": 3, "lat": HATTON[0], "lng": HATTON[1], "note": "Please come"})
    assert r.status_code == 200, r.text
    assert w.card(r.json()["id"])["kind"] == "assist"
    w.close(r.json()["id"])
    mine = next(x for x in w.c.get("/api/my_assist", headers=w.me).json() if x["id"] == r.json()["id"])
    assert mine["cs"] == "cs_closed" and mine["people"] == 3


def test_help_without_a_place_is_refused(w):
    assert w.c.post("/api/assist", headers=w.me, json={"type": "medical"}).status_code == 400


def test_a_notice_shows_only_in_its_area_and_only_until_it_is_ended(w):
    body = {"kind": "general", "level": "advisory", "title": "Water cut", "message": "Until 5 pm",
            "area": {"level": "gn", "name": "Hatton South"}}
    seen = lambda at: [n["id"] for n in w.c.get("/api/notices", params={"lat": at[0], "lng": at[1], "lang": "en"}).json()]
    assert w.post("/api/officer/notices", {**body, "title": ""}).status_code == 400
    n = w.post("/api/officer/notices", body)
    assert n.status_code == 200, n.text
    nid = n.json()["id"]
    assert nid in seen(HATTON) and nid not in seen(COLOMBO)
    assert w.post(f"/api/officer/notices/{nid}/end").status_code == 200
    assert nid not in seen(HATTON)


# ---------- weak signal, and people who should not get in ----------

def test_the_same_report_sent_twice_on_a_weak_signal_is_one_report(w):
    same = uuid.uuid4().hex
    assert w.report(client_ref=same) == w.report(client_ref=same)


def test_an_empty_photo_is_refused_with_a_clear_reason(w):
    r = w.c.post("/api/report", files={"photo": ("c.jpg", b"", "image/jpeg")}, data={"lat": str(HATTON[0]), "lng": str(HATTON[1])})
    assert r.status_code == 400 and "need_photo" in r.text


def test_an_officer_cannot_decide_for_another_area(w):
    rid = w.report(COLOMBO)
    aid = w.alert_of(rid)["id"]
    for path, body in ((f"/api/officer/alerts/{aid}/confirm", {}), (f"/api/officer/alerts/{aid}/dismiss", {"reason": "x"}),
                       (f"/api/officer/reports/{rid}/review", {"level": "green", "note": "x"}),
                       (f"/api/officer/incident/{rid}/move", {"to": "resolved", "note": "x"}),
                       (f"/api/officer/incident/{rid}/ask", {"question": "x"}),
                       (f"/api/officer/reports/{rid}/allow_return", {"note": "x", "sure": True})):
        assert w.post(path, body).status_code == 403, path
        assert w.c.post(path, json=body).status_code == 401, path            # and nobody at all without a sign-in
        assert w.c.post(path, headers=w.me, json=body).status_code == 401, path      # a resident is not an officer
    assert w.alert_of(rid)["status"] == "awaiting_gn" and _stored(rid)["level"] == "red"
