"""Reaching people who do not have the app: SMS previews, posters with a QR code, sharing, and visit counts."""
from datetime import datetime, timedelta

from conftest import ACCOUNTS
from core import sms_broadcast as SMS
from test_security import HATTON, auth, login

NORWOOD = {"district": "Nuwara Eliya", "ds": "Norwood", "gn": "Hatton South"}
HATTON_CODE = "LK2330195"


def officers(client):
    return login(client, "4821").json()["token"], login(client, "7391", "gn-hatton").json()["token"]


def add_centre(client, tok, name="Real hall", at=HATTON):
    return client.post("/api/officer/shelters", headers=auth(tok), json={"name": name, "lat": at[0], "lng": at[1]}).json()


# ---------- counting ----------

def test_sms_parts_are_counted_the_way_phone_companies_count_them():
    assert SMS.count("a" * 160) == {"chars": 160, "encoding": "GSM-7", "parts": 1}
    assert SMS.count("a" * 161)["parts"] == 2 and SMS.count("a" * 306)["parts"] == 2 and SMS.count("a" * 307)["parts"] == 3
    assert SMS.count("[" * 80)["chars"] == 160                         # brackets count twice
    assert SMS.count("ම" * 70) == {"chars": 70, "encoding": "Unicode", "parts": 1}
    assert SMS.count("ම" * 71)["parts"] == 2 and SMS.count("ම" * 134)["parts"] == 2 and SMS.count("ම" * 135)["parts"] == 3
    assert SMS.count("😀")["chars"] == 2


def test_the_no_smartphone_line_is_added_only_when_it_is_free():
    for area in ("Hatton South", "A" * 90):
        for lang, m in SMS.write("shelters", {"en": area}, "ab2cd").items():
            bare = SMS.TEXT["shelters"][lang].format(area=area, link=f"{SMS.EXAMPLE_BASE}/ab2cd", centre="")
            assert m["parts"] == SMS.count(bare)["parts"]
    assert SMS.write("shelters", {"en": "Hatton South"}, "ab2cd")["en"]["text"].endswith("No smartphone? Call 117.")


# ---------- what may be written ----------

def test_an_example_centre_never_gets_into_an_sms(app):
    client, _ = app
    sup, hat = officers(client)
    for s in client.get("/api/officer/shelters", headers=auth(sup)).json():
        if not s["demo"]:
            client.post(f"/api/officer/shelters/{s['id']}/closed", headers=auth(sup))
    for kind in ("leave", "shelters"):
        p = client.post("/api/officer/sms/preview", headers=auth(hat), json={"kind": kind}).json()
        assert p["problem"] == "no_open_centre" and p["centres"] == []
        r = client.post("/api/officer/sms/prepare", headers=auth(hat), json={"kind": kind, "approved_by": "DMC", "approval_note": "Duty officer 18:05"})
        assert r.status_code == 400 and r.json()["error"] == "no_open_centre"


def test_leave_now_has_no_link_names_a_checked_centre_and_needs_approval(app):
    from core import incidents as INC
    client, _ = app
    sup, hat = officers(client)
    c = add_centre(client, sup, "Norwood school")
    post = lambda path, tok, **b: client.post(f"/api/officer/sms/{path}", headers=auth(tok), json={"kind": "leave", **b})
    p = post("preview", hat, level="ds").json()                                   # a whole DS is never told to leave
    assert p["area"]["gn"] == "Hatton South" and p["problem"] is None
    for m in p["texts"].values():
        assert "Norwood school" in m["text"] and "117" in m["text"] and "/" not in m["text"]
    assert p["texts"]["en"]["checked"] and not p["texts"]["si"]["checked"] and not p["texts"]["ta"]["checked"]
    assert post("prepare", hat).json()["error"] == "need_approval"
    assert post("prepare", hat, approved_by="Me", approval_note="I think so").json()["error"] == "need_approval"
    items = INC.list_shelters()
    next(s for s in items if s["id"] == c["id"])["checked_at"] = (datetime.now() - timedelta(hours=20)).isoformat(timespec="seconds")
    INC._save(INC.SHELTER_FILE, items)
    ok = {"approved_by": "NBRI", "approval_note": "LEWM-02-01-2027, 18:05"}
    assert post("prepare", hat, centre_id=c["id"], **ok).json()["error"] == "centre_old"
    client.post(f"/api/officer/shelters/{c['id']}/checked", headers=auth(sup))
    d = post("prepare", hat, centre_id=c["id"], **ok).json()
    assert d["approved_by"] == "NBRI" and d["centre"] == "Norwood school" and d["try_link"] == ""
    assert post("prepare", hat, centre_id=c["id"], **ok).status_code == 409       # not twice within 6 hours
    assert client.post(f"/api/officer/sms/{d['id']}/end", headers=auth(hat)).status_code == 200
    assert SMS.list_all()[-1]["sent"] is False
    client.post(f"/api/officer/shelters/{c['id']}/closed", headers=auth(sup))


def test_an_officer_writes_only_for_their_own_area(app):
    client, _ = app
    sup, hat = officers(client)
    far = {"district": "Colombo", "ds": "Colombo", "gn": "Sammanthranapura"}
    p = client.post("/api/officer/sms/preview", headers=auth(hat), json={"kind": "rain", **far}).json()
    assert p["area"]["gn_code"] == HATTON_CODE                                    # the request cannot choose another area
    d = client.post("/api/officer/sms/prepare", headers=auth(sup), json={"kind": "rain", **far}).json()
    assert client.post(f"/api/officer/sms/{d['id']}/end", headers=auth(hat)).status_code == 403
    assert all(x["id"] != d["id"] for x in client.get("/api/officer/sms", headers=auth(hat)).json())
    assert client.post("/api/officer/sms/preview", headers=auth(sup), json={"kind": "rain"}).json()["error"] == "need_area"
    assert client.post("/api/officer/sms/preview", json={"kind": "rain"}).status_code == 401


# ---------- the link ----------

def test_a_link_works_for_three_days_or_until_it_is_ended(app):
    client, _ = app
    sup, _ = officers(client)
    c = add_centre(client, sup, "Link hall")
    d = client.post("/api/officer/sms/prepare", headers=auth(sup), json={"kind": "shelters", "level": "ds", **NORWOOD}).json()
    r = client.get(d["try_link"], follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].startswith("/centres?at_ds=")
    assert any(s["name"] == "Link hall" for s in client.get("/api/shelters", params={"at_ds": "Nuwara Eliya|Norwood"}).json())
    assert any(s["name"] == "Link hall" for s in client.get("/api/shelters", params={"at": HATTON_CODE}).json())
    saved = SMS.by_code(d["try_link"][3:])
    assert SMS.is_active(saved, datetime.now() + timedelta(days=2, hours=23))
    assert not SMS.is_active(saved, datetime.now() + timedelta(days=3, minutes=1))
    client.post(f"/api/officer/sms/{d['id']}/end", headers=auth(sup))
    r = client.get(d["try_link"], follow_redirects=False)
    assert r.status_code == 410 and "117" in r.text and "ended" in r.text
    assert client.get("/s/nope1", follow_redirects=False).status_code == 404
    gn = client.post("/api/officer/sms/prepare", headers=auth(sup), json={"kind": "rain", **NORWOOD}).json()
    assert client.get(gn["try_link"], follow_redirects=False).headers["location"] == f"/report?src=sms-{HATTON_CODE}&at={HATTON_CODE}"
    client.post(f"/api/officer/sms/{gn['id']}/end", headers=auth(sup))
    client.post(f"/api/officer/shelters/{c['id']}/closed", headers=auth(sup))


# ---------- posters ----------

def read_back(svg):
    """The black squares of the SVG, as a grid."""
    import re
    n = int(re.search(r'viewBox="0 0 (\d+)', svg)[1])
    on = {(int(x), int(y)) for x, y in re.findall(r"M(\d+) (\d+)h1v1h-1z", svg)}
    return [[(x, y) in on for x in range(n)] for y in range(n)]


def test_the_poster_has_a_correct_qr_code_and_all_three_languages(app):
    import html
    import re

    import qrcode
    from core import reach as R
    client, _ = app
    r = client.get(f"/poster/{HATTON_CODE}", headers={"host": "geocrack.example.lk", "x-forwarded-proto": "https"})
    link = f"https://geocrack.example.lk/report?src=qr-{HATTON_CODE}"
    svg = re.search(r"<svg.*?</svg>", r.text)[0]
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, border=4)
    q.add_data(link)
    q.make(fit=True)
    grid = read_back(svg)
    assert grid == q.get_matrix() and not any(grid[0]) and not any(row[3] for row in grid)      # white edge of 4
    for lang in ("si", "ta", "en"):
        assert all(line in html.unescape(r.text) for line in R.POSTER[lang])
    assert "Hatton South" in r.text and "Not a government service" in r.text
    assert client.get("/poster/LK0000000").status_code == 404


def test_one_poster_for_every_gn_division_of_a_ds(app):
    from core.geo import areas_in
    client, _ = app
    n = len(areas_in("Nuwara Eliya", "Norwood"))
    page = client.get("/poster/Nuwara Eliya|Norwood").text
    assert n > 5 and page.count("<section class=sheet>") == n and len(set(__import__("re").findall(r"LK\d{7}", page))) == n


# ---------- counts ----------

def test_visits_are_counted_as_numbers_only_for_seven_days(app):
    import json
    from datetime import date

    from core import reach as R
    client, _ = app
    sup, hat = officers(client)
    R.FILE.unlink(missing_ok=True)
    for src in (f"qr-{HATTON_CODE}", f"qr-{HATTON_CODE}", f"wa-{HATTON_CODE}", "sms-LK1103005", "qr-LK0000000", "qr-<b>", "", "xx-LK2330195"):
        assert client.post("/api/visit", json={"src": src}, headers={"X-Device": "phone-123"}).status_code == 204
    mine = client.get("/api/officer/reach", headers=auth(hat)).json()
    assert mine["total"] == {"qr": 2, "wa": 1, "sms": 0} and [x["gn"] for x in mine["rows"]] == ["Hatton South"]
    assert mine["home"]["gn_code"] == HATTON_CODE
    assert client.get("/api/officer/reach", headers=auth(sup)).json()["total"]["sms"] == 1
    assert client.get("/api/officer/reach").status_code == 401
    saved = json.loads(R.FILE.read_text())
    assert saved == {date.today().isoformat(): {f"qr-{HATTON_CODE}": 2, f"wa-{HATTON_CODE}": 1, "sms-LK1103005": 1}}
    assert R.week(date.today() + timedelta(days=6)) and R.week(date.today() + timedelta(days=7)) == {}
