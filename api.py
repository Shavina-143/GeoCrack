"""api.py — BimSanna web API for the React app (owner: Haritha).

The React app (web/) never talks to Gemini directly: the API key stays on this machine.
Every rule, check and message is the same Python code the Streamlit app uses (core/).

Run:
    uvicorn api:app --port 8000            (serves the API, and web/dist if it was built)
Share:
    cloudflared tunnel --url http://localhost:8000

Logins:
    residents  -> token from core.users (stored in the phone's localStorage)
    GN officer -> signed token (HMAC); OFFICER_PIN in .env is checked if set
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import traceback
import uuid
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core import hazards as hz  # noqa: E402
from core import ui  # noqa: E402  (labels only; no Streamlit page is drawn)
from core import ui_extra  # noqa: E402,F401  (adds its words to the label lists)
from core.alerts import allow_return, confirm_alert, dismiss_alert, list_alerts, residents_in  # noqa: E402
from core.emergency import EMERGENCY_NUMBERS, hospitals_link, safe_places  # noqa: E402
from core.followups import follow_up_prompt, spots_needing_update, spots_needing_visit  # noqa: E402
from core.geo import find_gn, gn_tree, spot_id_for  # noqa: E402
from core.localize import district_name, place_name, place_of, translate_text  # noqa: E402
from core.spots import SPOTS  # noqa: E402
from core.storage import load_reports, read_photo, save_photo, save_report, update_report  # noqa: E402
from core.ui import LEVEL_ORDER, STATUSES, tr  # noqa: E402
from core.views import LANG_NAMES, officer_view, resident_view  # noqa: E402
from core import users as U  # noqa: E402

DATA = Path(os.environ.get("BIMSANNA_DATA_DIR", "data"))
WEB_DIST = (Path("web") / "dist").resolve()

app = FastAPI(title="BimSanna API")
# The React app on Firebase Hosting calls this API through the tunnel, so allow other origins.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ---------- words for the React screens ----------

# Words only the React app uses (the rest come from core/ui.py, core/ui_extra.py, core/i18n.py).
REACT_TEXT = {
    "en": {
        "web_h_resident": "Seen a crack, a tilting tree or muddy water?",
        "web_sub_resident": "Send one photo. BimSanna checks it against today's rain and NBRI warnings, and your GN officer sees it at once.",
        "web_roads_sub": "Road problems near you that a GN officer has checked.",
        "web_map_sub": "NBRI warnings by DS division, rain in the last 24 hours, and reports near you.",
        "web_choose_role": "How will you use BimSanna?",
        "web_sending": "Sending…", "web_open": "Open", "web_close": "Close", "web_cancel": "Cancel",
        "web_retake": "Choose another photo", "web_add_photo": "Take or choose a photo",
        "web_record": "Record a voice note", "web_stop": "Stop recording", "web_recorded": "Voice note added",
        "web_offline": "No connection to BimSanna. Use the SMS button below or call 117.",
        "web_layers": "Show on map", "web_loading": "Loading…", "web_refresh": "Refresh",
        "web_households": "households", "web_reports_title": "Reports", "web_sent": "Messages sent",
        "web_home_tab": "Report", "web_map_tab": "Map", "web_roads_tab": "Roads", "web_dash_tab": "Dashboard",
        "web_level_now": "Level", "web_reported_at": "Reported", "web_why": "Why",
        "web_hero_resident": "See a crack, a tilting tree or muddy water? Send a photo. Your GN officer sees it at once.",
        "web_hero_officer": "Everything waiting for you in your division, most urgent first.",
    },
    "si": {
        "web_h_resident": "ඉරිතැලීමක්, ඇලවන ගසක් හෝ මඩ වතුරක් දුටුවාද?",
        "web_sub_resident": "එක් ඡායාරූපයක් යවන්න. බිම්සංඥා එය අද වර්ෂාපතනය සහ NBRI අනතුරු ඇඟවීම් සමඟ පරීක්ෂා කරයි. ඔබේ ග්‍රාම නිලධාරී එය වහාම දකී.",
        "web_roads_sub": "ග්‍රාම නිලධාරී පරීක්ෂා කළ, ඔබ අසල මාර්ග ගැටලු.",
        "web_map_sub": "ප්‍රාදේශීය ලේකම් කොට්ඨාස අනුව NBRI අනතුරු ඇඟවීම්, පසුගිය පැය 24 වර්ෂාපතනය සහ ඔබ අසල වාර්තා.",
        "web_choose_role": "ඔබ බිම්සංඥා භාවිත කරන්නේ කෙසේද?",
        "web_sending": "යවමින්…", "web_open": "විවෘත කරන්න", "web_close": "වසන්න", "web_cancel": "අවලංගු කරන්න",
        "web_retake": "වෙනත් ඡායාරූපයක් තෝරන්න", "web_add_photo": "ඡායාරූපයක් ගන්න හෝ තෝරන්න",
        "web_record": "හඬ සටහනක් පටිගත කරන්න", "web_stop": "පටිගත කිරීම නවත්වන්න", "web_recorded": "හඬ සටහන එක් කළා",
        "web_offline": "බිම්සංඥා වෙත සම්බන්ධ විය නොහැක. පහත SMS බොත්තම භාවිත කරන්න හෝ 117 අමතන්න.",
        "web_layers": "සිතියමේ පෙන්වන්න", "web_loading": "පූරණය වෙමින්…", "web_refresh": "නැවුම් කරන්න",
        "web_households": "නිවාස", "web_reports_title": "වාර්තා", "web_sent": "යැවූ පණිවිඩ",
        "web_home_tab": "වාර්තා කරන්න", "web_map_tab": "සිතියම", "web_roads_tab": "මාර්ග", "web_dash_tab": "පුවරුව",
        "web_level_now": "මට්ටම", "web_reported_at": "වාර්තා කළේ", "web_why": "හේතු",
        "web_hero_resident": "ඉරිතැලීමක්, ඇලවන ගසක් හෝ මඩ වතුරක් දුටුවාද? ඡායාරූපයක් යවන්න. ඔබේ ග්‍රාම නිලධාරී එය වහාම දකී.",
        "web_hero_officer": "ඔබේ වසමේ ඔබ බලාපොරොත්තුවෙන් සිටින සියල්ල, වඩාත් හදිසි ඒවා මුලින්.",
    },
    "ta": {
        "web_h_resident": "வெடிப்பு, சாயும் மரம் அல்லது சேற்று நீரைக் கண்டீர்களா?",
        "web_sub_resident": "ஒரு புகைப்படத்தை அனுப்புங்கள். பிம்சன்னா அதை இன்றைய மழை மற்றும் NBRI எச்சரிக்கைகளுடன் சரிபார்க்கும். உங்கள் கிராம உத்தியோகத்தர் உடனே பார்ப்பார்.",
        "web_roads_sub": "கிராம உத்தியோகத்தர் சரிபார்த்த, உங்களுக்கு அருகிலுள்ள வீதிப் பிரச்சினைகள்.",
        "web_map_sub": "பிரதேச செயலகப் பிரிவுவாரியாக NBRI எச்சரிக்கைகள், கடந்த 24 மணிநேர மழை, உங்களுக்கு அருகிலுள்ள அறிக்கைகள்.",
        "web_choose_role": "பிம்சன்னாவை எப்படிப் பயன்படுத்துவீர்கள்?",
        "web_sending": "அனுப்புகிறது…", "web_open": "திற", "web_close": "மூடு", "web_cancel": "ரத்துசெய்",
        "web_retake": "வேறு புகைப்படத்தைத் தேர்ந்தெடுக்கவும்", "web_add_photo": "புகைப்படம் எடுக்கவும் அல்லது தேர்ந்தெடுக்கவும்",
        "web_record": "குரல் குறிப்பைப் பதிவுசெய்", "web_stop": "பதிவை நிறுத்து", "web_recorded": "குரல் குறிப்பு சேர்க்கப்பட்டது",
        "web_offline": "பிம்சன்னாவுடன் இணைப்பு இல்லை. கீழே உள்ள SMS பொத்தானைப் பயன்படுத்தவும் அல்லது 117 ஐ அழைக்கவும்.",
        "web_layers": "வரைபடத்தில் காட்டு", "web_loading": "ஏற்றுகிறது…", "web_refresh": "புதுப்பி",
        "web_households": "வீடுகள்", "web_reports_title": "அறிக்கைகள்", "web_sent": "அனுப்பிய செய்திகள்",
        "web_home_tab": "அறிவி", "web_map_tab": "வரைபடம்", "web_roads_tab": "வீதிகள்", "web_dash_tab": "பலகை",
        "web_level_now": "நிலை", "web_reported_at": "அறிவிக்கப்பட்டது", "web_why": "காரணங்கள்",
        "web_hero_resident": "வெடிப்பு, சாயும் மரம் அல்லது சேற்று நீரைக் கண்டீர்களா? புகைப்படம் அனுப்புங்கள். உங்கள் கிராம உத்தியோகத்தர் உடனே பார்ப்பார்.",
        "web_hero_officer": "உங்கள் பிரிவில் உங்களுக்காகக் காத்திருக்கும் அனைத்தும், மிக அவசரமானவை முதலில்.",
    },
}


def _all_keys() -> set[str]:
    keys = set(ui.ENGLISH) | set(ui.SINHALA) | set(ui.TAMIL)
    try:
        from core.i18n import TEXT
        keys |= set(TEXT)
    except Exception:
        pass
    keys |= {f"q_{k}" for k in [f"R{i}" for i in range(1, 11)] + [f"G{i}" for i in range(1, 11)]}
    return keys


_LABELS: dict[str, dict] = {}


@app.get("/api/labels")
def labels(lang: str = "en"):
    if lang not in _LABELS:
        out = {k: tr(k, lang) for k in _all_keys()}
        out.update(REACT_TEXT["en"])
        out.update(REACT_TEXT.get(lang, {}))
        for code in ("red", "amber", "yellow", "green"):
            out.setdefault(f"level_{code}", tr(f"level_{code}", lang))
        _LABELS[lang] = out
    return _LABELS[lang]


@app.get("/api/meta")
def meta():
    from core.assistant import OFFICER_QUESTIONS, RESIDENT_QUESTIONS
    return {
        "langs": {"si": "සිංහල", "ta": "தமிழ்", "en": "English"},
        "statuses": STATUSES,
        "resident_questions": [k for k, _ in RESIDENT_QUESTIONS],
        "officer_questions": [k for k, _ in OFFICER_QUESTIONS],
        "main_questions": {"resident": ["R1", "R3", "R5"], "officer": ["G1", "G2", "G4"]},
        "officer_pin_required": bool(os.getenv("OFFICER_PIN", "").strip()),
        "emergency": [{"number": n["number"]} for n in EMERGENCY_NUMBERS],
    }


# ---------- who is calling ----------

def _secret() -> bytes:
    f = DATA / "api_secret"
    if not f.exists():
        DATA.mkdir(parents=True, exist_ok=True)
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip().encode()


def _officer_token(name: str, gn: str) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"n": name, "g": gn, "t": int(time.time())}).encode()).decode()
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()[:32]
    return f"o.{body}.{sig}"


def _officer(auth: str | None) -> dict:
    token = (auth or "").removeprefix("Bearer ").strip()
    if not token.startswith("o."):
        raise HTTPException(401, "officer login needed")
    _, body, sig = token.split(".", 2)
    good = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(sig, good):
        raise HTTPException(401, "officer login needed")
    d = json.loads(base64.urlsafe_b64decode(body.encode()))
    return {"name": d["n"], "gn": d["g"]}


def _resident(auth: str | None) -> dict | None:
    token = (auth or "").removeprefix("Bearer ").strip()
    if not token or token.startswith("o."):
        return None
    return U.user_by_token(token)


def _public_user(u: dict) -> dict:
    return {k: u.get(k) for k in ("id", "name", "nic_masked", "phone", "home_gn", "home_ds",
                                  "home_district", "language", "token")}


# ---------- sign up / sign in ----------

@app.get("/api/gn_tree")
def api_gn_tree():
    return gn_tree()


@app.post("/api/signup/code")
async def signup_code(req: Request):
    b = await req.json()
    if not (b.get("name", "").strip() and U.valid_nic(b.get("nic", "")) and U.valid_phone(b.get("phone", ""))):
        raise HTTPException(400, "check name, NIC and phone")
    return {"code": U.send_code(b["phone"]), "simulated": True}


@app.post("/api/signup")
async def signup(req: Request):
    b = await req.json()
    if not b.get("agree"):
        raise HTTPException(400, "need_consent")
    if not U.check_code(b.get("phone", ""), b.get("code", "")):
        raise HTTPException(400, "bad_code")
    try:
        u = U.register(b.get("name", ""), b.get("nic", ""), b.get("phone", ""), b.get("gn", ""),
                       b.get("ds", ""), b.get("district", ""), b.get("lang", "si"))
    except ValueError as e:
        raise HTTPException(400, f"bad_{e}")
    return _public_user(u)


@app.post("/api/demo_signin")
async def demo_signin(req: Request):
    b = await req.json()
    u = U.register("Demo resident", "200012345678", "0771234567", "Mahawattagama", "Hali-Ela",
                   "Badulla", b.get("lang", "si"))
    return _public_user(u)


@app.get("/api/me")
def me(authorization: str | None = Header(None)):
    u = _resident(authorization)
    if not u:
        raise HTTPException(401, "not signed in")
    return _public_user(u)


@app.post("/api/officer/login")
async def officer_login(req: Request):
    b = await req.json()
    pin = os.getenv("OFFICER_PIN", "").strip()
    if pin and not hmac.compare_digest(str(b.get("pin", "")).strip(), pin):
        raise HTTPException(403, "wrong_pin")
    name = str(b.get("name", "")).strip()
    if not name:
        raise HTTPException(400, "officer_name")
    gn = b.get("gn") or ui_extra.ALL
    return {"token": _officer_token(name, gn), "name": name, "gn": gn}


# ---------- places ----------

def _spot_label(spot_id: str, lang: str) -> str:
    s = SPOTS.get(spot_id, {})
    return place_of({"gn": s.get("gn_division"), "ds": s.get("ds"), "spot_id": spot_id,
                     "lat": s.get("lat"), "lng": s.get("lng")}, lang)


@app.get("/api/places")
def places(lang: str = "en"):
    return [{"id": k, "label": _spot_label(k, lang), "lat": s["lat"], "lng": s["lng"]} for k, s in SPOTS.items()]


def _where(lat: float | None, lng: float | None, spot_id: str | None, lang: str) -> dict:
    if spot_id and spot_id in SPOTS:
        s = SPOTS[spot_id]
        lat, lng, place = s["lat"], s["lng"], s["place"]
        gn = find_gn(lat, lng)
    else:
        if lat is None or lng is None:
            raise HTTPException(400, "location needed")
        gn = find_gn(lat, lng)
        spot_id = spot_id_for(lat, lng, load_reports(), gn.get("gn_code", ""))
        place = f"{gn.get('gn', '')}, {gn.get('ds', '')}".strip(", ")
    line = " · ".join(x for x in [place_name(gn.get("gn"), lang, gn.get(f"gn_{lang}")),
                                  place_name(gn.get("ds"), lang, gn.get(f"ds_{lang}")),
                                  district_name(gn.get("district", ""), lang, gn)] if x)
    return {"lat": lat, "lng": lng, "spot_id": spot_id, "place": place, "gn": gn, "gn_line": line}


@app.get("/api/where")
def where(lang: str = "en", lat: float | None = None, lng: float | None = None, spot_id: str | None = None):
    return _where(lat, lng, spot_id, lang)


# ---------- NBRI ----------

LEVEL_KEY = {3: "level_red", 2: "level_amber", 1: "level_yellow"}


@app.get("/api/nbri")
def nbri(lang: str = "en", district: str = "", ds: str = ""):
    try:
        from core.nbro_feed import NBRI_WARNINGS_PAGE, is_valid, latest_notice, load_bulletin, nbro_level, \
            refresh_in_background
        n = latest_notice()
        state = refresh_in_background() if n else ""
        b = load_bulletin()
        b = b if (b and is_valid(b)) else None
    except Exception:
        n, b, state, NBRI_WARNINGS_PAGE = {}, None, "", "https://nbri.gov.lk"
    if not n:
        return {"reachable": False, "page": NBRI_WARNINGS_PAGE}
    out = {"reachable": True, "title": n.get("title"), "link": n.get("link"), "issued": n.get("issued"),
           "no_warning": bool(n.get("no_warning")),
           "districts": [district_name(d, lang) for d in n.get("districts") or []],
           "reading": state == "reading" and not b}
    if district:
        out["your_district"] = district_name(district, lang)
        out["your_district_warned"] = district in (n.get("districts") or [])
    if b and district:
        lvl = nbro_level(district, ds, b) if ds else 0
        out["bulletin"] = b.get("message_id", "")
        if ds:
            out["ds_name"] = place_name(ds, lang)
            out["ds_level"] = lvl
        out["ds_rows"] = [{"level": int(r["level"]), "ds": [place_name(x, lang) for x in r["ds"]]}
                          for r in sorted(b.get("levels", []), key=lambda r: -int(r.get("level", 0)))
                          if r.get("district", "").lower() == district.lower() and r.get("ds")]
    return out


# ---------- photos ----------

def _photo_response(path: str | None):
    data = read_photo(path)
    if not data:
        raise HTTPException(404, "no photo")
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.get("/api/photo/report/{rid}")
def report_photo(rid: str):
    r = next((x for x in load_reports() if x.get("id") == rid), None)
    return _photo_response((r or {}).get("photo_path"))


@app.get("/api/photo/hazard/{hid}")
def hazard_photo(hid: str):
    h = next((x for x in hz.list_hazards() if x.get("id") == hid), None)
    return _photo_response((h or {}).get("photo_path"))


# ---------- background jobs (a report takes ~30-70 s; the app shows each step) ----------

JOBS: dict[str, dict] = {}
_pipeline_lock = threading.Lock()   # pipeline.py keeps the progress function in a global
STEP_KEYS = {"1/5": "pstep_1", "2/5": "pstep_2", "3/5": "pstep_3", "4/5": "pstep_4", "5/5": "pstep_5"}


def _job(target, *args) -> str:
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = {"id": jid, "state": "running", "steps": [], "result": None, "error": None,
                 "started": time.time()}

    def run():
        try:
            JOBS[jid]["result"] = target(JOBS[jid], *args)
            JOBS[jid]["state"] = "done"
        except Exception as e:
            traceback.print_exc()
            JOBS[jid]["state"] = "failed"
            JOBS[jid]["error"] = f"{type(e).__name__}: {e}"
    threading.Thread(target=run, daemon=True).start()
    return jid


def _step(job: dict, key: str) -> None:
    for s in job["steps"]:
        s["done"] = True
    job["steps"].append({"key": key, "done": False})


@app.get("/api/jobs/{jid}")
def job_status(jid: str):
    j = JOBS.get(jid)
    if not j:
        raise HTTPException(404, "unknown job")
    return {k: v for k, v in j.items() if k != "started"}


def _voice(job: dict, audio: bytes | None, mime: str) -> str:
    if not audio:
        return ""
    _step(job, "pstep_voice")
    try:
        from core.ai import transcribe_note
        heard = transcribe_note(audio, mime or "audio/webm")
        text = (heard.get("text") or "").strip()
        job["heard"] = text
        return text
    except Exception:
        return ""


# ---------- resident: report a warning sign ----------

def _resident_result(r: dict, lang: str) -> dict:
    """Everything the result card shows, already in the resident's language."""
    rv = {}
    try:
        rv = resident_view(r, lang) or {}
    except Exception:
        pass
    rain = r.get("rain") or {}
    signs = (r.get("signs") or {}).get("signs") or []
    nb = (r.get("nbro") or {}).get("level") or 0
    return {
        "id": r.get("id"), "spot_id": r.get("spot_id"), "level": (r.get("level") or "amber").lower(),
        "place": place_of(r, lang), "message": rv.get("message") or r.get("resident_message"),
        "reasons": rv.get("reasons") or r.get("reasons") or [],
        "signs": ui_extra.signs_text(signs, lang) if signs else "",
        "rain_24h": rain.get("rain_24h", 0) or 0, "rain_72h": rain.get("rain_72h", 0) or 0,
        "rain_source": ui_extra.rain_source(rain.get("source"), lang),
        "nbri_level": nb, "gn_alerted": bool(r.get("gn_alert_id")),
        "follow_up_due_at": ui.nice_time(r.get("follow_up_due_at")),
        "lat": r.get("lat"), "lng": r.get("lng"),
        "hospitals": hospitals_link(r["lat"], r["lng"]) if r.get("lat") is not None else None,
    }


def _run_report(job, image, mime, audio, audio_mime, note, where_, lang, demo, user):
    from core.pipeline import analyze_report
    _step(job, "pstep_received")
    spoken = _voice(job, audio, audio_mime)
    full = " ".join(x for x in [note, spoken] if x)

    def progress(msg: str):
        key = STEP_KEYS.get(msg.split(" ", 1)[0])
        if key:
            _step(job, key)

    with _pipeline_lock:
        report = analyze_report(image, where_["spot_id"], where_["lat"], where_["lng"], lang, demo,
                                place=where_["place"], mime_type=mime, note=full or None,
                                user=user, gn=where_["gn"], progress=progress)
    report.setdefault("taken_at", datetime.now().isoformat(timespec="seconds"))
    if not report.get("photo_path") or not Path(report["photo_path"]).exists():
        report["photo_path"] = save_photo(image, where_["spot_id"])
    if report.get("id") in {r.get("id") for r in load_reports()}:
        update_report(report["id"], photo_path=report["photo_path"])
    else:
        save_report(report)
    _step(job, "pstep_saved")
    for s in job["steps"]:
        s["done"] = True
    return _resident_result(report, lang)


@app.post("/api/report")
async def report(photo: UploadFile = File(...), audio: UploadFile | None = File(None),
                 note: str = Form(""), lang: str = Form("si"), demo: bool = Form(False),
                 spot_id: str | None = Form(None), lat: float | None = Form(None), lng: float | None = Form(None),
                 authorization: str | None = Header(None)):
    image = await photo.read()
    if not image:
        raise HTTPException(400, "need_photo")
    voice = await audio.read() if audio else None
    w = _where(lat, lng, spot_id, lang)
    user = _resident(authorization)
    jid = _job(_run_report, image, photo.content_type or "image/jpeg", voice,
               audio.content_type if audio else "", note.strip(), w, lang, demo, user)
    return {"job": jid}


@app.get("/api/followup")
def followup(spot_id: str, lang: str = "en"):
    try:
        fp = follow_up_prompt(spot_id, load_reports())
    except Exception:
        fp = None
    if not fp:
        return {"due": False}
    prev = [r for r in load_reports() if r.get("spot_id") == spot_id and r.get("photo_path")]
    prev = max(prev, key=lambda r: r.get("taken_at", "")) if prev else None
    return {"due": True, "previous": {"id": prev["id"], "at": ui.nice_time(prev.get("taken_at"))} if prev else None}


# ---------- resident: report a road problem ----------

def _hazard_card(h: dict, lang: str) -> dict:
    return {"id": h["id"], "type": tr(f"ht_{h.get('hazard_type') or 'other'}", lang),
            "blockage": h.get("blockage"), "blockage_text": tr("blk_" + str(h.get("blockage")), lang),
            "status": h.get("status"), "status_text": tr("hz_" + str(h.get("status")), lang),
            "road": translate_text(h.get("road"), lang)["text"] if h.get("road") else "",
            "place": place_of(h, lang), "lat": h.get("lat"), "lng": h.get("lng"),
            "updated": ui.nice_time(h.get("updated_at")), "created": ui.nice_time(h.get("created_at")),
            "gn_note": translate_text(h.get("gn_note"), lang)["text"] if h.get("gn_note") else "",
            "maps": hz.maps_link(h), "km": round(h["km"], 1) if h.get("km") is not None else None,
            "has_photo": bool(h.get("photo_path"))}


def _run_road(job, image, mime, audio, audio_mime, note, road, where_, lang, user):
    _step(job, "pstep_received")
    spoken = _voice(job, audio, audio_mime)
    path = save_photo(image, "road")
    _step(job, "pstep_road")
    h = hz.report_hazard(image, where_["lat"], where_["lng"], user=user,
                         note=" ".join(x for x in [note, spoken] if x) or None,
                         mime_type=mime, photo_path=path, road=road)
    _step(job, "pstep_saved")
    for s in job["steps"]:
        s["done"] = True
    return {**_hazard_card(h, lang), "gn": h.get("gn", "")}


@app.post("/api/road")
async def road(photo: UploadFile = File(...), audio: UploadFile | None = File(None),
               note: str = Form(""), road: str = Form(""), lang: str = Form("si"),
               spot_id: str | None = Form(None), lat: float | None = Form(None), lng: float | None = Form(None),
               authorization: str | None = Header(None)):
    image = await photo.read()
    if not image:
        raise HTTPException(400, "need_photo")
    voice = await audio.read() if audio else None
    w = _where(lat, lng, spot_id, lang)
    jid = _job(_run_road, image, photo.content_type or "image/jpeg", voice,
               audio.content_type if audio else "", note.strip(), road.strip(), w, lang, _resident(authorization))
    return {"job": jid}


@app.get("/api/hazards_near")
def hazards_near_api(lat: float, lng: float, lang: str = "en", km: float = 30):
    try:
        near = hz.hazards_near(lat, lng, km=km)
    except Exception:
        near = []
    return [_hazard_card(h, lang) for h in near[:8]]


@app.get("/api/hazards_public")
def hazards_public(lang: str = "en"):
    return [_hazard_card(h, lang) for h in hz.public_hazards()]


# ---------- resident: what happened to my reports ----------

@app.get("/api/my_reports")
def my_reports(lang: str = "en", authorization: str | None = Header(None)):
    u = _resident(authorization)
    if not u:
        return []
    mine = sorted([r for r in load_reports() if r.get("reported_by") == u["id"]],
                  key=lambda r: r.get("taken_at", ""), reverse=True)[:8]
    alerts = {a["id"]: a for a in list_alerts()}
    out = []
    for r in mine:
        status = r.get("status", "new")
        item = {"id": r["id"], "level": r.get("level"), "place": place_of(r, lang),
                "at": ui.nice_time(r.get("taken_at")), "status": status,
                "status_text": tr("rs_" + status, lang), "lines": []}
        a = alerts.get(r.get("gn_alert_id"))
        if a and a.get("status") == "confirmed":
            item["lines"].append({"kind": "alert", "text": tr("rs_alert_confirmed", lang)})
            if a.get("safe_place"):
                item["lines"].append({"kind": "safe", "text": f"{tr('rs_safe_place', lang)}: {a['safe_place']}"})
        elif a and a.get("status") == "dismissed":
            t = translate_text(a.get("dismiss_reason"), lang) if a.get("dismiss_reason") else None
            item["lines"].append({"kind": "info", "text": tr("rs_alert_dismissed", lang) + (f": {t['text']}" if t else ""),
                                  "translated": bool(t and t["translated"]), "original": t["original"] if t else ""})
        ret = r.get("return_allowed")
        if ret:
            t = translate_text(ret.get("note", ""), lang)
            item["return"] = {"by": ret.get("by", ""), "at": ui.nice_time(ret.get("at")), "note": t["text"],
                              "translated": t["translated"], "original": t["original"]}
            try:
                from core.nbro_feed import is_valid, load_bulletin, nbro_level
                b = load_bulletin()
                lvl = nbro_level(r.get("district", ""), r.get("ds", ""), b) if b and is_valid(b) else 0
                if lvl >= 2:
                    item["lines"].append({"kind": "warn", "text": f"{tr('rs_nbri_still', lang)}: {tr(LEVEL_KEY[lvl], lang)}"})
            except Exception:
                pass
        elif r.get("level") == "red" and status in ("fixed", "closed", "visited", "monitoring"):
            item["lines"].append({"kind": "warn", "text": tr("rs_no_return_yet", lang)})
        out.append(item)
    return out


# ---------- the assistant (Google ADK, with plain Gemini as backup) ----------

@app.post("/api/chat")
async def chat(req: Request, authorization: str | None = Header(None)):
    from core.assistant import ask
    b = await req.json()
    lang = b.get("lang", "en")
    role = "officer" if b.get("role") == "officer" else "resident"
    if role == "officer":
        o = _officer(authorization)
        ctx = {"officer_name": o["name"], "officer_gn": o["gn"]}
    else:
        ctx = {"user": _resident(authorization), "lat": b.get("lat"), "lng": b.get("lng"),
               "gn": find_gn(b["lat"], b["lng"]) if b.get("lat") is not None else None}
    q = str(b.get("question", "")).strip()[:500]
    if b.get("question_key"):
        q = tr(f"q_{b['question_key']}", lang)
    if not q:
        raise HTTPException(400, "empty question")
    history = [h for h in (b.get("history") or [])[-8:] if h.get("role") in ("user", "model")]
    return {"question": q, "answer": ask(role, q, lang, ctx, history)}


# ---------- map ----------

_MAP_CACHE: dict = {}


def _ds_layer() -> dict:
    from core.map_view import _ds_shapes
    try:
        from core.nbro_feed import is_valid, load_bulletin, nbro_level
        b = load_bulletin()
        ok = is_valid(b)
    except Exception:
        b, ok = None, False
    feats = []
    for f in _ds_shapes()["features"]:
        p = f["properties"]
        lvl = nbro_level(p["district"], p["ds"], b) if ok else 0
        feats.append({"type": "Feature", "geometry": f["geometry"],
                      "properties": {"ds": p["ds"], "district": p["district"], "level": lvl}})
    return {"type": "FeatureCollection", "features": feats}


def _rain(mode: str) -> list[dict]:
    hit = _MAP_CACHE.get(("rain", mode))
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    from core.map_view import ds_centres
    from core.rainfall import rain_grid
    try:
        centres = ds_centres()
        grid = rain_grid([(c["lat"], c["lng"]) for c in centres], mode)
        rows = [{**c, **g} for c, g in zip(centres, grid) if g.get("rain_24h") is not None]
    except Exception:
        rows = []
    _MAP_CACHE[("rain", mode)] = (time.time(), rows)
    return rows


@app.get("/api/map/ds")
def map_ds():
    hit = _MAP_CACHE.get("ds")
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    layer = _ds_layer()
    _MAP_CACHE["ds"] = (time.time(), layer)
    return layer


@app.get("/api/map/points")
def map_points(lang: str = "en", demo: bool = False, lat: float | None = None, lng: float | None = None,
               authorization: str | None = Header(None)):
    """Rain circles, report dots and road hazards. Officers see every report in their division;
    residents see reports within 15 km of where they are."""
    from core.geo import distance_km
    officer = None
    try:
        officer = _officer(authorization)
    except HTTPException:
        pass
    reports = load_reports()
    if officer:
        reports = [r for r in reports if _in_gn(r, officer["gn"])]
        hazards = [h for h in hz.list_hazards() if _in_gn(h, officer["gn"]) and h.get("status") != "dismissed"]
    else:
        reports = [r for r in reports if lat is not None and r.get("lat") is not None
                   and distance_km(lat, lng, r["lat"], r["lng"]) <= 15]
        hazards = hz.public_hazards()
    latest = {}
    for r in sorted(reports, key=lambda r: r.get("taken_at", "")):
        if r.get("lat") is not None:
            latest[r.get("spot_id")] = r
    return {
        "rain": [{"lat": r["lat"], "lng": r["lng"], "mm": r["rain_24h"], "ds": place_name(r["ds"], lang),
                  "next": r.get("forecast_24h")} for r in _rain("ditwah" if demo else "live")],
        "rain_mode": "ditwah" if demo else "live",
        "reports": [{"lat": r["lat"], "lng": r["lng"], "level": r.get("level"), "place": place_of(r, lang),
                     "mm": (r.get("rain") or {}).get("rain_24h", 0)} for r in latest.values()],
        "hazards": [_hazard_card(h, lang) for h in hazards if h.get("lat") is not None],
    }


# ---------- GN officer ----------

def _in_gn(item: dict, officer_gn: str | None) -> bool:
    if officer_gn in (None, "", ui_extra.ALL):
        return True
    gn = item.get("gn") or item.get("gn_division")
    if not gn and item.get("spot_id") in SPOTS:
        gn = SPOTS[item["spot_id"]]["gn_division"]
    return gn == officer_gn


SENT: dict[str, dict] = {}     # messages sent this session (shown to the GN)
REMINDED: set[str] = set()
RAIN_WATCH: dict[str, list] = {}


@app.get("/api/officer/gn_options")
def officer_gn_options():
    return gn_tree()


@app.get("/api/officer/dashboard")
def dashboard(lang: str = "en", authorization: str | None = Header(None)):
    o = _officer(authorization)
    all_reports = load_reports()
    reports = [r for r in all_reports if _in_gn(r, o["gn"])]
    by_id = {r.get("id"): r for r in all_reports}
    open_alerts = [a for a in list_alerts("awaiting_gn") if _in_gn(a, o["gn"])]
    hazards = [h for h in hz.list_hazards() if _in_gn(h, o["gn"])]
    road_todo = [h for h in hazards if h["status"] == "reported"]
    road_open = [h for h in hazards if h["status"] in ("verified", "clearing")]
    overdue = spots_needing_update(reports) or []
    alerted = {rid for a in open_alerts for rid in (a.get("report_ids") or [])}
    visits = [v for v in spots_needing_visit(reports) if v["report_id"] not in alerted]
    returns = [r for r in reports if r.get("level") == "red" and r.get("status", "new") != "new"
               and not r.get("return_allowed") and r.get("id") not in alerted]
    active = [r for r in reports if r.get("status", "new") not in ("closed", "fixed")]

    todo = []
    for a in open_alerts:
        ids = a.get("report_ids") or [a.get("report_id")]
        rep = by_id.get(ids[-1], {}) if ids else {}
        people = residents_in(a.get("gn_division", ""))
        todo.append({"kind": "alert", "id": a["id"], "level": "red",
                     "title": f"{tr('level_red', lang)} · {place_of(rep or a, lang)}",
                     "sub": " · ".join(x for x in [_first_reason(rep, a, lang),
                                                     f"{(rep.get('rain') or {}).get('rain_24h', 0):.0f} mm",
                                                     f"{len(people)} {tr('households', lang)}",
                                                     ui.nice_time(a.get("created_at"))] if x),
                     "report_id": rep.get("id"), "safe_places": safe_places(a.get("gn_division", "")),
                     "households": len(people)})
    for h in road_todo:
        c = _hazard_card(h, lang)
        note = translate_text(h.get("note"), lang)["text"] if h.get("note") else ""
        ev = translate_text((h.get("ai") or {}).get("evidence"), lang)["text"] if (h.get("ai") or {}).get("evidence") else ""
        todo.append({"kind": "road", "id": h["id"], "level": "road",
                     "title": f"{c['type']} · {c['road'] or c['place']}",
                     "sub": f"{c['blockage_text']} · {tr('hz_reported', lang)} · {c['created']}",
                     "hazard": c, "note": note, "evidence": ev})
    for v in visits:
        todo.append({"kind": "visit", "id": v["report_id"], "level": "red",
                     "title": f"{tr('visit_needed', lang)} · {place_of(by_id.get(v['report_id'], v), lang)}",
                     "sub": f"{v.get('gn') or ''} · {ui.nice_time(v.get('taken_at'))}".strip(" ·")})
    for r in returns:
        todo.append({"kind": "return", "id": r["id"], "level": "green",
                     "title": f"{tr('waiting_return', lang)} · {place_of(r, lang)}",
                     "sub": f"{tr('rs_' + r.get('status', 'new'), lang)} · {ui.nice_time(r.get('taken_at'))}"})
    for ov in overdue:
        rs = [r for r in reports if r.get("spot_id") == ov.get("spot_id")]
        last = max(rs, key=lambda r: r.get("taken_at", "")) if rs else ov
        key = f"remind_{ov.get('spot_id')}"
        todo.append({"kind": "overdue", "id": ov.get("spot_id"), "level": ov.get("last_level", "amber"),
                     "title": place_of(last, lang),
                     "sub": f"{tr('level_' + str(ov.get('last_level', '')), lang)} · {tr('overdue_by', lang)} "
                            f"{ov.get('hours_overdue', 0):.0f} {tr('hours_short', lang)}",
                     "reminded": key in REMINDED})
    for p in RAIN_WATCH.get(o["gn"], []):
        todo.append({"kind": "rain", "id": p.get("spot_id"), "level": "rain", "title": p["place"],
                     "sub": f"{tr('forecast_24h', lang)}: {p['forecast_24h']:.0f} mm"})

    try:
        from core.nbro_feed import bulletin_status
        bs = bulletin_status()
    except Exception:
        bs = {}
    bulletin = {"available": bool(bs.get("available")), "valid": bool(bs.get("valid")),
                "message_id": bs.get("message_id", ""), "valid_to": ui.nice_time(bs.get("valid_to")),
                "counts": {lvl: sum(1 for r in bs.get("levels", []) if int(r.get("level", 0)) == lvl)
                           for lvl in (3, 2, 1)}}

    rows = sorted(sorted(reports, key=lambda r: r.get("taken_at", ""), reverse=True),
                  key=lambda r: LEVEL_ORDER.get(r.get("level", ""), 4))
    return {
        "officer": o,
        "gn_label": tr("all_divisions", lang) if o["gn"] in (None, "", ui_extra.ALL) else o["gn"],
        "metrics": {"needs_action": len(open_alerts) + len(road_todo) + len(overdue) + len(visits) + len(returns),
                    "red": sum(r.get("level") == "red" for r in active),
                    "amber": sum(r.get("level") == "amber" for r in active),
                    "yellow": sum(r.get("level") == "yellow" for r in active),
                    "roads": len(road_todo) + len(road_open)},
        "todo": todo,
        "bulletin": bulletin,
        "reports": [{"id": r["id"], "level": r.get("level"), "place": place_of(r, lang),
                     "district": district_name(r.get("district", ""), lang, r),
                     "at": ui.nice_time(r.get("taken_at")), "mm": (r.get("rain") or {}).get("rain_24h", 0) or 0,
                     "status": r.get("status", "new"), "has_photo": bool(r.get("photo_path"))} for r in rows],
        "hazards": [_hazard_card(h, lang) for h in sorted(hazards, key=lambda h: h.get("updated_at", ""), reverse=True)],
        "sent": list(SENT.values()),
    }


def _first_reason(rep: dict, alert: dict, lang: str) -> str:
    try:
        from core.views import reasons_for
        return (reasons_for(rep, lang) if rep else alert.get("reasons") or [""])[0]
    except Exception:
        return (alert.get("reasons") or [""])[0]


def _sent_lines(msgs: list[dict]) -> list[dict]:
    return [{"resident": m.get("resident", ""), "language": LANG_NAMES.get(m.get("language"), m.get("language", "")),
             "channel": m.get("channel", "SMS"), "message": m.get("message", "")} for m in msgs or []]


@app.post("/api/officer/alerts/{aid}/confirm")
async def api_confirm(aid: str, req: Request, authorization: str | None = Header(None)):
    o = _officer(authorization)
    b = await req.json()
    a = next((x for x in list_alerts() if x["id"] == aid), {})
    sent = confirm_alert(aid, o["name"], safe_place=str(b.get("safe_place", "")).strip()) or []
    SENT[aid] = {"place": a.get("place", ""), "messages": _sent_lines(sent)}
    return {"sent": len(sent)}


@app.post("/api/officer/alerts/{aid}/dismiss")
async def api_dismiss(aid: str, req: Request, authorization: str | None = Header(None)):
    o = _officer(authorization)
    b = await req.json()
    why = str(b.get("reason", "")).strip()
    if not why:
        raise HTTPException(400, "dismiss_reason")
    dismiss_alert(aid, o["name"], why)
    return {"ok": True}


@app.post("/api/officer/hazards/{hid}/{action}")
async def api_hazard(hid: str, action: str, req: Request, authorization: str | None = Header(None)):
    o = _officer(authorization)
    b = await req.json()
    if action == "verify":
        hz.verify_hazard(hid, o["name"], b.get("blockage"))
    elif action == "dismiss":
        if not str(b.get("reason", "")).strip():
            raise HTTPException(400, "dismiss_reason")
        hz.dismiss_hazard(hid, o["name"], b["reason"].strip())
    elif action == "clearing":
        hz.start_clearing(hid, o["name"])
    elif action == "cleared":
        hz.mark_cleared(hid, o["name"], str(b.get("note", "")).strip())
    else:
        raise HTTPException(404, "unknown action")
    return {"ok": True}


@app.post("/api/officer/reports/{rid}/status")
async def api_status(rid: str, req: Request, authorization: str | None = Header(None)):
    _officer(authorization)
    b = await req.json()
    if b.get("status") not in STATUSES:
        raise HTTPException(400, "bad status")
    update_report(rid, status=b["status"])
    return {"ok": True}


@app.post("/api/officer/reports/{rid}/allow_return")
async def api_return(rid: str, req: Request, authorization: str | None = Header(None)):
    o = _officer(authorization)
    b = await req.json()
    note = str(b.get("note", "")).strip()
    if not (note and b.get("sure")):
        raise HTTPException(400, "return_need")
    r = next((x for x in load_reports() if x.get("id") == rid), None)
    if not r:
        raise HTTPException(404, "no report")
    sent = allow_return(r, o["name"], note) or []
    SENT[f"return_{rid}"] = {"place": r.get("place", ""), "messages": _sent_lines(sent)}
    return {"sent": len(sent)}


@app.post("/api/officer/remind/{spot_id}")
def api_remind(spot_id: str, authorization: str | None = Header(None)):
    _officer(authorization)
    REMINDED.add(f"remind_{spot_id}")      # SIMULATED: a real app would send an SMS here
    return {"ok": True}


@app.get("/api/officer/reports/{rid}")
def api_report_details(rid: str, lang: str = "en", authorization: str | None = Header(None)):
    _officer(authorization)
    reports = load_reports()
    r = next((x for x in reports if x.get("id") == rid), None)
    if not r:
        raise HTTPException(404, "no report")
    try:
        view = officer_view(r, lang) or {}
    except Exception:
        view = {}
    earlier = [x for x in reports if x.get("spot_id") == r.get("spot_id")
               and x.get("taken_at", "") < r.get("taken_at", "") and x.get("photo_path")]
    prev = max(earlier, key=lambda x: x.get("taken_at", "")) if earlier else None
    rain = r.get("rain") or {}
    crack = r.get("crack") or {}
    return {
        "id": rid, "level": r.get("level"), "place": place_of(r, lang), "at": ui.nice_time(r.get("taken_at")),
        "has_photo": bool(r.get("photo_path")),
        "previous": {"id": prev["id"], "at": ui.nice_time(prev.get("taken_at"))} if prev else None,
        "summary": view.get("summary") or {}, "note": view.get("note"),
        "reasons": view.get("reasons") or r.get("reasons") or [],
        "crack": f"{crack['change'].replace('_', ' ')} · {crack.get('evidence', '')}" if crack.get("change") else "",
        "visitor_from": r.get("reporter_home_gn") if r.get("reporter_home_gn") and r.get("reporter_home_gn") != r.get("gn") else "",
        "rain_24h": rain.get("rain_24h", 0) or 0, "rain_72h": rain.get("rain_72h", 0) or 0,
        "rain_source": ui_extra.rain_source(rain.get("source"), lang),
        "reported_in": view.get("reported_in"),
    }


@app.post("/api/officer/rain_watch")
def api_rain_watch(authorization: str | None = Header(None)):
    o = _officer(authorization)
    from core.rainfall import rain_watch
    latest = {}
    for r in sorted(load_reports(), key=lambda r: r.get("taken_at", "")):
        if _in_gn(r, o["gn"]) and r.get("status", "new") not in ("closed", "fixed") and r.get("lat") is not None:
            latest[r.get("spot_id")] = r
    places_ = [{"spot_id": sid, "place": r.get("place", sid), "lat": r["lat"], "lng": r["lng"],
                "level": r.get("level")} for sid, r in latest.items()]
    RAIN_WATCH[o["gn"]] = rain_watch(places_)
    return RAIN_WATCH[o["gn"]]


@app.post("/api/officer/bulletin/auto")
def api_bulletin_auto(authorization: str | None = Header(None)):
    _officer(authorization)
    from core.nbro_feed import read_latest_automatically
    b = read_latest_automatically()
    if not b:
        raise HTTPException(502, "bulletin_failed")
    _MAP_CACHE.pop("ds", None)
    return {"ok": True}


@app.post("/api/officer/bulletin")
async def api_bulletin(pdf: UploadFile | None = File(None), link: str = Form(""),
                       authorization: str | None = Header(None)):
    _officer(authorization)
    from core.nbro_feed import fetch_pdf, read_bulletin, save_bulletin
    data = await pdf.read() if pdf else (fetch_pdf(link.strip()) if link.strip() else None)
    if not data:
        raise HTTPException(400, "bulletin_failed")
    save_bulletin(read_bulletin(data, link.strip()))
    _MAP_CACHE.pop("ds", None)
    return {"ok": True}


# ---------- the React app itself (after `npm run build` in web/) ----------

from core import cloud_sync  # noqa: E402

cloud_sync.start()


@app.get("/api/health")
def health():
    return {"ok": True, "time": datetime.now().isoformat(timespec="seconds"), "firestore": cloud_sync.status()}


if WEB_DIST.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = WEB_DIST / path
        if path and f.is_file() and WEB_DIST in f.resolve().parents:
            return FileResponse(f)
        return FileResponse(WEB_DIST / "index.html")


@app.exception_handler(HTTPException)
async def http_error(_, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)
