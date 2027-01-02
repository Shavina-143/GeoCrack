"""api.py — GeoCrack web API for the React app (owner: Haritha).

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

import asyncio
import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
import threading
import time
import traceback
import uuid
from datetime import datetime, timedelta
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from urllib.parse import quote  # noqa: E402

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.middleware.gzip import GZipMiddleware  # noqa: E402
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from core import hazards as hz  # noqa: E402
from core import labels as words  # noqa: E402  (all label words; no Streamlit)
from core.alerts import allow_return, confirm_alert, dismiss_alert, list_alerts, raise_gn_alert, residents_in  # noqa: E402
from core.emergency import EMERGENCY_NUMBERS, hospitals_link  # noqa: E402
from core.followups import follow_up_prompt, latest_by_spot, next_check_due, spots_needing_update, spots_needing_visit  # noqa: E402
from core.geo import find_gn, gn_tree, spot_id_for  # noqa: E402
from core.localize import district_name, place_name, place_of, translate_text  # noqa: E402
from core.spots import SPOTS  # noqa: E402
from core.storage import load_reports, read_photo, save_photo, save_report, update_report  # noqa: E402
from core.labels import LEVEL_ORDER, STATUSES, tr  # noqa: E402
from core import assessment as A  # noqa: E402
from core.safe_json import update_json  # noqa: E402
from core.views import LANG_NAMES, officer_view, resident_view  # noqa: E402
from core import users as U  # noqa: E402
from core import trust as T  # noqa: E402
from core import push as PUSH  # noqa: E402
from core import drive as DRIVE  # noqa: E402
from core import roar as ROAR  # noqa: E402
from core import pin_guard as PG  # noqa: E402
from core import reach as REACH  # noqa: E402
from core import sms_broadcast as SMS  # noqa: E402

DATA = Path(os.environ.get("BIMSANNA_DATA_DIR", "data"))
WEB_DIST = (Path("web") / "dist").resolve()

app = FastAPI(title="GeoCrack API")
# The React app on Firebase Hosting calls this API through the tunnel, so allow other origins.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.add_middleware(GZipMiddleware, minimum_size=1000)      # words and code arrive 3 to 5 times smaller on mobile data


@app.middleware("http")
async def fast_screens(request: Request, call_next):
    """Screens (GET) never wait for Gemini: slow translations/searches run in the background."""
    from core import bg
    token = bg.FAST.set(request.method == "GET")
    try:
        return await call_next(request)
    finally:
        bg.FAST.reset(token)


# ---------- words for the React screens ----------

# Words only the React app uses (the rest come from core/labels.py and core/i18n.py).
REACT_TEXT = {
    "en": {
        "web_take_photo": "Take a photo", "web_gallery": "Choose from gallery", "web_capture": "Capture",
        "web_camera_failed": "The camera could not open. Allow camera access, or choose a photo from the gallery.",
        "web_loc_denied": "Location is blocked. Allow location for this site in the browser (and turn on Location in Windows or phone settings), or pick the place on the map.",
        "web_loc_unavailable": "Your device could not find its location. Turn on GPS / Location, or pick the place on the map.",
        "web_loc_insecure": "Location needs a secure (https) link. Use the trycloudflare link, or pick the place on the map.",
        "web_pick_map": "Pick on the map", "web_pick_map_help": "Tap the place where you saw the problem.", "web_use_this": "Use this place",
        "web_warn_title": "Warning: you are in a landslide warning area",
        "web_warn_district": "NBRI has issued a landslide early warning for {d} district.",
        "web_warn_areas": "Areas alerted in {d}:", "web_warn_yours": "Your area ({ds}):",
        "web_warn_do": "Watch for new cracks, tilting trees or muddy water. If you see them, report here at once. At Level 3, leave for a safe place now.",
        "web_warn_none_here": "NBRI warnings today: {list}. {d} district is not on the list. Keep watching for warning signs in heavy rain.",
        "web_issued": "Issued", "web_notify_on": "Turn on warning notifications", "web_notify_done": "Warning notifications are on",
        "web_q_blocked": "Is the road blocked?", "web_q_type": "What is on the road?", "web_not_sure": "Not sure",
        "web_resident_said": "Resident said", "web_ai_saw": "AI saw",
        "web_help_title": "Emergency help", "web_hospitals": "Hospitals near this place",
        "web_more_questions": "More questions",
        "web_h_resident": "Seen a crack, a tilting tree or muddy water?",
        "web_sub_resident": "Send one photo. GeoCrack checks it against today's rain and NBRI warnings, and your GN officer sees it at once.",
        "web_roads_sub": "Road problems near you that a GN officer has checked.",
        "web_map_sub": "NBRI warnings by DS division, rain in the last 24 hours, and reports near you.",
        "web_choose_role": "How will you use GeoCrack?",
        "web_sending": "Sending…", "web_open": "Open", "web_close": "Close", "web_cancel": "Cancel",
        "web_retake": "Choose another photo", "web_add_photo": "Take or choose a photo",
        "web_record": "Record a voice note", "web_stop": "Stop recording", "web_recorded": "Voice note added",
        "web_offline": "No connection to GeoCrack. Use the SMS button below or call 117.",
        "web_layers": "Show on map", "web_loading": "Loading…", "web_refresh": "Refresh",
        "web_households": "households", "web_reports_title": "Reports", "web_sent": "Messages sent",
        "web_home_tab": "Report", "web_map_tab": "Map", "web_roads_tab": "Roads", "web_dash_tab": "Dashboard",
        "web_level_now": "Level", "web_reported_at": "Reported", "web_why": "Why",
        "web_hero_resident": "See a crack, a tilting tree or muddy water? Send a photo. Your GN officer sees it at once.",
        "web_hero_officer": "Everything waiting for you in your division, most urgent first.",
    },
    "si": {
        "web_take_photo": "ඡායාරූපයක් ගන්න", "web_gallery": "ගැලරියෙන් තෝරන්න", "web_capture": "ගන්න",
        "web_camera_failed": "කැමරාව විවෘත කළ නොහැක. කැමරා අවසරය දෙන්න, නැතහොත් ගැලරියෙන් ඡායාරූපයක් තෝරන්න.",
        "web_loc_denied": "ස්ථානය අවහිර කර ඇත. බ්‍රවුසරයේ මෙම අඩවියට ස්ථාන අවසරය දෙන්න (Windows හෝ දුරකථන සැකසුම්වල Location සක්‍රිය කරන්න), නැතහොත් සිතියමෙන් ස්ථානය තෝරන්න.",
        "web_loc_unavailable": "ඔබේ උපාංගයට ස්ථානය සොයාගත නොහැකි විය. GPS / Location සක්‍රිය කරන්න, නැතහොත් සිතියමෙන් ස්ථානය තෝරන්න.",
        "web_loc_insecure": "ස්ථානය සඳහා ආරක්ෂිත (https) සබැඳියක් අවශ්‍යයි. trycloudflare සබැඳිය භාවිත කරන්න, නැතහොත් සිතියමෙන් ස්ථානය තෝරන්න.",
        "web_pick_map": "සිතියමෙන් තෝරන්න", "web_pick_map_help": "ඔබ ගැටලුව දුටු ස්ථානය මත තට්ටු කරන්න.", "web_use_this": "මෙම ස්ථානය භාවිත කරන්න",
        "web_warn_title": "අනතුරු ඇඟවීම: ඔබ සිටින්නේ නායයෑම් අනතුරු ඇඟවීම් ප්‍රදේශයක",
        "web_warn_district": "NBRI ආයතනය {d} දිස්ත්‍රික්කයට නායයෑම් පූර්ව අනතුරු ඇඟවීමක් නිකුත් කර ඇත.",
        "web_warn_areas": "{d} හි අනතුරු ඇඟවූ ප්‍රදේශ:", "web_warn_yours": "ඔබේ ප්‍රදේශය ({ds}):",
        "web_warn_do": "නව ඉරිතැලීම්, ඇලවන ගස් හෝ මඩ වතුර ගැන අවධානයෙන් සිටින්න. ඒවා දුටුවොත් වහාම මෙහි වාර්තා කරන්න. 3 වන මට්ටමේදී දැන්ම ආරක්ෂිත ස්ථානයකට යන්න.",
        "web_warn_none_here": "අද NBRI අනතුරු ඇඟවීම්: {list}. {d} දිස්ත්‍රික්කය ලැයිස්තුවේ නැත. තද වැසි ඇති විට අනතුරු ලකුණු ගැන අවධානයෙන් සිටින්න.",
        "web_issued": "නිකුත් කළේ", "web_notify_on": "අනතුරු ඇඟවීම් දැනුම්දීම් සක්‍රිය කරන්න", "web_notify_done": "අනතුරු ඇඟවීම් දැනුම්දීම් සක්‍රියයි",
        "web_q_blocked": "මාර්ගය අවහිර වී තිබේද?", "web_q_type": "මාර්ගයේ ඇත්තේ කුමක්ද?", "web_not_sure": "විශ්වාස නැත",
        "web_resident_said": "පදිංචිකරු කීවේ", "web_ai_saw": "AI දුටුවේ",
        "web_help_title": "හදිසි උදව්", "web_hospitals": "මෙම ස්ථානය අසල රෝහල්",
        "web_more_questions": "තවත් ප්‍රශ්න",
        "web_h_resident": "ඉරිතැලීමක්, ඇලවන ගසක් හෝ මඩ වතුරක් දුටුවාද?",
        "web_sub_resident": "එක් ඡායාරූපයක් යවන්න. ජියෝක්‍රැක් එය අද වර්ෂාපතනය සහ NBRI අනතුරු ඇඟවීම් සමඟ පරීක්ෂා කරයි. ඔබේ ග්‍රාම නිලධාරී එය වහාම දකී.",
        "web_roads_sub": "ග්‍රාම නිලධාරී පරීක්ෂා කළ, ඔබ අසල මාර්ග ගැටලු.",
        "web_map_sub": "ප්‍රාදේශීය ලේකම් කොට්ඨාස අනුව NBRI අනතුරු ඇඟවීම්, පසුගිය පැය 24 වර්ෂාපතනය සහ ඔබ අසල වාර්තා.",
        "web_choose_role": "ඔබ ජියෝක්‍රැක් භාවිත කරන්නේ කෙසේද?",
        "web_sending": "යවමින්…", "web_open": "විවෘත කරන්න", "web_close": "වසන්න", "web_cancel": "අවලංගු කරන්න",
        "web_retake": "වෙනත් ඡායාරූපයක් තෝරන්න", "web_add_photo": "ඡායාරූපයක් ගන්න හෝ තෝරන්න",
        "web_record": "හඬ සටහනක් පටිගත කරන්න", "web_stop": "පටිගත කිරීම නවත්වන්න", "web_recorded": "හඬ සටහන එක් කළා",
        "web_offline": "ජියෝක්‍රැක් වෙත සම්බන්ධ විය නොහැක. පහත SMS බොත්තම භාවිත කරන්න හෝ 117 අමතන්න.",
        "web_layers": "සිතියමේ පෙන්වන්න", "web_loading": "පූරණය වෙමින්…", "web_refresh": "නැවුම් කරන්න",
        "web_households": "නිවාස", "web_reports_title": "වාර්තා", "web_sent": "යැවූ පණිවිඩ",
        "web_home_tab": "වාර්තා කරන්න", "web_map_tab": "සිතියම", "web_roads_tab": "මාර්ග", "web_dash_tab": "පුවරුව",
        "web_level_now": "මට්ටම", "web_reported_at": "වාර්තා කළේ", "web_why": "හේතු",
        "web_hero_resident": "ඉරිතැලීමක්, ඇලවන ගසක් හෝ මඩ වතුරක් දුටුවාද? ඡායාරූපයක් යවන්න. ඔබේ ග්‍රාම නිලධාරී එය වහාම දකී.",
        "web_hero_officer": "ඔබේ වසමේ ඔබ බලාපොරොත්තුවෙන් සිටින සියල්ල, වඩාත් හදිසි ඒවා මුලින්.",
    },
    "ta": {
        "web_take_photo": "புகைப்படம் எடு", "web_gallery": "கேலரியிலிருந்து தேர்ந்தெடு", "web_capture": "எடு",
        "web_camera_failed": "கேமராவைத் திறக்க முடியவில்லை. கேமரா அனுமதியை வழங்கவும் அல்லது கேலரியிலிருந்து புகைப்படத்தைத் தேர்ந்தெடுக்கவும்.",
        "web_loc_denied": "இருப்பிடம் தடுக்கப்பட்டுள்ளது. உலாவியில் இந்தத் தளத்திற்கு இருப்பிட அனுமதி வழங்கவும் (Windows அல்லது தொலைபேசி அமைப்புகளில் Location ஐ இயக்கவும்), அல்லது வரைபடத்தில் இடத்தைத் தேர்ந்தெடுக்கவும்.",
        "web_loc_unavailable": "உங்கள் சாதனத்தால் இருப்பிடத்தைக் கண்டறிய முடியவில்லை. GPS / Location ஐ இயக்கவும் அல்லது வரைபடத்தில் இடத்தைத் தேர்ந்தெடுக்கவும்.",
        "web_loc_insecure": "இருப்பிடத்திற்கு பாதுகாப்பான (https) இணைப்பு தேவை. trycloudflare இணைப்பைப் பயன்படுத்தவும் அல்லது வரைபடத்தில் இடத்தைத் தேர்ந்தெடுக்கவும்.",
        "web_pick_map": "வரைபடத்தில் தேர்ந்தெடு", "web_pick_map_help": "பிரச்சினையைக் கண்ட இடத்தைத் தட்டவும்.", "web_use_this": "இந்த இடத்தைப் பயன்படுத்து",
        "web_warn_title": "எச்சரிக்கை: நீங்கள் மண்சரிவு எச்சரிக்கைப் பகுதியில் உள்ளீர்கள்",
        "web_warn_district": "NBRI {d} மாவட்டத்திற்கு மண்சரிவு முன்னெச்சரிக்கை விடுத்துள்ளது.",
        "web_warn_areas": "{d} இல் எச்சரிக்கப்பட்ட பகுதிகள்:", "web_warn_yours": "உங்கள் பகுதி ({ds}):",
        "web_warn_do": "புதிய வெடிப்புகள், சாயும் மரங்கள் அல்லது சேற்று நீரைக் கவனியுங்கள். கண்டால் உடனே இங்கே அறிவியுங்கள். நிலை 3 இல் இப்போதே பாதுகாப்பான இடத்திற்குச் செல்லுங்கள்.",
        "web_warn_none_here": "இன்றைய NBRI எச்சரிக்கைகள்: {list}. {d} மாவட்டம் பட்டியலில் இல்லை. கனமழையின் போது எச்சரிக்கை அறிகுறிகளைக் கவனியுங்கள்.",
        "web_issued": "வெளியிடப்பட்டது", "web_notify_on": "எச்சரிக்கை அறிவிப்புகளை இயக்கு", "web_notify_done": "எச்சரிக்கை அறிவிப்புகள் இயக்கத்தில் உள்ளன",
        "web_q_blocked": "வீதி தடைப்பட்டுள்ளதா?", "web_q_type": "வீதியில் என்ன உள்ளது?", "web_not_sure": "உறுதியாகத் தெரியவில்லை",
        "web_resident_said": "குடியிருப்பாளர் கூறியது", "web_ai_saw": "AI கண்டது",
        "web_help_title": "அவசர உதவி", "web_hospitals": "இந்த இடத்திற்கு அருகிலுள்ள மருத்துவமனைகள்",
        "web_more_questions": "மேலும் கேள்விகள்",
        "web_h_resident": "வெடிப்பு, சாயும் மரம் அல்லது சேற்று நீரைக் கண்டீர்களா?",
        "web_sub_resident": "ஒரு புகைப்படத்தை அனுப்புங்கள். ஜியோகிராக் அதை இன்றைய மழை மற்றும் NBRI எச்சரிக்கைகளுடன் சரிபார்க்கும். உங்கள் கிராம உத்தியோகத்தர் உடனே பார்ப்பார்.",
        "web_roads_sub": "கிராம உத்தியோகத்தர் சரிபார்த்த, உங்களுக்கு அருகிலுள்ள வீதிப் பிரச்சினைகள்.",
        "web_map_sub": "பிரதேச செயலகப் பிரிவுவாரியாக NBRI எச்சரிக்கைகள், கடந்த 24 மணிநேர மழை, உங்களுக்கு அருகிலுள்ள அறிக்கைகள்.",
        "web_choose_role": "ஜியோகிராக்கை எப்படிப் பயன்படுத்துவீர்கள்?",
        "web_sending": "அனுப்புகிறது…", "web_open": "திற", "web_close": "மூடு", "web_cancel": "ரத்துசெய்",
        "web_retake": "வேறு புகைப்படத்தைத் தேர்ந்தெடுக்கவும்", "web_add_photo": "புகைப்படம் எடுக்கவும் அல்லது தேர்ந்தெடுக்கவும்",
        "web_record": "குரல் குறிப்பைப் பதிவுசெய்", "web_stop": "பதிவை நிறுத்து", "web_recorded": "குரல் குறிப்பு சேர்க்கப்பட்டது",
        "web_offline": "ஜியோகிராக்குடன் இணைப்பு இல்லை. கீழே உள்ள SMS பொத்தானைப் பயன்படுத்தவும் அல்லது 117 ஐ அழைக்கவும்.",
        "web_layers": "வரைபடத்தில் காட்டு", "web_loading": "ஏற்றுகிறது…", "web_refresh": "புதுப்பி",
        "web_households": "வீடுகள்", "web_reports_title": "அறிக்கைகள்", "web_sent": "அனுப்பிய செய்திகள்",
        "web_home_tab": "அறிவி", "web_map_tab": "வரைபடம்", "web_roads_tab": "வீதிகள்", "web_dash_tab": "பலகை",
        "web_level_now": "நிலை", "web_reported_at": "அறிவிக்கப்பட்டது", "web_why": "காரணங்கள்",
        "web_hero_resident": "வெடிப்பு, சாயும் மரம் அல்லது சேற்று நீரைக் கண்டீர்களா? புகைப்படம் அனுப்புங்கள். உங்கள் கிராம உத்தியோகத்தர் உடனே பார்ப்பார்.",
        "web_hero_officer": "உங்கள் பிரிவில் உங்களுக்காகக் காத்திருக்கும் அனைத்தும், மிக அவசரமானவை முதலில்.",
    },
}


def _all_keys() -> set[str]:
    keys = set(words.ENGLISH) | set(words.SINHALA) | set(words.TAMIL)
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
        from core.web_text import WEB_TEXT
        from core.web_text2 import WEB_TEXT2
        from core.web_text3 import WEB_TEXT3
        from core.web_text4 import WEB_TEXT4
        from core.web_text5 import WEB_TEXT5
        for table in (REACT_TEXT, WEB_TEXT, WEB_TEXT2, WEB_TEXT3, WEB_TEXT4, WEB_TEXT5):
            out.update(table["en"])
            out.update(table.get(lang, {}))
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
        "officer_pin_required": True,
        "officer_login_on": bool(_officer_accounts()),
        "signup_on": U.signup_on(),
        "road_blockages": list(hz_BLOCKAGES), "road_types": list(hz_TYPES),
        "emergency": [{"number": n["number"]} for n in EMERGENCY_NUMBERS],
        # Google services that are switched on (public values only)
        "recaptcha_site_key": T.RECAPTCHA_SITE_KEY if T.recaptcha_on() else "",
        "push": PUSH.public_config(),
        "photo_web_check": T.VISION_ON,
        "sms": {"on": True, "config": U.sms_config()} if U.sms_on() else {"on": False},
        "drive": {"every_s": DRIVE_EVERY_S, "models": DRIVE.QUICK_MODELS[:1], "second_opinion": ROAR.is_on()},
    }


DRIVE_EVERY_S = max(2, int(os.getenv("DRIVE_EVERY_S", "4")))      # Drive Mode sends one photo this often


# ---------- who is calling ----------

def _secret() -> bytes:
    if os.environ.get("API_SECRET"):          # production: from Secret Manager / env, not a file
        return os.environ["API_SECRET"].strip().encode()
    f = DATA / "api_secret"
    if not f.exists():
        DATA.mkdir(parents=True, exist_ok=True)
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip().encode()


OFFICER_TOKEN_HOURS = 12


def _officer_accounts() -> dict:
    """GN officer accounts, set by the admin on the server (never by the browser).

    OFFICER_ACCOUNTS (a secret) holds JSON, e.g.
        {"gn-hatton": {"pin": "7391", "name": "Hatton South GN", "gn": "Hatton South"}}
    "gn": "__all__" is a supervisor who sees every division. OFFICER_PIN alone (the older setting) is
    kept as one demo supervisor account, "gn-demo-1". With neither set, officer sign-in is switched off.
    """
    accounts = {}
    raw = os.getenv("OFFICER_ACCOUNTS", "").strip()
    if raw:
        try:
            data = json.loads(raw)
        except ValueError:
            print("OFFICER_ACCOUNTS is not valid JSON; officer accounts ignored", file=sys.stderr)
            data = {}
        for oid, a in (data.items() if isinstance(data, dict) else []):
            if isinstance(a, dict) and str(a.get("pin", "")).strip() and str(a.get("gn", "")).strip():
                accounts[str(oid).strip()] = {"pin": str(a["pin"]).strip(), "gn": str(a["gn"]).strip(),
                                              "name": str(a.get("name") or oid).strip(),
                                              # GN names repeat across the island: these two (optional) say which one is meant
                                              "district": str(a.get("district") or "").strip(), "ds": str(a.get("ds") or "").strip()}
    legacy = os.getenv("OFFICER_PIN", "").strip()
    if legacy and not any(a["pin"] == legacy for a in accounts.values()):
        accounts.setdefault("gn-demo-1", {"pin": legacy, "gn": words.ALL, "name": "Demo supervisor"})
    return accounts


def _officer_token(name: str, gn: str, account: str) -> str:
    now = int(time.time())
    body = base64.urlsafe_b64encode(json.dumps(
        {"n": name, "g": gn, "a": account, "t": now, "e": now + OFFICER_TOKEN_HOURS * 3600}).encode()).decode()
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()[:32]
    return f"o.{body}.{sig}"


def _officer(auth: str | None) -> dict:
    token = (auth or "").removeprefix("Bearer ").strip()
    if not token.startswith("o."):
        raise HTTPException(401, "officer login needed")
    try:
        _, body, sig = token.split(".", 2)
    except ValueError:
        raise HTTPException(401, "officer login needed")
    good = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(sig, good):
        raise HTTPException(401, "officer login needed")
    d = json.loads(base64.urlsafe_b64decode(body.encode()))
    # Only tokens from an account sign-in, and only for 12 hours. The account must still exist with
    # the same area, so removing an officer or moving their area takes effect at once.
    acct = _officer_accounts().get(d.get("a") or "")
    if not acct or acct["gn"] != d.get("g") or time.time() > d.get("e", 0):
        raise HTTPException(401, "officer login needed")
    return {"name": d["n"], "gn": d["g"], "account": d["a"]}


def _resident(auth: str | None) -> dict | None:
    token = (auth or "").removeprefix("Bearer ").strip()
    if not token or token.startswith("o."):
        return None
    return U.user_by_token(token)


def _session(u: dict) -> dict:
    """All a phone keeps after sign-in: a session token and the name to greet. Never the NIC or the phone number."""
    return {"token": u["token"], "name": u["name"]}


def _public_user(u: dict) -> dict:
    """The person's own details, shown on their account page and read again each time; the app does not store them."""
    return {k: u.get(k) for k in ("id", "name", "nic_masked", "phone", "home_gn", "home_ds",
                                  "home_district", "language")}


# ---------- sign up / sign in ----------

@app.get("/api/gn_tree")
def api_gn_tree():
    return gn_tree()


def _label(item: dict, lang: str) -> str:
    return (item.get(lang) if lang != "en" else "") or item["en"]


@app.get("/api/officer/home_area")
def officer_home_area(authorization: str | None = Header(None)):
    """The officer's own division, so GN forms (notices) start there instead of a fixed default.
    A supervisor who covers every division gets {} and picks the area by hand."""
    return _home_of(_officer(authorization))


def _home_of(o: dict) -> dict:
    """{province, district, ds, gn} of an officer's own division; {} for a supervisor."""
    if o["gn"] == words.ALL:
        return {}
    from core.geo import gn_home
    acct = _officer_accounts().get(o.get("account") or "", {})
    return gn_home(o["gn"], acct.get("district", ""), acct.get("ds", ""))


def _in_own_ds(o: dict, place: dict) -> bool:
    """A safety centre serves a whole DS division, so an officer may look after the ones in their own."""
    home = _home_of(o)
    return o["gn"] == words.ALL or bool(home) and (place.get("district"), place.get("ds")) == (home["district"], home["ds"])


@app.get("/api/places_tree")
def api_places_tree(lang: str = "en"):
    """Province -> District -> DS for the dropdowns, each with value (English, stored) and label (reader's language)."""
    from core.geo import places_tree
    t = places_tree()
    return {"all_island": t["all_island"], "provinces": [
        {"value": p["en"], "label": _label(p, lang), "districts": [
            {"value": d["en"], "label": _label(d, lang), "ds": [{"value": x["en"], "label": _label(x, lang)} for x in d["ds"]]}
            for d in p["districts"]]} for p in t["provinces"]]}


@app.get("/api/gn_list")
def api_gn_list(district: str, ds: str, lang: str = "en"):
    """GN divisions of one DS (loaded one DS at a time so phones stay fast)."""
    from core.geo import gn_list
    from core.localize import place_names_batch
    items = gn_list(district, ds)
    missing = [i["en"] for i in items if lang != "en" and not i.get(lang)]
    extra = {}
    if missing:
        # The source data has no Tamil GN names. Use the saved list / cache; if names are missing,
        # ask Gemini now (one call for the whole DS, saved for everyone after) but never wait more than 8 s.
        from concurrent.futures import TimeoutError as _TO
        from core import bg
        fut = bg._pool.submit(place_names_batch, missing, lang)    # pool threads are not in FAST mode
        try:
            extra = fut.result(timeout=8)
        except _TO:
            extra = {}             # Gemini is slow: fall back for now; its answer is still saved for next time
    if lang == "ta":
        # Last resort (no Gemini key / offline): plain words translated, names spelled from Sinhala.
        from core.si2ta import gn_name_ta
        for i in items:
            if not i.get("ta") and not extra.get(i["en"]):
                extra[i["en"]] = gn_name_ta(i["en"], i.get("si", ""))
    return [{"value": i["en"], "label": (i.get(lang) if lang != "en" else "") or extra.get(i["en"]) or i["en"],
             "code": i["code"], "transliterated": bool(lang != "en" and not i.get(lang) and extra.get(i["en"]))} for i in items]


@app.post("/api/signup/code")
async def signup_code(req: Request):
    if not U.signup_on():                 # the server has no secret key for NIC numbers: reports still work
        raise HTTPException(503, "signup_off")
    b = await req.json()
    if not (b.get("name", "").strip() and U.valid_nic(b.get("nic", "")) and U.valid_phone(b.get("phone", ""))):
        raise HTTPException(400, "check name, NIC and phone")
    if U.sms_on():                    # Firebase sends the SMS from the browser; the server never sees the code
        return {"sms": True}
    return {"code": U.send_code(b["phone"]), "simulated": True}


@app.post("/api/signup")
async def signup(req: Request):
    b = await req.json()
    if not b.get("agree"):
        raise HTTPException(400, "need_consent")
    if U.sms_on():                    # the number comes from Google's signed token, not from the form
        try:
            ok = U.same_phone(U.phone_from_firebase(str(b.get("id_token", ""))), b.get("phone", ""))
        except ValueError:
            ok = False
    else:
        ok = U.check_code(b.get("phone", ""), b.get("code", ""))
    if not ok:
        raise HTTPException(400, "bad_code")
    # The person's area is taken from their location when they allow it; it is never asked in the form.
    area = {"gn": b.get("gn", ""), "ds": b.get("ds", ""), "district": b.get("district", "")}
    if not area["gn"] and isinstance(b.get("lat"), (int, float)) and isinstance(b.get("lng"), (int, float)):
        area = find_gn(b["lat"], b["lng"]) or {}
    try:
        u = U.register(b.get("name", ""), b.get("nic", ""), b.get("phone", ""), area.get("gn") or "",
                       area.get("ds") or "", area.get("district") or "", b.get("lang", "si"))
    except ValueError as e:
        raise HTTPException(503, "signup_off") if str(e) == "signup_off" else HTTPException(400, f"bad_{e}")
    return _session(u)


@app.post("/api/me/area")
async def my_area(req: Request, authorization: str | None = Header(None)):
    """The app sends the location once it is known, so a warning confirmed for that division reaches this person."""
    u = _resident(authorization)
    if not u:
        raise HTTPException(401, "not signed in")
    b = await req.json()
    if not (isinstance(b.get("lat"), (int, float)) and isinstance(b.get("lng"), (int, float))):
        raise HTTPException(400, "location needed")
    place = find_gn(b["lat"], b["lng"]) or {}
    U.set_area(u["id"], place)
    return {"gn": place.get("gn")}


@app.post("/api/demo_signin")
async def demo_signin(req: Request):
    b = await req.json()
    u = U.register("Demo resident", U.DEMO_NIC, "0771234567", "Mahawattagama", "Hali-Ela",
                   "Badulla", b.get("lang", "si"), keep_token=True)   # a second judge must not sign out the first
    return _session(u)


@app.get("/api/me")
def me(authorization: str | None = Header(None)):
    u = _resident(authorization)
    if not u:
        raise HTTPException(401, "not signed in")
    return _public_user(u)


@app.post("/api/officer/login")
async def officer_login(req: Request):
    """Officer ID + PIN, or the PIN alone. The area comes from the account, never from the request.
    Wrong PINs are counted per account (core/pin_guard.py); "device" is the key a phone got when it signed in before."""
    b = await req.json()
    accounts = _officer_accounts()
    if not accounts:                                       # fail closed: no accounts, no officer sign-in
        raise HTTPException(503, "officer_login_off")
    oid = str(b.get("officer_id", "")).strip()
    pin = str(b.get("pin", "")).strip()
    acct = accounts.get(oid)
    # A real officer ID is counted on its own. No ID, or a name typed in the box, shares one count.
    who = oid if acct else PG.PIN_ALONE
    phone = PG.known_phone(_secret(), oid, acct["pin"], b.get("device")) if acct else ""
    wait = PG.wait_s(who, phone)
    if wait:                                               # not even the right PIN is looked at while waiting
        raise HTTPException(429, "too_many_tries", headers={"Retry-After": str(wait)})
    if acct:                                               # a real officer ID: its own PIN only
        ok = hmac.compare_digest(pin.encode(), acct["pin"].encode())
    else:                                                  # PIN alone: it must match exactly one account
        hits = [(k, a) for k, a in accounts.items() if hmac.compare_digest(pin.encode(), a["pin"].encode())]
        ok = len(hits) == 1
        oid, acct = hits[0] if ok else ("", None)
    if not ok or not pin:
        PG.wrong(who, phone)
        raise HTTPException(403, "wrong_login")        # same error for a wrong ID or PIN
    PG.right(who, phone)
    return {"token": _officer_token(acct["name"], acct["gn"], oid), "name": acct["name"], "gn": acct["gn"],
            "officer_id": oid, "device": PG.remember(_secret(), oid, acct["pin"])}


def _supervisor(authorization: str | None) -> dict:
    o = _officer(authorization)
    if o["gn"] != words.ALL:
        raise HTTPException(403, "supervisor_only")
    return o


@app.get("/api/officer/sign_ins")
def officer_sign_ins(authorization: str | None = Header(None)):
    """Supervisor only: which officer accounts are locked after wrong PINs, and the last lock events."""
    _supervisor(authorization)
    return PG.state(_officer_accounts())


@app.post("/api/officer/sign_ins/{oid}/unlock")
def officer_unlock(oid: str, authorization: str | None = Header(None)):
    o = _supervisor(authorization)
    if oid not in _officer_accounts() and oid != PG.PIN_ALONE:
        raise HTTPException(404, "not found")
    PG.unlock(oid, o["name"])
    return PG.state(_officer_accounts())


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
            notice_state, refresh_in_background, warned_districts
        n = latest_notice()
        state = refresh_in_background() if n else ""
        b = load_bulletin()
        b = b if (b and is_valid(b)) else None
    except Exception:
        n, b, state, NBRI_WARNINGS_PAGE = {}, None, "", "https://nbri.gov.lk"
    if not n:
        return {"reachable": False, "page": NBRI_WARNINGS_PAGE}
    age = notice_state(n)                    # "current", "expired" or "unknown"
    active = warned_districts(n)
    out = {"reachable": True, "title": n.get("title"), "link": n.get("link"),
           "issued": n.get("issued") or (n.get("published") or "")[:22],
           "no_warning": bool(n.get("no_warning")), "expired": age == "expired", "age_unknown": age == "unknown",
           "districts": [district_name(d, lang) for d in n.get("districts") or []],
           "reading": state == "reading" and not b}
    if district:
        out["your_district"] = district_name(district, lang)
        out["your_district_warned"] = district in active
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
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


def _may_see_photo(item: dict | None, header: str | None) -> None:
    """Photos and voice notes are private: only a GN officer of that division, or the resident
    who sent it. The app fetches them with its normal sign-in header (never a token in the link)."""
    if not item:
        raise HTTPException(404, "no photo")
    token = header
    if (token or "").removeprefix("Bearer ").strip().startswith("o."):
        _officer_for(token, item)
        return
    u = _resident(token)
    if not u or item.get("reported_by") != u["id"]:
        raise HTTPException(403, "not_allowed")


def _audio_response(item: dict | None):
    p = Path((item or {}).get("audio_path") or "")
    if not item or not item.get("audio_path") or not p.exists():
        raise HTTPException(404, "no_audio")
    return Response(p.read_bytes(), media_type=item.get("audio_mime") or "audio/wav",
                    headers={"Cache-Control": "private, no-store"})


@app.get("/api/audio/report/{rid}")
def report_audio(rid: str, authorization: str | None = Header(None)):
    r = next((x for x in load_reports() if x.get("id") == rid), None)
    _may_see_photo(r, authorization)
    return _audio_response(r)


@app.get("/api/audio/hazard/{hid}")
def hazard_audio(hid: str, authorization: str | None = Header(None)):
    h = hz.get(hid)
    _may_see_photo(h, authorization)
    return _audio_response(h)


@app.get("/api/photo/report/{rid}")
def report_photo(rid: str, authorization: str | None = Header(None)):
    r = next((x for x in load_reports() if x.get("id") == rid), None)
    _may_see_photo(r, authorization)
    return _photo_response((r or {}).get("photo_path"))


@app.get("/api/photo/hazard/{hid}")
def hazard_photo(hid: str, authorization: str | None = Header(None)):
    h = hz.get(hid)
    _may_see_photo(h, authorization)
    return _photo_response((h or {}).get("photo_path"))


# ---------- background jobs (a report takes ~30-70 s; the app shows each step) ----------

JOBS: dict[str, dict] = {}
_photo_slots = threading.BoundedSemaphore(6)   # photos checked at the same time: one slow answer must not hold up the others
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

def _assessment_part(r: dict, lang: str) -> dict:
    """Where the level came from, with fixed hand-written texts (never machine-translated)."""
    st, src, ver = r.get("assessment_status"), r.get("assessment_source"), r.get("verification_status")
    out = {"ref": INC.ref_of(r) if r.get("id") else "", "assessment_status": st, "assessment_source": src,
           "verification_status": ver}
    if src == A.MANUAL:
        out["assessment_text"] = tr_fill("as_reviewed", lang, by=r.get("reviewed_by", ""), at=words.nice_time(r.get("reviewed_at")))
        if r.get("review_note"):
            out["review_note"] = translate_text(r["review_note"], lang)["text"]
    elif st == A.AI_UNAVAILABLE:
        out["assessment_text"] = tw("as_fallback_citizen", lang)
    elif st == A.PENDING:
        out["assessment_text"] = tw("as_pending", lang)
    elif st == A.COMPLETED:
        out["assessment_text"] = tw("as_ai_done", lang)
    elif st == A.LEGACY_UNCLASSIFIED:
        out["assessment_text"] = tw("as_legacy_citizen", lang)
    return out


def tw(key: str, lang: str) -> str:
    """A web label (incl. the hand-written assessment texts) in this language."""
    return labels(lang).get(key) or labels("en").get(key) or key


def tr_fill(key: str, lang: str, **v) -> str:
    text = tw(key, lang)
    for k, x in v.items():
        text = text.replace("{" + k + "}", str(x))
    return text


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
    if A.is_fallback(r) and r.get("assessment_source") != A.MANUAL:
        rv = {**rv, "reasons": [tw("as_fallback_explain", lang)]}
    return {
        "id": r.get("id"), "spot_id": r.get("spot_id"), "level": (r.get("level") or "amber").lower(),
        "place": place_of(r, lang), "message": rv.get("message") or r.get("resident_message"),
        "reasons": rv.get("reasons") or r.get("reasons") or [],
        "signs": words.signs_text(signs, lang) if signs else "",
        "rain_24h": rain.get("rain_24h", 0) or 0, "rain_72h": rain.get("rain_72h", 0) or 0,
        "rain_source": words.rain_source(rain.get("source"), lang),
        "nbri_level": nb, "gn_alerted": bool(r.get("gn_alert_id")),
        "follow_up_due_at": words.nice_time(r.get("follow_up_due_at")),
        "lat": r.get("lat"), "lng": r.get("lng"),
        "hospitals": hospitals_link(r["lat"], r["lng"]) if r.get("lat") is not None else None,
        "checked_in_s": (r.get("timings") or {}).get("total"),
        **_assessment_part(r, lang),
    }


def _apply_fallback(rid: str, error: str) -> dict | None:
    """Gemini (or the check itself) failed: temporary Level 2, marked as not AI-assessed,
    and the GN is told. The saved report and photo are untouched."""
    r = next((x for x in load_reports() if x.get("id") == rid), None)
    if not r:
        return None
    fb = A.fallback(error)
    from core.pipeline import FALLBACK_REASON
    upd = update_report(rid, **fb, reasons=[FALLBACK_REASON],
                        signs={"image_usable": False, "quality_issue": "ai_unavailable", "signs": [],
                               "ai_unavailable": True, "ai_error": error[:200]},
                        officer_summary=A.STATUS_TEXT + ". " + FALLBACK_REASON,
                        level_history=A.first_history({**r, **fb}))
    A.notify_gn(upd)
    return upd


def _run_report(job, rid, image, mime, audio, audio_mime, note, where_, lang, demo, user):
    from core.pipeline import analyze_report
    _step(job, "pstep_received")
    # Speed: the voice note is written down while Gemini checks the photo, not before it.
    heard: dict = {}
    voice = None
    if audio:
        def listen():
            try:
                heard["text"] = _voice(job, audio, audio_mime)
            except Exception:
                heard["text"] = ""
        voice = threading.Thread(target=listen, daemon=True)
        voice.start()
    result, err = None, None
    try:
        result = _check_report(job, rid, image, mime, note, where_, lang, demo, user)
    except Exception as e:     # anything went wrong in the check: the report is already saved
        traceback.print_exc()
        err = e
    if voice:
        voice.join(timeout=90)
        spoken = heard.get("text") or ""
        if spoken:   # the transcript sits next to the original recording, and joins the typed note
            full = " ".join(x for x in [note, spoken] if x)
            update_report(rid, voice_text=spoken, note={"text": full, "language": lang})
    if err is None:
        return result
    upd = _apply_fallback(rid, f"{type(err).__name__}: {err}")
    _step(job, "pstep_saved")
    for s_ in job["steps"]:
        s_["done"] = True
    return _resident_result(upd or {"id": rid}, lang)


def _check_report(job, rid, image, mime, full, where_, lang, demo, user):
    from core.pipeline import analyze_report

    def progress(msg: str):
        key = STEP_KEYS.get(msg.split(" ", 1)[0])
        if key:
            _step(job, key)

    with _photo_slots:
        report = analyze_report(image, where_["spot_id"], where_["lat"], where_["lng"], lang, demo,
                                place=where_["place"], mime_type=mime, note=full or None,
                                user=user, gn=where_["gn"], progress=progress, report_id=rid,
                                summary_later=True, compare_later=True)
    # Merge into the saved report: what the resident sent (photo, note, time, client_ref) stays as saved.
    keep = {"taken_at", "photo_path", "photo_mime", "audio_path", "audio_mime", "client_ref", "status", "reported_by",
            "reporter_home_gn", "history", "info_request", "assigned_to"}
    saved = next((x for x in load_reports() if x.get("id") == rid), {})
    if saved.get("assessment_source") == A.MANUAL:
        # The GN already reviewed it while the check was running: never overwrite that decision.
        keep |= {"level", "reasons", "assessment_status", "assessment_source", "verification_status",
                 "level_history", "resident_message", "gn_alert_id", "fallback"}
        update_report(rid, ai_after_review={"level": report.get("level"), "at": datetime.now().isoformat(timespec="seconds"),
                                            "signs": report.get("signs")})
    update_report(rid, **{k: v for k, v in report.items() if k not in keep and k != "id"})
    report = next((x for x in load_reports() if x.get("id") == rid), report)
    if A.is_fallback(report):
        A.notify_gn(report)
    if report.get("summary_pending"):
        # The officer's Gemini summary is written now, after the resident has the result.
        def summary(r=dict(report)):
            from core.pipeline import write_officer_summary
            update_report(rid, **write_officer_summary(r))
        threading.Thread(target=summary, daemon=True).start()
    if report.get("compare_pending"):
        # The crack comparison with the earlier photo runs now, after the resident has the result.
        # It can only raise the level, and never overrides a level the GN set by hand.
        def compare(r=dict(report)):
            from core.pipeline import finish_crack_compare
            upd = finish_crack_compare(r, image, mime)
            now = next((x for x in load_reports() if x.get("id") == rid), {})
            if now.get("assessment_source") == A.MANUAL:
                upd = {k: v for k, v in upd.items() if k in ("crack", "compare_pending", "compare_error", "timings")}
            update_report(rid, **upd)
        threading.Thread(target=compare, daemon=True).start()
    _step(job, "pstep_saved")
    for s in job["steps"]:
        s["done"] = True
    return _resident_result(report, lang)


REF_JOBS: dict[str, str] = {}      # client_ref -> job id (a resent form finds its first job)


def _save_audio(voice: bytes | None, rid: str) -> str | None:
    if not voice:
        return None
    folder = Path("data") / "audio"
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{rid}.audio"
    p.write_bytes(voice)
    return p.as_posix()


def _done_job(result: dict) -> str:
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = {"id": jid, "state": "done", "steps": [{"key": "pstep_saved", "done": True}],
                 "result": result, "error": None, "started": time.time()}
    return jid


def _duplicate(items: list[dict], client_ref: str, user: dict | None) -> dict | None:
    if not client_ref:
        return None
    return next((x for x in items if x.get("client_ref") == client_ref
                 and (not user or x.get("reported_by") in (None, user["id"]))), None)


def _clean_address(text: str | None) -> str | None:
    """The address or landmark the resident checked or typed. Only a note for the officer:
    the GN division always comes from the pin, never from this text."""
    t = " ".join((text or "").split())[:200]
    return t or None


def _ip(request: Request | None) -> str | None:
    if request is None:
        return None
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else None)


def _contact(phone: str | None) -> str | None:
    """A call-back number a resident without an account may leave for the GN officer."""
    p = re.sub(r"[^0-9+]", "", phone or "")[:16]
    return p if len(re.sub(r"\D", "", p)) >= 9 else None


LIMIT_ANON = int(os.getenv("BIMSANNA_LIMIT_ANON", "6"))      # reports an hour from one device without an account
LIMIT_USER = int(os.getenv("BIMSANNA_LIMIT_USER", "30"))     # ... with an account


def _limit(what: str, user: dict | None, device: str | None, ip: str | None) -> None:
    """Too many reports from one device: 429 with a friendly message (call 117 if it is urgent).
    Never used for an emergency (SOS): a repeat SOS is joined to the first one instead."""
    who = (user or {}).get("id") or device or ip
    if who and not T.allow(f"{what}:{who}", LIMIT_USER if user else LIMIT_ANON, 3600):
        raise HTTPException(429, "too_many")


def _trust_fields(image: bytes | None, user: dict | None, device: str | None, captcha: str | None,
                  action: str, contact: str | None = None) -> dict:
    """Signals for the GN officer, saved with the report. They never block or change the level."""
    reports = load_reports()
    out = {"device": device, "anonymous": user is None,
           "device_record": T.record(reports, device, (user or {}).get("id"))}
    if contact:
        out["contact_phone"] = contact
    if image:
        fp = T.fingerprint(image)
        out["photo_fp"] = fp
        same = T.same_photo(reports, fp)
        if same:
            out["same_photo_as"] = same["id"]
    if user is None:
        score = T.recaptcha_score(captcha, action)
        if score is not None:
            out["recaptcha_score"] = round(score, 2)
    return out


def _web_check_later(kind: str, iid: str, image: bytes) -> None:
    """Google Cloud Vision looks for the photo on the web, after the resident has the result."""
    if not (image and T.VISION_ON):
        return
    def run():
        res = T.web_check(image)
        if res is not None:
            update_report(iid, web_check=res)
    threading.Thread(target=run, daemon=True).start()


_ADDR_CACHE: dict = {}


@app.get("/api/address")
def address(lat: float, lng: float, lang: str = "en"):
    """Nearest street address for a pin (OpenStreetMap Nominatim, free, no key). Empty if it can't be found;
    the person can always type it. Cached, and at most one lookup per pin, per Nominatim's rules."""
    import urllib.parse
    import urllib.request
    key = (round(lat, 5), round(lng, 5), lang)
    if key in _ADDR_CACHE:
        return _ADDR_CACHE[key]
    out = {"address": "", "source": ""}
    try:
        q = urllib.parse.urlencode({"format": "jsonv2", "lat": lat, "lon": lng, "zoom": 18,
                                    "accept-language": {"si": "si,en", "ta": "ta,en"}.get(lang, "en")})
        req = urllib.request.Request(f"https://nominatim.openstreetmap.org/reverse?{q}",
                                     headers={"User-Agent": "GeoCrack/1.0 (DevFest Sri Lanka 2026 prototype)"})
        with urllib.request.urlopen(req, timeout=6) as r:
            j = json.loads(r.read().decode("utf-8"))
        a = j.get("address") or {}
        parts = [" ".join(x for x in [a.get("house_number"), a.get("road")] if x),
                 a.get("neighbourhood") or a.get("suburb") or a.get("village") or a.get("hamlet"),
                 a.get("city") or a.get("town") or a.get("county")]
        seen, text = set(), []
        for p_ in parts:
            if p_ and p_ not in seen:
                seen.add(p_); text.append(p_)
        out = {"address": ", ".join(text) or (j.get("display_name") or "")[:160], "source": "OpenStreetMap"}
    except Exception as e:
        print(f"address lookup: {type(e).__name__}: {e}", file=sys.stderr)
        return out                              # not cached: try again next time
    if len(_ADDR_CACHE) > 2000:
        _ADDR_CACHE.clear()
    _ADDR_CACHE[key] = out
    return out


RESIDENT_SIGNS = ("crack", "tree", "edge", "seep")


@app.post("/api/report")
async def report(photo: UploadFile = File(...), audio: UploadFile | None = File(None),
                 note: str = Form(""), lang: str = Form("si"), demo: bool = Form(False),
                 spot_id: str | None = Form(None), lat: float | None = Form(None), lng: float | None = Form(None),
                 client_ref: str = Form(""), address: str = Form(""), contact_phone: str = Form(""),
                 recaptcha: str = Form(""), signs: str = Form(""), request: Request = None, x_device: str | None = Header(None),
                 authorization: str | None = Header(None)):
    """1. Save the original photo and the report. 2. Reply. 3. Check it (AI or fallback) in the background.
    The report never depends on Gemini answering. No account is needed; a resident without one
    may leave a call-back number."""
    image = await photo.read()
    if not image:
        raise HTTPException(400, "need_photo")
    voice = await audio.read() if audio else None
    w = _where(lat, lng, spot_id, lang)
    user = _resident(authorization)
    client_ref = (client_ref or "").strip()[:64]
    dup = _duplicate(load_reports(), client_ref, user)
    if dup:   # the same form sent again (e.g. after a network error): never a second report
        jid = REF_JOBS.get(client_ref)
        if not (jid and jid in JOBS):
            jid = _done_job(_resident_result(dup, lang))
        return {"job": jid, "report_id": dup["id"], "ref": INC.ref_of(dup), "duplicate": True}
    device = T.device_key(x_device, _ip(request))
    _limit("report", user, device, _ip(request))
    trust = _trust_fields(image, user, device, recaptcha, "report", _contact(contact_phone))
    rid = "r-" + uuid.uuid4().hex[:6]
    try:
        photo_path = save_photo(image, w["spot_id"])          # original bytes, unchanged
        audio_path = _save_audio(voice, rid)
        gn = w["gn"] or {}
        save_report({
            "id": rid, "kind": "report", "spot_id": w["spot_id"], "place": w["place"],
            "lat": w["lat"], "lng": w["lng"], "gn": gn.get("gn"), "ds": gn.get("ds"), "district": gn.get("district"),
            "taken_at": datetime.now().isoformat(timespec="seconds"), "language": lang,
            "note": {"text": note.strip(), "language": lang} if note.strip() else None,
            "photo_path": photo_path, "photo_mime": photo.content_type or "image/jpeg", "audio_path": audio_path,
            "audio_mime": (audio.content_type if audio else None) or None,
            "reported_by": (user or {}).get("id"), "reporter_home_gn": (user or {}).get("home_gn"),
            "client_ref": client_ref or None, "demo_mode": demo, "status": "new",
            "address_note": _clean_address(address),
            "resident_signs": [x for x in signs.split(",") if x in RESIDENT_SIGNS] or None,   # what they tapped; the AI is not told
            "level": A.FALLBACK_LEVEL, **A.pending(),    # placeholder until the check finishes
            **trust,
        })
    except Exception:
        traceback.print_exc()
        raise HTTPException(503, "save_failed")   # nothing was saved: the app says so and offers to retry
    jid = _job(_run_report, rid, image, photo.content_type or "image/jpeg", voice,
               audio.content_type if audio else "", note.strip(), w, lang, demo, user)
    if client_ref:
        REF_JOBS[client_ref] = jid
    _web_check_later("report", rid, image)
    return {"job": jid, "report_id": rid, "ref": INC.ref_of({"id": rid})}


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
    return {"due": True, "previous": {"id": prev["id"], "at": words.nice_time(prev.get("taken_at"))} if prev else None}


# ---------- resident: report a road problem ----------

def _type_label(kind: str | None, lang: str) -> str:
    label = tr(f"ht_{kind or 'other'}", lang)
    return tr("ht_other", lang) if label.startswith("ht_") else label


def _blk_label(b: str | None, lang: str) -> str:
    label = tr(f"blk_{b}", lang) if b else ""
    return "" if not b or label.startswith("blk_") else label


def _hazard_card(h: dict, lang: str) -> dict:
    return {"id": h["id"], "type": _type_label(h.get("hazard_type"), lang),
            "said_type": _type_label(h["resident_type"], lang) if h.get("resident_type") else "",
            "said_blockage": _blk_label(h.get("resident_blockage"), lang),
            "blockage": h.get("blockage"), "blockage_text": _blk_label(h.get("blockage"), lang) or tr("ht_other", lang),
            "status": h.get("status"), "status_text": tr("hz_" + str(h.get("status")), lang),
            "road": translate_text(h.get("road"), lang)["text"] if h.get("road") else "",
            "place": place_of(h, lang), "lat": h.get("lat"), "lng": h.get("lng"),
            "updated": words.nice_time(h.get("updated_at")), "created": words.nice_time(h.get("created_at")),
            "gn_note": translate_text(h.get("gn_note"), lang)["text"] if h.get("gn_note") else "",
            "maps": hz.maps_link(h), "km": round(h["km"], 1) if h.get("km") is not None else None,
            "has_photo": bool(h.get("photo_path")), "test": bool(h.get("test_run"))}


def _run_road(job, hid, image, mime, audio, audio_mime, lang):
    """The road report is already saved; add the voice note and the AI check (or the fallback)."""
    _step(job, "pstep_received")
    try:
        spoken = _voice(job, audio, audio_mime)
        if spoken:
            cur = hz.get(hid) or {}
            _patch_hazard(hid, {"note": " ".join(x for x in [cur.get("note"), spoken] if x),
                                "voice_text": spoken})
    except Exception:
        pass
    _step(job, "pstep_road")
    try:
        h = hz.assess_hazard(hid, image, mime)
    except Exception as e:
        traceback.print_exc()
        fb = A.fallback(f"{type(e).__name__}: {e}")
        fb.pop("level")
        h = _patch_hazard(hid, fb)
    h = h or hz.get(hid) or {"id": hid}
    lead = hz.find_open(h["lat"], h["lng"], h.get("hazard_type"), exclude=hid) if h.get("lat") is not None else None
    if lead and lead["created_at"] <= h["created_at"]:      # one rockfall = one card for the officer
        hz.merge_into(hid, lead["id"])
        threading.Thread(target=_check_joined_photo, args=(hid, lead["id"], image), daemon=True).start()
        h = {**h, "status": lead["status"]}
    else:
        threading.Thread(target=_more_checks, args=(hid, image, mime), daemon=True).start()
    _step(job, "pstep_saved")
    for s in job["steps"]:
        s["done"] = True
    return {**_hazard_card(h, lang), "gn": h.get("gn", "")}


def _check_joined_photo(hid: str, lead_id: str, image: bytes) -> None:
    """A report that joined another one within 50 m: is its photo already on the web? It must not count as a witness then."""
    if not T.VISION_ON:
        return
    res = T.web_check(image)
    _patch_hazard(hid, {"web_check": res})
    if (res or {}).get("found"):
        hz.joined_photo_from_web(lead_id, hid)


def _more_checks(hid: str, image: bytes, mime: str, strong: bool = False) -> None:
    """After the report is saved and answered: the extra evidence for the officer. Each part is optional and can fail
    alone. strong=True first runs the stronger Gemini check (Drive Mode saved the report from the quick look)."""
    if strong:
        try:
            quick = (hz.get(hid) or {}).get("quick") or {}
            h = hz.assess_hazard(hid, image, mime)
            # The quick look saw a hazard; if the stronger check sees none, the officer is told so.
            _patch_hazard(hid, {"doubt": (h.get("ai") or {}).get("hazard_type") == "none" and bool(quick)})
        except Exception:
            traceback.print_exc()

    def roar():
        if not ROAR.is_on():
            return
        try:
            second = ROAR.second_opinion(image, mime)
        except Exception as e:
            print("roar:", type(e).__name__, str(e)[:160], flush=True)
            second = {"failed": True}
        first = (hz.get(hid) or {}).get("ai") or {}
        _patch_hazard(hid, {"second": {**second, "agrees": ROAR.agrees(first, second)}})

    def evidence():
        from core import evidence as E
        _patch_hazard(hid, {"evidence": E.gather(hz.get(hid) or {})})

    def web():
        """Is this photo already on the web? Not for Drive Mode: the app took that photo itself a moment ago."""
        if T.VISION_ON and not strong:
            _patch_hazard(hid, {"web_check": T.web_check(image)})

    for part in (roar, evidence, web):
        def run(fn=part):
            try:
                fn()
            except Exception:
                traceback.print_exc()
        threading.Thread(target=run, daemon=True).start()


hz_BLOCKAGES = ("completely_blocked", "one_lane_blocked", "passable_with_caution")
hz_TYPES = ("mud_or_landslide_debris", "fallen_tree", "rocks_or_rockfall", "flood_water", "road_collapse_or_crack", "other")


def _patch_hazard(hid: str, extra: dict) -> dict:
    out = {}

    def apply(items):
        for h in items or []:
            if h["id"] == hid:
                h.update(extra)
                out.update(h)
        return items or []
    update_json(hz.HAZARDS_FILE, [], apply)
    return out


@app.post("/api/road")
async def road(photo: UploadFile = File(...), audio: UploadFile | None = File(None),
               note: str = Form(""), road: str = Form(""), lang: str = Form("si"),
               blockage: str = Form(""), hazard_type: str = Form(""),
               spot_id: str | None = Form(None), lat: float | None = Form(None), lng: float | None = Form(None),
               client_ref: str = Form(""), address: str = Form(""), contact_phone: str = Form(""), request: Request = None,
               x_device: str | None = Header(None), authorization: str | None = Header(None)):
    image = await photo.read()
    if not image:
        raise HTTPException(400, "need_photo")
    voice = await audio.read() if audio else None
    w = _where(lat, lng, spot_id, lang)
    user = _resident(authorization)
    client_ref = (client_ref or "").strip()[:64]
    dup = _duplicate(hz.list_hazards(merged=True), client_ref, user)
    if dup:
        jid = REF_JOBS.get(client_ref)
        if not (jid and jid in JOBS):
            jid = _done_job({**_hazard_card(dup, lang), "gn": dup.get("gn", "")})
        return {"job": jid, "hazard_id": dup["id"], "ref": INC.ref_of(dup), "duplicate": True}
    device = T.device_key(x_device, _ip(request))
    _limit("road", user, device, _ip(request))
    try:
        path = save_photo(image, "road")
        h = hz.create_hazard(w["lat"], w["lng"], user=user, note=note.strip() or None, photo_path=path,
                             road=road.strip(), resident_type=hazard_type if hazard_type in hz_TYPES else "",
                             resident_blockage=blockage if blockage in hz_BLOCKAGES else "", client_ref=client_ref,
                             device=device)
        if _contact(contact_phone):
            _patch_hazard(h["id"], {"contact_phone": _contact(contact_phone)})
        if _clean_address(address):
            _patch_hazard(h["id"], {"address_note": _clean_address(address)})
        if voice:
            hz_audio = _save_audio(voice, h["id"])
            _patch_hazard(h["id"], {"audio_path": hz_audio, "audio_mime": audio.content_type or "audio/wav"})
    except Exception:
        traceback.print_exc()
        raise HTTPException(503, "save_failed")
    jid = _job(_run_road, h["id"], image, photo.content_type or "image/jpeg", voice,
               audio.content_type if audio else "", lang)
    if client_ref:
        REF_JOBS[client_ref] = jid
    return {"job": jid, "hazard_id": h["id"], "ref": INC.ref_of(h)}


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


# ---------- Drive Mode ----------

def _ahead(lat, lng, heading, lang) -> list[dict]:
    out = []
    for h in DRIVE.ahead(lat, lng, heading)[:3]:
        out.append({"id": h["id"], "metres": int(round(h["distance_km"] * 1000, -1)), "blockage": h.get("blockage"),
                    "type": _type_label(h.get("hazard_type"), lang), "lat": h["lat"], "lng": h["lng"], "maps": hz.maps_link(h),
                    "confirmed_at": words.nice_time(h.get("updated_at")), "test": bool(h.get("test_run")),
                    **DRIVE.warning_line(h.get("hazard_type"), h.get("blockage"), lang)})
    return out


@app.get("/api/drive/ahead")
def drive_ahead(lat: float, lng: float, heading: float | None = None, lang: str = "en"):
    """Hazards an officer has confirmed on the road ahead. Asked every few seconds; no AI and no photo."""
    return {"ahead": _ahead(lat, lng, heading, lang)}


@app.post("/api/drive/look")
async def drive_look(request: Request, photo: UploadFile = File(...), lat: float = Form(...), lng: float = Form(...),
                     heading: float | None = Form(None), lang: str = Form("en"), test: bool = Form(False),
                     x_device: str | None = Header(None), authorization: str | None = Header(None)):
    """One photo from the windscreen. No hazard: the photo is dropped, nothing is saved. A hazard: it is reported,
    or joined to the report that is already open there. The driver touches nothing."""
    from starlette.concurrency import run_in_threadpool
    image = await photo.read()
    if not image or len(image) > 6_000_000:
        raise HTTPException(400, "need_photo")
    ip, user = _ip(request), _resident(authorization)
    device = T.device_key(x_device, ip)
    # Each photo costs a little, so one phone and one connection can only send so many.
    if not T.allow(f"drive:{device or ip}", DRIVE.FRAMES_PER_HOUR, 3600) or not T.allow(f"drive-ip:{ip}", DRIVE.FRAMES_PER_HOUR * 4, 3600):
        raise HTTPException(429, "too_many")
    mime = photo.content_type or "image/jpeg"
    try:
        look = await run_in_threadpool(DRIVE.quick_look, image, mime)
    except Exception as e:
        print("drive look:", type(e).__name__, str(e)[:160], flush=True)
        from core.ai import BudgetStop       # "rest": today's part for Drive Mode is used; the phone stops sending photos for a while
        return {"state": "ai_rest" if isinstance(e, BudgetStop) else "ai_busy", "ahead": _ahead(lat, lng, heading, lang)}
    out = {"state": "clear" if look.get("image_usable", True) else "unclear", "seconds": look.get("seconds")}
    if DRIVE.is_hazard(look):
        out.update(await run_in_threadpool(_drive_report, look, image, mime, lat, lng, device, user, lang, test))
    return {**out, "ahead": _ahead(lat, lng, heading, lang)}


_drive_lock = threading.Lock()       # two photos of the same rock, one second apart, must not make two reports


def _drive_report(look, image, mime, lat, lng, device, user, lang, test) -> dict:
    kind = look["hazard_type"]
    with _drive_lock:
        same = hz.find_open(lat, lng, kind)
        if same:
            if device not in (same.get("devices") or []):
                hz.add_sighting(same["id"], device)       # another phone saw it too: the officer sees the count
            h, joined = same, True
        else:
            h = hz.create_hazard(lat, lng, user=user, photo_path=save_photo(image, "drive"), source="drive", device=device)
            h = _patch_hazard(h["id"], {"hazard_type": kind, "blockage": look.get("blockage") if look.get("blockage") in hz_BLOCKAGES else None,
                                        "quick": look, "ai": look, "test_run": bool(test)})
            joined = False
    if not joined:
        threading.Thread(target=_more_checks, args=(h["id"], image, mime, True), daemon=True).start()
    return {"state": "joined" if joined else "reported", "id": h["id"], "ref": INC.ref_of(h), "type": _type_label(kind, lang),
            "hazard_type": kind, "status": h.get("status"), "confidence": look.get("confidence")}


_VOICE_FAILED: dict[str, float] = {}


@app.get("/api/voice/{lang}/{kind}/{blockage}")
def voice(lang: str, kind: str, blockage: str):
    """The spoken warning. 404 means: use the phone's own voice."""
    from core import voice as V
    key = V.path_for(lang, kind, blockage).name
    try:
        # after a failed try, wait 10 minutes before asking the AI for that sentence again
        p = V.get(lang, kind, blockage, make=time.time() - _VOICE_FAILED.get(key, 0) > 600)
    except Exception as e:
        _VOICE_FAILED[key] = time.time()
        print("voice:", type(e).__name__, str(e)[:160], flush=True)
        p = None
    if not p:
        raise HTTPException(404, "no_voice")
    return FileResponse(p, media_type="audio/wav", headers={"Cache-Control": "public, max-age=604800"})


def _road_confirmed(h: dict) -> None:
    """After the officer confirms: make the spoken warnings ready and tell saved phones in the same DS division."""
    from core import voice as V
    for lang in ("si", "ta", "en"):
        try:
            V.get(lang, h.get("hazard_type"), h.get("blockage"))
        except Exception as e:
            print("voice:", type(e).__name__, str(e)[:120], flush=True)
            break                                       # the AI is busy: phones use their own voice
    if PUSH.is_on() and h.get("ds") and not h.get("test_run"):      # a test video never sends a real notification
        def text(lang):
            line = DRIVE.warning_line(h.get("hazard_type"), h.get("blockage"), lang)
            return "GeoCrack", f"{place_of(h, lang)}: {line['what']} {line['do']}"
        try:
            PUSH.send(PUSH.subscribers(lambda x: (x.get("ds") or "").lower() == h["ds"].lower()), text, "/?screen=map")
        except Exception as e:
            print("push failed:", str(e)[:160], flush=True)


# ---------- resident: what happened to my reports ----------

def _track(item: dict, lang: str) -> dict:
    t = INC.track(item)
    return {**t, "at": {k: words.nice_time(v) for k, v in t["at"].items() if v}, "note": tw(t["note"], lang) if t["note"] else ""}


@app.get("/api/my_track")
def my_track(lang: str = "en", x_device: str | None = Header(None), authorization: str | None = Header(None)):
    """Every report sent by this person, or from this phone without an account: number, kind, place and the four steps.
    The phone is recognised by its own random id, never by its internet address."""
    u = _resident(authorization)
    device = T.device_key(x_device, None) if (x_device or "").strip() else None
    mine = lambda x: bool((u and x.get("reported_by") == u["id"]) or (device and x.get("device") == device))
    out = []
    for r in load_reports():
        if mine(r):
            out.append({"id": r["id"], "ref": INC.ref_of(r), "what": tw("web_sos_alert" if r.get("kind") == "sos" else "trk_slope", lang),
                        "place": place_of(r, lang), "sent": r.get("taken_at") or "", "level": r.get("level"), "kind": r.get("kind", "report"),
                        "track": _track(r, lang)})
    for h in hz.list_hazards(merged=True):
        if mine(h):
            lead = hz.lead_of(h)
            out.append({"id": h["id"], "ref": INC.ref_of(h), "what": _type_label(lead.get("hazard_type"), lang), "place": place_of(h, lang),
                        "sent": h.get("created_at") or "", "level": None, "kind": "road", "joined": lead["id"] != h["id"],
                        "gn_note": translate_text(lead.get("gn_note"), lang)["text"] if lead.get("gn_note") else "",
                        "reason": translate_text(lead.get("dismiss_reason"), lang)["text"] if lead.get("status") == "dismissed" else "",
                        "track": _track({**lead, "created_at": h.get("created_at")}, lang)})
    out.sort(key=lambda x: x["sent"], reverse=True)
    for x in out:
        x["sent"] = words.nice_time(x["sent"])
    return out[:20]


@app.get("/api/my_reports")
def my_reports(lang: str = "en", authorization: str | None = Header(None)):
    u = _resident(authorization)
    if not u:
        return []
    mine = sorted([r for r in load_reports() if r.get("reported_by") == u["id"]],
                  key=lambda r: r.get("taken_at", ""), reverse=True)[:8]
    latest_of = latest_by_spot(load_reports())
    alerts = {a["id"]: a for a in list_alerts()}
    out = []
    for r in mine:
        status = r.get("status", "new")
        item = {"id": r["id"], "ref": INC.ref_of(r), "cs": INC.citizen_status(r), "info_request": r.get("info_request"),
                "history": [{"at": words.nice_time(h["at"]), "action": h["action"], "by": h.get("by", ""),
                             "note": translate_text(h.get("note"), lang)["text"] if h.get("note") and h["action"] != "info_answered" else h.get("note", "")}
                            for h in r.get("history", [])],
                "level": r.get("level"), "place": place_of(r, lang),
                "at": words.nice_time(r.get("taken_at")), "status": status, "kind": r.get("kind", "report"),
                "status_text": tr("rs_" + status, lang), "lines": [], **_assessment_part(r, lang),
                "lat": r.get("lat"), "lng": r.get("lng"), "spot_id": r.get("spot_id")}
        due = next_check_due(r) if (latest_of.get(r.get("spot_id")) or {}).get("id") == r.get("id") else None
        if due:
            item["next_photo_at"] = due
            item["next_photo_text"] = words.nice_time(due)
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
            item["return"] = {"by": ret.get("by", ""), "at": words.nice_time(ret.get("at")), "note": t["text"],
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

CHAT_LIMIT = int(os.getenv("GEOCRACK_CHAT_PER_HOUR", "40"))       # questions an hour from one phone


@app.post("/api/chat")
async def chat(req: Request, authorization: str | None = Header(None), x_device: str | None = Header(None)):
    from core.assistant import ask, without_ai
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
    key = b.get("question_key") or None
    who = (ctx.get("user") or {}).get("id") or ctx.get("officer_name") or T.device_key(x_device, _ip(req))
    if not T.allow(f"chat:{who}", CHAT_LIMIT, 3600):           # each question costs money; the app's own data is free
        return {"question": q, "answer": await asyncio.to_thread(without_ai, role, lang, ctx, key)}
    history = [{"role": h["role"], "text": str(h.get("text", ""))[:2000]}
               for h in (b.get("history") or [])[-8:] if h.get("role") in ("user", "model")]
    # In a thread: an answer takes seconds, and the server must go on taking emergency reports meanwhile.
    return {"question": q, "answer": await asyncio.to_thread(ask, role, q, lang, ctx, history, key)}


# ---------- map ----------

_MAP_CACHE: dict = {}


def _ds_layer() -> dict:
    from core.geo import _ds_shapes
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
    from core.geo import ds_centres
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


# ---------- emergency: "it is happening now" ----------

def _run_sos_check(job, report_id, image, mime):
    """After the GN has already been alerted: let Gemini describe the photo for the GN.
    This never changes the level (the resident's emergency stays Level 3 until the GN decides)."""
    _step(job, "pstep_received")
    if image:
        try:
            from core import ai
            signs = ai.check_signs(image, mime)
            update_report(report_id, signs=signs)
        except Exception:
            pass
    for s_ in job["steps"]:
        s_["done"] = True
    return {"id": report_id}


SOS_JOIN_MINUTES = 10


def _recent_sos(device: str | None, user: dict | None) -> dict | None:
    if not (device or user):
        return None
    cutoff = (datetime.now() - timedelta(minutes=SOS_JOIN_MINUTES)).isoformat(timespec="seconds")
    mine = [r for r in load_reports() if r.get("kind") == "sos" and (r.get("taken_at") or "") >= cutoff
            and ((device and r.get("device") == device) or (user and r.get("reported_by") == user["id"]))]
    return max(mine, key=lambda r: r.get("taken_at", "")) if mine else None


@app.post("/api/sos")
async def sos(photo: UploadFile | None = File(None), note: str = Form(""), lang: str = Form("si"),
              lat: float | None = Form(None), lng: float | None = Form(None), spot_id: str | None = Form(None),
              address: str = Form(""), contact_phone: str = Form(""), recaptcha: str = Form(""),
              request: Request = None, x_device: str | None = Header(None),
              authorization: str | None = Header(None)):
    """Emergency: the GN is alerted at once, before any AI check. Fixed rule, not AI:
    a resident saying the ground is moving now = Level 3 until the GN decides.
    Never refused: no account needed, no limit. The same device pressing it again within
    10 minutes is joined to its first emergency instead of alerting the GN twice."""
    from core.alerts import raise_sos
    w = _where(lat, lng, spot_id, lang)
    user = _resident(authorization)
    image = await photo.read() if photo else b""
    device = T.device_key(x_device, _ip(request))
    again = _recent_sos(device, user)
    if again:
        return {"id": again["id"], "ref": INC.ref_of(again), "alert": again.get("gn_alert_id"), "gn_line": w["gn_line"],
                "place": place_of(again, lang), "safe_places": centres_near(w["lat"], w["lng"]),
                "hospitals": hospitals_link(w["lat"], w["lng"]), "job": None, "already_sent": True}
    now = datetime.now().isoformat(timespec="seconds")
    gn = w["gn"] or {}
    report = {
        "id": "r-" + uuid.uuid4().hex[:6], "kind": "sos", "spot_id": w["spot_id"], "place": w["place"],
        "lat": w["lat"], "lng": w["lng"], "taken_at": now, "level": "red",
        "reasons": ["Resident reported an emergency: ground moving / slope failing now"],
        "officer_summary": "EMERGENCY from resident. " + (note.strip() or ""),
        "note": note.strip(), "language": lang, "status": "new", "address_note": _clean_address(address),
        "gn": gn.get("gn"), "ds": gn.get("ds"), "district": gn.get("district"),
        "names_local": {k: gn.get(k) for k in ("gn_si", "gn_ta", "ds_si", "ds_ta", "district_si", "district_ta")},
        "reported_by": (user or {}).get("id"), "reporter_home_gn": (user or {}).get("home_gn"),
        "photo_path": save_photo(image, w["spot_id"]) if image else None,
        # Not an AI result: an emergency is Level 3 by a fixed rule until the GN decides.
        "assessment_status": A.EMERGENCY, "assessment_source": A.RESIDENT_SOS,
        "verification_status": A.PENDING_REVIEW,
        **_trust_fields(image or None, user, device, recaptcha, "sos", _contact(contact_phone)),
    }
    report["level_history"] = A.first_history(report)
    save_report(report)                       # saved first: a failed alert can never lose the SOS
    try:
        alert = raise_sos(report)
        update_report(report["id"], gn_alert_id=alert["id"])
    except Exception as e:
        alert = {"id": None}
        A.queue_red_alert(report, str(e), kind="sos_alert")
    jid = _job(_run_sos_check, report["id"], image, photo.content_type if photo else "") if image else None
    _web_check_later("report", report["id"], image)
    safe = centres_near(w["lat"], w["lng"])
    return {"id": report["id"], "ref": INC.ref_of(report), "alert": alert["id"], "gn_line": w["gn_line"], "place": place_of(report, lang),
            "safe_places": safe, "hospitals": hospitals_link(w["lat"], w["lng"]), "job": jid}


# ---------- conditions: rain, wind, river flood, cyclone (free forecasts, not official warnings) ----------

@app.get("/api/conditions")
def conditions(lat: float, lng: float, lang: str = "en", demo: bool = False):
    from core import conditions as C
    rw = C.rain_and_wind(lat, lng)
    if demo and not rw:          # the video works without internet
        rw = {"rain_past_24h": 160.0, "rain_next_24h": 95.0, "rain_next_48h": 140.0, "gust_max_24h": 62,
              "hourly_next": [2, 3, 6, 8, 9, 7, 5, 4, 4, 3, 3, 4, 5, 6, 5, 4, 3, 2, 2, 1, 1, 1, 2, 2],
              "gust_hourly_next": [40, 44, 52, 58, 62, 60, 55, 50, 48, 45, 44, 46, 50, 54, 52, 48, 44, 40, 38, 35, 34, 33, 34, 36]}
    if demo and rw:              # demo swaps ONLY the rain that has fallen: Cyclone Ditwah's wettest day at this spot
        from core.rainfall import get_ditwah_rainfall
        try:
            dw = C._cached(("ditwah", round(lat, 2), round(lng, 2)), 86400, lambda: get_ditwah_rainfall(lat, lng))
        except Exception:
            dw = None
        if dw and dw.get("rain_24h") is not None:
            rw = {**rw, "rain_past_24h": dw["rain_24h"], "rain_mode": "ditwah"}
    fl = C.flood(lat, lng)
    tc = C.cyclone()
    return {"rain": rw, "flood": fl, "cyclone": tc, "official": C.OFFICIAL,
            "rain_level": (3 if rw and rw["rain_past_24h"] >= 150 else 2 if rw and rw["rain_past_24h"] >= 100
                           else 1 if rw and rw["rain_past_24h"] >= 75 else 0) if rw else None}


# ---------- warnings in effect: official (Met Dept, Irrigation, DMC) + GeoCrack forecast alerts ----------

def _forecast_alerts(c: dict, lang: str, L: dict) -> list[dict]:
    """Alerts GeoCrack works out itself from the free forecasts. Always labelled 'not official'."""
    out = []
    rw, fl = c.get("rain"), c.get("flood")
    if rw and rw.get("rain_next_24h", 0) >= 100:
        out.append({"id": "f-rain", "hazard": "heavy_rain", "level": "red" if rw["rain_next_24h"] >= 150 else "amber",
                    "official": False, "title": L["haz_heavy_rain"],
                    "summary": L["fc_heavy_rain"].replace("{mm}", str(round(rw["rain_next_24h"]))),
                    "source": "Open-Meteo forecast", "source_url": "https://open-meteo.com/en/docs"})
    if False and fl and fl.get("level") in ("high", "raised"):   # flood: government sources only (Irrigation Dept / DMC / Met)
        out.append({"id": "f-flood", "hazard": "flood", "level": "red" if fl["level"] == "high" else "amber",
                    "official": False, "title": L["haz_flood"],
                    "summary": L[f"flood_{fl['level']}"].replace("{x}", str(fl["ratio"])).replace("{day}", fl["peak_day"]),
                    "source": "Open-Meteo Flood API (GloFAS river model)", "source_url": "https://open-meteo.com/en/docs/flood-api"})
    if rw and rw.get("gust_max_24h", 0) >= 60:
        out.append({"id": "f-wind", "hazard": "strong_wind", "level": "red" if rw["gust_max_24h"] >= 80 else "amber",
                    "official": False, "title": L["haz_strong_wind"],
                    "summary": L["fc_wind"].replace("{kmh}", str(round(rw["gust_max_24h"]))),
                    "source": "Open-Meteo forecast", "source_url": "https://open-meteo.com/en/docs"})
    for e in []:   # cyclone: government sources only (Department of Meteorology / DMC), not GDACS
        out.append({"id": f"f-tc-{e['name']}", "hazard": "cyclone", "level": {"Red": "red", "Orange": "amber"}.get(e["alert"], "yellow"),
                    "official": False, "title": f"{L['haz_cyclone']}: {e['name']}", "summary": e["title"],
                    "source": "GDACS", "source_url": e["link"]})
    return out


_NAMES: dict = {}


def _official_names(lang: str) -> dict:
    """Official Sinhala/Tamil names of provinces, districts and DS divisions (Survey Department)."""
    if lang == "en":
        return {}
    if lang not in _NAMES:
        from core.geo import places_tree
        m = {}
        for p in places_tree()["provinces"]:
            m[("p", p["en"].lower())] = p.get(lang) or p["en"]
            for d in p["districts"]:
                m[("d", d["en"].lower())] = d.get(lang) or d["en"]
                for x in d["ds"]:
                    m[("s", x["en"].lower())] = x.get(lang) or x["en"]
        _NAMES[lang] = m
    return _NAMES[lang]


@app.get("/api/warnings")
def warnings(lat: float, lng: float, lang: str = "en", demo: bool = False, fresh: bool = False):
    """Warnings for this place (official first, then GeoCrack forecast alerts) and all official ones in Sri Lanka."""
    from core import official_warnings as OW
    L = labels(lang)
    place = find_gn(lat, lng)
    res = OW.current(fresh=fresh, demo=demo)
    local = _official_names(lang)
    def card(it):
        a = it.get("areas") or {}
        names = [local.get(("p", x.lower()), x) for x in a.get("provinces", [])] + \
                [local.get(("d", x.lower()), x) for x in a.get("districts", [])] + \
                [local.get(("s", x.lower()), x) for x in a.get("ds", [])] + a.get("river_basins", [])
        own = (it.get("i18n") or {}).get(lang) or {}           # the issuer's own text in this language
        title = own.get("title") or (it["title"] if lang == "en" else translate_text(it["title"], lang)["text"])
        summary = own.get("summary") or (it["summary"] if lang == "en" else translate_text(it["summary"], lang)["text"])
        out = {k: v for k, v in it.items() if k != "i18n"}
        return {**out, "official": True, "title": title, "summary": summary,
                "advice": own.get("advice") or (it.get("advice") or [] if lang == "en" else []),
                "areas_text": ", ".join(names) or it.get("area_text", ""),
                "translated": lang != "en" and not (own.get("title") and own.get("summary"))}
    all_ = [card(it) for it in res["items"]]
    here = [w for w, it in zip(all_, res["items"]) if OW.applies(it, place)]
    c = conditions(lat, lng, lang, demo)
    order = {"red": 0, "amber": 1, "yellow": 2, "advisory": 3}
    here.sort(key=lambda w: order.get(w["level"], 4))
    return {"here": here, "forecast": _forecast_alerts(c, lang, L), "all": sorted(all_, key=lambda w: order.get(w["level"], 4)),
            "ok": res["ok"], "pending": bool(res.get("pending")), "source": res.get("source", ""), "checked": time.strftime("%H:%M", time.localtime(res["checked_at"])) if res.get("checked_at") else "",
            "place": {k: place.get(k) for k in ("province", "district", "ds", "gn")}}


# ---------- closed roads: GN-verified reports + roads in the news (not verified) ----------

@app.get("/api/closed_roads")
def closed_roads(lang: str = "en", district: str = "", lat: float | None = None, lng: float | None = None,
                 news: bool = True):
    verified = hz.public_hazards()
    if lat is not None:
        from core.geo import distance_km
        for h in verified:
            h["km"] = distance_km(lat, lng, h["lat"], h["lng"]) if h.get("lat") is not None else None
        verified.sort(key=lambda h: h["km"] if h.get("km") is not None else 1e9)
    out = {"verified": [_hazard_card(h, lang) for h in verified], "news": [], "news_ok": True}
    if news and os.getenv("GEOCRACK_ROAD_NEWS", "1") == "1":
        from core.road_news import road_news
        r = road_news("Sri Lanka")          # whole island; the person's own district first
        out["news_ok"] = r["ok"]
        out["news_checked"] = time.strftime("%H:%M", time.localtime(r["checked_at"])) if r.get("checked_at") else ""
        for it in r["items"]:
            if it.get("gn_decision") == "not_true" or it.get("status") == "reopened":
                continue
            if it.get("gn_decision") == "confirmed":
                continue      # it is already in the verified list
            out["news"].append({**it, "here": bool(district) and district.lower() in (it.get("district", "") + " " + it.get("place", "") + " " + it.get("road", "")).lower(),
                                "title": translate_text(it["title"], lang)["text"],
                                "cause_text": _type_label({"landslide": "mud_or_landslide_debris", "flood": "flood_water",
                                                           "fallen_tree": "fallen_tree", "rockfall": "rocks_or_rockfall"}
                                                          .get(it.get("cause")), lang),
                                "status_text": _blk_label("completely_blocked" if it.get("status") == "closed"
                                                          else "one_lane_blocked", lang)})
    out["news"].sort(key=lambda n: not n["here"])
    return out


@app.get("/api/officer/road_news")
def officer_road_news_list(district: str, lang: str = "en", fresh: bool = False, authorization: str | None = Header(None)):
    _officer(authorization)
    from core.road_news import road_news
    r = road_news(district, fresh=fresh)
    return {"ok": r["ok"], "items": [{**it, "title": translate_text(it["title"], lang)["text"]} for it in r["items"]
                                     if not it.get("gn_decision")]}


@app.post("/api/officer/road_news/{item_id}/{decision}")
async def officer_road_news(item_id: str, decision: str, req: Request, authorization: str | None = Header(None)):
    """GN: 'confirm' a news item (it becomes a verified road hazard) or mark it 'not_true'."""
    o = _officer(authorization)
    b = await req.json()
    from core.road_news import mark
    if decision not in ("confirm", "not_true"):
        raise HTTPException(404, "unknown decision")
    it = mark(b.get("district", ""), item_id, "confirmed" if decision == "confirm" else "not_true", o["name"])
    if not it:
        raise HTTPException(404, "no item")
    if decision == "confirm":
        items = hz._load()
        now = datetime.now().isoformat(timespec="seconds")
        cause = {"landslide": "mud_or_landslide_debris", "flood": "flood_water", "fallen_tree": "fallen_tree",
                 "rockfall": "rocks_or_rockfall"}.get(it.get("cause"), "other")
        items.append({"id": "h-" + uuid.uuid4().hex[:6], "lat": b.get("lat"), "lng": b.get("lng"), "road": it["road"],
                      "gn": None, "ds": None, "district": it.get("district"), "hazard_type": cause,
                      "place": ", ".join(x for x in [it.get("place"), it.get("district")] if x),
                      "blockage": "completely_blocked" if it.get("status") == "closed" else "one_lane_blocked",
                      "ai": {}, "note": f"{it['title']} ({it.get('source')})", "source_url": it.get("source_url"),
                      "from_news": it["id"], "status": "verified", "verified_by": o["name"],
                      "history": [{"at": now, "status": "verified", "by": o["name"]}],
                      "created_at": now, "updated_at": now})
        hz._save(items)
    return {"ok": True}


# ---------- GN officer ----------

def _officer_for(authorization: str | None, item: dict | None) -> dict:
    """An officer may only open or change items in their own GN division."""
    o = _officer(authorization)
    mine = item is None or _in_gn(item, o["gn"])
    if not mine:
        raise HTTPException(403, "not_your_gn")
    return o


def _in_gn(item: dict, officer_gn: str | None) -> bool:
    if officer_gn in (None, "", words.ALL):
        return True
    gn = item.get("gn") or item.get("gn_division")
    if not gn and item.get("spot_id") in SPOTS:
        gn = SPOTS[item["spot_id"]]["gn_division"]
    if not gn and item.get("lat") is not None and item.get("lng") is not None:
        gn = find_gn(item["lat"], item["lng"]).get("gn")     # place it by its location
    return gn == officer_gn


SENT: dict[str, dict] = {}     # messages sent this session (shown to the GN)
REMINDED: set[str] = set()
RAIN_WATCH: dict[str, list] = {}


@app.get("/api/officer/gn_options")
def officer_gn_options():
    return gn_tree()


def _span(hours, lang: str) -> str:
    """"510 hours" is hard to read; from two days on, say days."""
    h = int(hours or 0)
    return f"{h // 24} {tw('w_days', lang)}" if h >= 48 else f"{h} {tr('hours_short', lang)}"


@app.get("/api/officer/dashboard")
def dashboard(lang: str = "en", authorization: str | None = Header(None)):
    from core.ai import budget as ai_budget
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
    # A false alarm that warned nobody needs no "you may go home" decision. If people were warned, it always does.
    warned = {rid for a in list_alerts() if a.get("status") == "confirmed" for rid in (a.get("report_ids") or [a.get("report_id")])}
    returns = [r for r in reports if r.get("level") == "red" and r.get("status", "new") != "new"
               and not r.get("return_allowed") and r.get("id") not in alerted
               and (not r.get("dismissed") or r.get("id") in warned)]
    active = [r for r in reports if r.get("status", "new") not in ("closed", "fixed")]

    todo = []

    def add(kind, id_, level, head, place, lines, **more):
        """One case in the officer's queue: what it is, where, and one short fact per line."""
        lines, head = [str(x) for x in lines if x], head[:1].upper() + head[1:]
        todo.append({"kind": kind, "id": id_, "level": level, "head": head, "place": place, "lines": lines,
                     "title": " · ".join(x for x in (head, place) if x), "sub": " · ".join(lines), **more})

    A.retry_queue()      # deliver anything that was queued while delivery was down
    seen = set()
    for n in A.inbox(lambda n: _in_gn(n, o["gn"])):
        r = by_id.get(n["report_id"])
        if n.get("done_at") or not r or not A.needs_manual(r) or r["id"] in seen:
            continue
        seen.add(r["id"])
        add("manual", r["id"], r.get("level") or "amber", tw("as_new_manual", lang), place_of(r, lang),
            [tw("as_status_text", lang)], at=words.nice_time(r.get("taken_at")), ref=INC.ref_of(r))
    for a in open_alerts:
        ids = a.get("report_ids") or [a.get("report_id")]
        rep = by_id.get(ids[-1], {}) if ids else {}
        people = residents_in(a.get("gn_division", ""))
        sos = a.get("kind") == "sos"
        add("alert", a["id"], "red", labels(lang)["web_sos_alert"] if sos else tr("level_red", lang).split(" - ")[-1], place_of(rep or a, lang),
            [_first_reason(rep, a, lang)], at=words.nice_time(a.get("created_at")), sos=sos, ref=INC.ref_of(rep) if rep else "",
            phone=rep.get("contact_phone") or "", report_id=rep.get("id"), safe_places=centres_near(rep.get("lat"), rep.get("lng")), households=len(people))
    for r in sorted(reports, key=lambda r: r.get("taken_at", ""), reverse=True):
        if not r.get("growth_check") or r.get("assessment_source") == A.MANUAL or r["id"] in alerted \
                or r.get("status", "new") in ("closed", "fixed"):
            continue
        before = max((x for x in reports if x.get("spot_id") == r.get("spot_id") and x.get("photo_path")
                      and x.get("taken_at", "") < r.get("taken_at", "")), key=lambda x: x["taken_at"], default=None)
        add("growth", r["id"], "amber", tw("gr_head", lang), place_of(r, lang),
            [tw("gr_line", lang).replace("{mm}", f"{(r.get('rain') or {}).get('rain_24h') or 0:.0f}")],
            at=words.nice_time(r.get("taken_at")), ref=INC.ref_of(r), before_id=before and before["id"], before_at=before and before["taken_at"],
            phone=r.get("contact_phone") or "")
    for h in road_todo:
        c = _hazard_card(h, lang)
        note = translate_text(h.get("note"), lang)["text"] if h.get("note") else ""
        c = {**c, "checks": _checks(h, lang), "ref": INC.ref_of(h), "at": h.get("created_at"), "phone": h.get("contact_phone")}
        ev = translate_text((h.get("ai") or {}).get("evidence"), lang)["text"] if (h.get("ai") or {}).get("evidence") else ""
        add("road", h["id"], "road", c["type"], c["road"] or c["place"], [c["blockage_text"]], at=c["created"],
            manual_needed=A.needs_manual(h), hazard=c, note=note, evidence=ev)
    for v in visits:
        add("visit", v["report_id"], "red", tr("visit_needed", lang), place_of(by_id.get(v["report_id"], v), lang), [], at=words.nice_time(v.get("taken_at")))
    for r in returns:
        add("return", r["id"], "green", tr("waiting_return", lang), place_of(r, lang), [tr("rs_" + r.get("status", "new"), lang)], at=words.nice_time(r.get("taken_at")))
    for ov in overdue:
        rs = [r for r in reports if r.get("spot_id") == ov.get("spot_id")]
        last = max(rs, key=lambda r: r.get("taken_at", "")) if rs else ov
        key = f"remind_{ov.get('spot_id')}"
        add("overdue", ov.get("spot_id"), ov.get("last_level", "amber"),
            f"{tr('overdue_by', lang)} {_span(ov.get('hours_overdue', 0), lang)}", place_of(last, lang),
            [tr("level_" + str(ov.get("last_level", "")), lang)], reminded=key in REMINDED)
    for p in RAIN_WATCH.get(o["gn"], []):
        add("rain", p.get("spot_id"), "rain", f"{tr('forecast_24h', lang)}: {p['forecast_24h']:.0f} mm", p["place"], [])

    try:
        from core.nbro_feed import bulletin_status
        bs = bulletin_status()
    except Exception:
        bs = {}
    bulletin = {"available": bool(bs.get("available")), "valid": bool(bs.get("valid")),
                "message_id": bs.get("message_id", ""), "valid_to": words.nice_time(bs.get("valid_to")),
                "counts": {lvl: sum(1 for r in bs.get("levels", []) if int(r.get("level", 0)) == lvl)
                           for lvl in (3, 2, 1)}}

    # Level 3 alerts and emergencies first, then a crack the AI thinks grew in heavy rain, then the rest as listed.
    todo.sort(key=lambda x: {"alert": 0, "growth": 1}.get(x["kind"], 2))
    rows = sorted(sorted(reports, key=lambda r: r.get("taken_at", ""), reverse=True),
                  key=lambda r: LEVEL_ORDER.get(r.get("level", ""), 4))
    return {
        "officer": o,
        "gn_label": tr("all_divisions", lang) if o["gn"] in (None, "", words.ALL) else o["gn"],
        "metrics": {"needs_action": len(open_alerts) + len(road_todo) + len(overdue) + len(visits) + len(returns) + len(seen)
                    + sum(x["kind"] == "growth" for x in todo),
                    "red": sum(r.get("level") == "red" for r in active),
                    "amber": sum(r.get("level") == "amber" for r in active),
                    "yellow": sum(r.get("level") == "yellow" for r in active),
                    "roads": len(road_todo) + len(road_open), "roads_new": len(road_todo)},
        "todo": todo,
        "ai_budget": ai_budget(),
        "bulletin": bulletin,
        "reports": [{"id": r["id"], "level": r.get("level"), "place": place_of(r, lang),
                     "district": district_name(r.get("district", ""), lang, r),
                     "at": words.nice_time(r.get("taken_at")), "mm": (r.get("rain") or {}).get("rain_24h", 0) or 0,
                     "status": r.get("status", "new"), "has_photo": bool(r.get("photo_path"))} for r in rows],
        "hazards": [_hazard_card(h, lang) for h in sorted(hazards, key=lambda h: h.get("updated_at", ""), reverse=True)],
        "sent": list(SENT.values()),
    }


def _checks(h: dict, lang: str) -> dict:
    """What the officer can weigh before deciding: both AI opinions, how many phones saw it, rain, NBRI and reports nearby."""
    tx = lambda v: translate_text(v, lang)["text"] if v else ""

    def view(x: dict | None) -> dict | None:
        if not x or x.get("ai_unavailable") or x.get("failed") or not x.get("hazard_type"):
            return None
        if not x.get("image_usable", True):
            return {"sees": tw("chk_unseen", lang), "none": True, "confidence": None, "evidence": tx(x.get("evidence"))}
        return {"sees": tw("chk_none", lang) if x["hazard_type"] == "none" else _type_label(x["hazard_type"], lang),
                "none": x["hazard_type"] == "none", "confidence": x.get("confidence"), "evidence": tx(x.get("evidence"))}
    second, ev, web = h.get("second"), h.get("evidence") or {}, h.get("web_check") or {}
    return {"source": h.get("source") or "resident", "phones": max(len(h.get("devices") or []) - len(h.get("joined_web") or []), 1), "joined_web": len(h.get("joined_web") or []), "sightings": h.get("sightings") or 1,
            "gemini": view(h.get("ai")), "gemini_state": h.get("assessment_status"), "roar": view(second), "roar_on": ROAR.is_on(),
            "roar_failed": bool((second or {}).get("failed")), "agrees": (second or {}).get("agrees") or "", "doubt": bool(h.get("doubt")),
            "test_run": bool(h.get("test_run")), "rain": ev.get("rain"), "nbri": ev.get("nbri"), "nearby": ev.get("nearby"),
            "agent_note": tx(ev.get("note")), "web_checked": bool(web) and not web.get("error"), "web_found": (web.get("full") or 0) + (web.get("partial") or 0)}


@app.get("/api/officer/pulse")
def officer_pulse(authorization: str | None = Header(None)):
    """A short fingerprint of everything in the officer's queue. The screen asks every 3 seconds and loads the full
    list only when it changed, so a new report shows up at once without heavy traffic."""
    o = _officer(authorization)
    mine = lambda x: _in_gn(x, o["gn"])
    parts = [[h["id"], h["status"], h.get("updated_at"), h.get("sightings"), bool(h.get("second")), bool(h.get("evidence")), h.get("doubt"), bool(h.get("web_check")), len(h.get("joined_web") or [])]
             for h in hz.list_hazards() if mine(h)]
    parts += [[a["id"], a.get("status")] for a in list_alerts() if mine(a)]
    parts += [[r.get("id"), r.get("status"), r.get("level"), r.get("assessment_status"), len(r.get("history") or [])] for r in load_reports() if mine(r)]
    return {"v": hashlib.sha256(json.dumps(parts, default=str).encode()).hexdigest()[:16]}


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
    o = _officer_for(authorization, next((a for a in list_alerts() if a["id"] == aid), None))
    b = await req.json()
    a = next((x for x in list_alerts() if x["id"] == aid), {})
    safe_place = str(b.get("safe_place", "")).strip()
    if INC.is_demo_shelter(safe_place):                      # an example must never be where people are sent
        raise HTTPException(400, "demo_shelter")
    sent = confirm_alert(aid, o["name"], safe_place=safe_place) or []
    SENT[aid] = {"place": a.get("place", ""), "messages": _sent_lines(sent)}
    pushed = _push_confirmed(a)
    return {"sent": len(sent), "pushed": pushed.get("sent", 0)}


def _push_confirmed(alert: dict) -> dict:
    """Phones saved for this GN division get the confirmed warning, each in its own language.
    Only after the GN confirms, like the SMS. A push failure never stops the confirmation."""
    gn = alert.get("gn_division") or ""
    if not (gn and PUSH.is_on()):
        return {"sent": 0}
    from core.messages import area_alert_message
    rep_ = next((r for r in load_reports() if r.get("id") in set(alert.get("report_ids") or [alert.get("report_id")])), alert)
    try:
        return PUSH.send(PUSH.subscribers(lambda x: (x.get("gn") or "").lower() == gn.lower()),
                         lambda lang: ("GeoCrack", area_alert_message(lang, place_of(rep_, lang))))
    except Exception as e:
        print("push failed:", e, flush=True)
        return {"sent": 0, "error": str(e)[:120]}


@app.post("/api/officer/alerts/{aid}/dismiss")
async def api_dismiss(aid: str, req: Request, authorization: str | None = Header(None)):
    o = _officer_for(authorization, next((a for a in list_alerts() if a["id"] == aid), None))
    b = await req.json()
    why = str(b.get("reason", "")).strip()
    if not why:
        raise HTTPException(400, "dismiss_reason")
    dismiss_alert(aid, o["name"], why)
    return {"ok": True}


@app.post("/api/officer/hazards/{hid}/{action}")
async def api_hazard(hid: str, action: str, req: Request, authorization: str | None = Header(None)):
    o = _officer_for(authorization, hz.get(hid))
    if not hz.get(hid):
        raise HTTPException(404, "no hazard")
    b = await req.json()
    if action == "verify":
        h = hz.verify_hazard(hid, o["name"], b.get("blockage") if b.get("blockage") in hz_BLOCKAGES else None)
        threading.Thread(target=_road_confirmed, args=(h,), daemon=True).start()
    elif action == "dismiss":
        if not str(b.get("reason", "")).strip():
            raise HTTPException(400, "dismiss_reason")
        hz.dismiss_hazard(hid, o["name"], b["reason"].strip())
    elif action == "clearing":
        hz.start_clearing(hid, o["name"], str(b.get("team", "")).strip()[:80])
    elif action == "cleared":
        hz.mark_cleared(hid, o["name"], str(b.get("note", "")).strip())
    else:
        raise HTTPException(404, "unknown action")
    return {"ok": True}


@app.post("/api/officer/reports/{rid}/status")
async def api_status(rid: str, req: Request, authorization: str | None = Header(None)):
    o = _officer_for(authorization, next((r for r in load_reports() if r.get("id") == rid), None))
    b = await req.json()
    if b.get("status") not in STATUSES:
        raise HTTPException(400, "bad status")
    update_report(rid, status=b["status"])
    return {"ok": True}


@app.post("/api/officer/reports/{rid}/allow_return")
async def api_return(rid: str, req: Request, authorization: str | None = Header(None)):
    o = _officer_for(authorization, next((r for r in load_reports() if r.get("id") == rid), None))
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
    o = _officer(authorization)
    if not any(_in_gn(r, o["gn"]) for r in load_reports() if r.get("spot_id") == spot_id):
        raise HTTPException(403, "not_your_gn")
    REMINDED.add(f"remind_{spot_id}")      # SIMULATED: a real app would send an SMS here
    return {"ok": True}


@app.get("/api/officer/reports/{rid}")
def api_report_details(rid: str, lang: str = "en", authorization: str | None = Header(None)):
    o = _officer_for(authorization, next((r for r in load_reports() if r.get("id") == rid), None))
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
        "id": rid, "level": r.get("level"), "place": place_of(r, lang), "at": words.nice_time(r.get("taken_at")),
        "has_photo": bool(r.get("photo_path")),
        "previous": {"id": prev["id"], "at": words.nice_time(prev.get("taken_at"))} if prev else None,
        "summary": view.get("summary") or {}, "note": view.get("note"),
        "reasons": view.get("reasons") or r.get("reasons") or [],
        "crack": f"{crack['change'].replace('_', ' ')} · {crack.get('evidence', '')}" if crack.get("change") else "",
        "visitor_from": r.get("reporter_home_gn") if r.get("reporter_home_gn") and r.get("reporter_home_gn") != r.get("gn") else "",
        "rain_24h": rain.get("rain_24h", 0) or 0, "rain_72h": rain.get("rain_72h", 0) or 0,
        "rain_source": words.rain_source(rain.get("source"), lang),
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


RAIN_LINES = ((150, 3), (100, 2), (75, 1))          # NBRI's rain lines: urgent, act, watch


def _gn_ds(gn_name: str) -> tuple[str, str] | None:
    """(district, DS) of a GN division by name, from the GN boundary file."""
    from core.geo import gn_tree
    for district, dss in gn_tree().items():
        for ds, gns in dss.items():
            if gn_name in gns:
                return district, ds
    return None


@app.get("/api/officer/rain_divisions")
def api_rain_divisions(demo: bool = False, lang: str = "en", authorization: str | None = Header(None)):
    """Rain watch list for every DS division, updated by itself (no button). A forecast, not an NBRI warning:
    it only helps the officer get ready. Divisions with open crack reports come first within each level."""
    o = _officer(authorization)
    mode = "ditwah" if demo else "live"
    rows = _rain(mode)
    open_reports: dict = {}
    for r in load_reports():
        if r.get("status", "new") not in ("closed", "fixed") and r.get("ds"):
            k = ((r.get("district") or "").lower(), r["ds"].lower())
            open_reports[k] = open_reports.get(k, 0) + 1
    out = []
    for r in rows:
        mm = r.get("rain_24h") if mode == "ditwah" else r.get("forecast_24h")
        if mm is None:
            continue
        lvl = next((n for line, n in RAIN_LINES if mm >= line), 0)
        out.append({"ds_en": r["ds"], "district_en": r["district"], "mm": round(mm), "level": lvl,
                    "open_reports": open_reports.get((r["district"].lower(), r["ds"].lower()), 0)})
    out.sort(key=lambda x: (-x["level"], -(x["open_reports"] > 0), -x["mm"]))
    mine = None
    if o["gn"] != "__all__":
        where = _gn_ds(o["gn"])
        if where:
            mine = next((x for x in out if x["district_en"].lower() == where[0].lower() and x["ds_en"].lower() == where[1].lower()), None)
            out = [x for x in out if x["district_en"].lower() == where[0].lower()]     # their district only
    named = lambda x: {**x, "ds": place_name(x["ds_en"], lang), "district": district_name(x["district_en"], lang)}
    return {"mode": mode, "available": bool(rows), "rows": [named(x) for x in out if x["level"] > 0],
            "mine": named(mine) if mine else None,
            "divisions": len(rows), "checked": datetime.now().strftime("%H:%M")}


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


# ================= GeoCrack v2: incident board, citizen timeline, help, notices, shelters, trip =================
from core import incidents as INC  # noqa: E402

CATEGORY_OF = {"sos": "cat_sos", "assist": "cat_assist", "report": "cat_crack"}


def _incident_card(item: dict, lang: str, kind: str) -> dict:
    """One card for the GN board (report, emergency or help request)."""
    rain = (item.get("rain") or {}).get("rain_24h")
    signs = (item.get("signs") or {}).get("signs") or []
    title_key = {"sos": "web_sos_alert", "assist": f"as_{item.get('assist_type', 'other')}"}.get(kind)
    L = labels(lang)
    title = L.get(title_key, "") if title_key else (words.signs_text(signs[:2], lang) if signs else L["cat_crack"])
    people = item.get("people") if kind == "assist" else None
    if kind != "assist" and item.get("gn"):
        try:
            people = len(residents_in(item["gn"]))
        except Exception:
            people = None
    return {"id": item["id"], "ref": INC.ref_of(item), "kind": kind, "category": L[CATEGORY_OF[kind]],
            "title": title or L[CATEGORY_OF[kind]], "level": item.get("level") or "amber",
            "place": place_of(item, lang), "gn": item.get("gn") or "", "district": item.get("district") or "",
            "stage": INC.stage_of(item), "at": words.nice_time(item.get("taken_at")), "at_iso": item.get("taken_at"),
            "has_photo": bool(item.get("photo_path")), "households": people,
            "assigned": item.get("assigned_to"), "info_pending": bool(item.get("info_request") and not item["info_request"].get("answered")),
            "rain_24h": rain, "lat": item.get("lat"), "lng": item.get("lng"),
            "alert_id": item.get("gn_alert_id"), "return_allowed": bool(item.get("return_allowed")),
            "assessment_status": item.get("assessment_status"), "assessment_source": item.get("assessment_source"),
            "verification_status": item.get("verification_status"), "manual_needed": A.needs_manual(item),
            "address": item.get("address_note") or "", "trust": _trust_card(item)}


def _trust_card(item: dict) -> dict:
    """What the GN sees about who sent it and the photo. Signals only: the GN decides."""
    same = item.get("same_photo_as")
    web = item.get("web_check") or {}
    rec = item.get("device_record") or {}
    score = item.get("recaptcha_score")
    return {"anonymous": bool(item.get("anonymous")), "contact_phone": item.get("contact_phone"),
            "entered_by": item.get("entered_by"), "caller": item.get("caller_name"),
            "same_photo_as": INC.ref_of({"id": same}) if same else None, "same_photo_id": same,
            "web_found": bool(web.get("found")), "web_full": web.get("full", 0), "web_partial": web.get("partial", 0),
            "web_pages": web.get("pages") or [], "web_checked": bool(web) and not web.get("error"),
            "maybe_automated": score is not None and score < T.RECAPTCHA_LOW, "recaptcha_score": score,
            "earlier": rec.get("earlier", 0), "earlier_dismissed": rec.get("dismissed", 0)}


def _board_items(officer_gn: str) -> list[tuple[dict, str]]:
    items = [(r, "sos" if r.get("kind") == "sos" else "report") for r in load_reports() if _in_gn(r, officer_gn)]
    items += [(a, "assist") for a in INC.list_assist() if _in_gn(a, officer_gn)]
    return items


# ---------- Overview: every report in one list (same records the boards use) ----------

@app.get("/api/officer/all_reports")
def all_reports(lang: str = "en", authorization: str | None = Header(None)):
    """Crack reports, SOS, help requests AND road reports in one list. Nothing is copied:
    each row is the original record, so a GN change shows everywhere at once."""
    o = _officer(authorization)
    rows = []
    for it, kind in _board_items(o["gn"]):
        c = _incident_card(it, lang, kind)
        rows.append({"id": it["id"], "open": "incident", "ref": c["ref"], "category": kind,
                     "category_text": c["category"], "title": c["title"], "level": c["level"],
                     "place": c["place"], "gn": c["gn"], "district": c["district"],
                     "at": c["at"], "at_iso": c["at_iso"] or "", "state_text": c["stage"],
                     "assessment_status": it.get("assessment_status"), "assessment_source": it.get("assessment_source"),
                     "verification_status": it.get("verification_status"), "manual_needed": A.needs_manual(it)})
    for h in _my_hazards(o):
        c = _road_card(h, lang)
        rows.append({"id": h["id"], "open": "hazard", "ref": c["ref"], "category": "road",
                     "category_text": tw("cat_road", lang), "title": c["title"], "level": None,
                     "severity_text": c.get("blockage_text") or "", "blockage": h.get("blockage"),
                     "place": c["place"], "gn": h.get("gn") or "", "district": h.get("district") or "",
                     "at": words.nice_time(h.get("created_at")), "at_iso": h.get("created_at") or "",
                     "state_text": c["col"], "road_status": h.get("status"),
                     "assessment_status": h.get("assessment_status"), "assessment_source": h.get("assessment_source"),
                     "verification_status": h.get("verification_status"), "manual_needed": A.needs_manual(h)})
    rows.sort(key=lambda r: r["at_iso"], reverse=True)
    return {"rows": rows}


# ---------- Road hazards board (same idea as the incident board) ----------
ROAD_COLS = ["reported", "verified", "clearing", "closed"]   # news items stay on the residents' closed-roads page only


def _my_hazards(o: dict) -> list[dict]:
    # A hazard made from a news item has no GN; the officer who confirmed it still sees it.
    return [h for h in hz.list_hazards() if _in_gn(h, o["gn"])]


def _road_card(h: dict, lang: str) -> dict:
    c = _hazard_card(h, lang)
    col = "closed" if h.get("status") in ("cleared", "dismissed") else h.get("status", "reported")
    return {**c, "kind": "hazard", "ref": INC.ref_of(h), "col": col,
            "title": f"{c['type']}{' · ' + c['road'] if c['road'] else ''}",
            "at": (h.get("updated_at") or "")[:16].replace("T", " "), "from_news": bool(h.get("from_news")),
            "said": bool(h.get("resident_blockage") or h.get("resident_type")),
            "manual_needed": A.needs_manual(h), "assessment_status": h.get("assessment_status")}


@app.get("/api/officer/road_board")
def road_board(lang: str = "en", authorization: str | None = Header(None)):
    o = _officer(authorization)
    week = (datetime.now() - timedelta(days=7)).isoformat()
    cards = [_road_card(h, lang) for h in _my_hazards(o)
             if h.get("status") not in ("cleared", "dismissed") or (h.get("updated_at") or "") >= week]
    order = {"completely_blocked": 0, "one_lane_blocked": 1, "passable_with_caution": 2}
    cards.sort(key=lambda c: (order.get(c.get("blockage"), 3), c.get("at") or ""))
    return {"cols": ROAD_COLS, "cards": cards}


@app.get("/api/officer/hazard/{hid}")
def hazard_details(hid: str, lang: str = "en", authorization: str | None = Header(None)):
    h = hz.get(hid)
    o = _officer_for(authorization, h)
    if not h:
        raise HTTPException(404, "no hazard")
    ai_ = h.get("ai") or {}
    tx = lambda v: translate_text(v, lang)["text"] if v else ""
    return {**_road_card(h, lang), "checks": _checks(h, lang), "note": tx(h.get("note")), "evidence": tx(ai_.get("evidence")),
            "confidence": ai_.get("confidence"), "dismiss_reason": h.get("dismiss_reason", ""),
            "ai_off": bool(ai_.get("ai_unavailable")), "ai_pending": h.get("assessment_status") == A.PENDING,
            "reviewed_by": h.get("reviewed_by"), "voice_text": h.get("voice_text") or "",
            "has_audio": bool(h.get("audio_path")), "team": h.get("team") or "",
            "source_url": h.get("source_url", ""), "district": h.get("district") or "", "ds": h.get("ds") or "",
            "gn": h.get("gn") or "", "history": h.get("history", [])}


def _norm_ref(q: str) -> str:
    q = re.sub(r"[^A-Za-z0-9]", "", q or "").upper()
    return q[2:] if q.startswith("GC") and len(q) > 6 else q


@app.get("/api/officer/find")
def find_id(q: str, lang: str = "en", authorization: str | None = Header(None)):
    """Find a report, SOS, help request or road hazard by its GC- number (or part of it)."""
    o = _officer(authorization)
    key = _norm_ref(q)
    if len(key) < 3:
        return []
    out = []
    pools = [(it, k) for it, k in _board_items(o["gn"])] + [(h, "hazard") for h in _my_hazards(o)]
    for it, k in pools:
        ref = INC.ref_of(it)[3:]
        rid = re.sub(r"[^A-Za-z0-9]", "", it.get("id", "")).upper()
        if ref.startswith(key) or key in rid:
            if k == "hazard":
                c = _road_card(it, lang)
                out.append({"kind": "hazard", "id": it["id"], "ref": c["ref"], "title": c["title"], "place": c["place"], "where": c["col"]})
            else:
                c = _incident_card(it, lang, k)
                out.append({"kind": "incident", "id": it["id"], "ref": c["ref"], "title": c["title"], "place": c["place"], "where": c["stage"]})
    out.sort(key=lambda x: x["ref"] != "GC-" + key)
    return out[:8]


@app.get("/api/officer/board")
def board(lang: str = "en", authorization: str | None = Header(None)):
    o = _officer(authorization)
    items = _board_items(o["gn"])
    cards = [_incident_card(it, lang, k) for it, k in items]
    groups = INC.area_groups([(it, c) for (it, _k), c in zip(items, cards)])
    for g in groups:
        g["at_text"] = f"{g['first_at'][11:16]}–{g['last_at'][11:16]}" if g["first_at"] != g["last_at"] else g["first_at"][11:16]
        g["place"] = place_name(g["gn"], lang) if g.get("gn") else ""
    order = {"red": 0, "amber": 1, "yellow": 2, "green": 3}
    # most urgent first; among equals, the event more people are reporting goes higher
    cards.sort(key=lambda c: (order.get(c["level"], 4), -c.get("group_size", 1),
                              -(datetime.fromisoformat(c["at_iso"]).timestamp() if c.get("at_iso") else 0)))
    tremors = INC.tremor_groups([it for it, k in items if k == "assist"])
    for g in tremors:
        g["at_text"] = f"{g['first_at'][11:16]}–{g['last_at'][11:16]}" if g["first_at"] != g["last_at"] else g["first_at"][11:16]
    return {"stages": INC.STAGES, "cards": cards, "tremors": tremors, "groups": groups}


def _find_incident(iid: str):
    if iid.startswith("as-"):
        a = next((x for x in INC.list_assist() if x["id"] == iid), None)
        return a, "assist"
    r = next((x for x in load_reports() if x.get("id") == iid), None)
    return r, ("sos" if r and r.get("kind") == "sos" else "report")


def _save_incident(item: dict, kind: str, **changes) -> dict:
    if kind == "assist":
        return INC.update_assist(item["id"], **changes)
    return update_report(item["id"], **changes)


@app.get("/api/officer/incident/{iid}")
def incident(iid: str, lang: str = "en", authorization: str | None = Header(None)):
    o = _officer_for(authorization, _find_incident(iid)[0])
    item, kind = _find_incident(iid)
    if not item:
        raise HTTPException(404, "no incident")
    card = _incident_card(item, lang, kind)
    details = api_report_details(iid, lang, authorization) if kind != "assist" else {}
    ai_part = None
    if item.get("signs"):
        sg = item["signs"]
        ai_part = {"signs": words.signs_text(sg.get("signs") or [], lang), "usable": sg.get("image_usable"),
                   "confidence": max([s.get("confidence", 0) for s in sg.get("signs") or []] or [0]),
                   "quality": "" if sg.get("ai_unavailable") else sg.get("quality_issue"),
                   "off": bool(sg.get("ai_unavailable"))}
    alert = next((a for a in list_alerts() if a["id"] == item.get("gn_alert_id")), None)
    alert_part = {"id": alert["id"], "status": alert["status"], "safe_places": centres_near(item.get("lat"), item.get("lng")),
                  "households": len(residents_in(alert.get("gn_division", "")))} if alert else None
    answer_photo = next((i for i, h in reversed(list(enumerate(item.get("history", [])))) if h.get("photo_path")), None)
    asm = {"status": item.get("assessment_status"), "source": item.get("assessment_source"),
           "verification": item.get("verification_status"), "manual_needed": A.needs_manual(item),
           "fallback": item.get("fallback"), "reviewed_by": item.get("reviewed_by"),
           "reviewed_at": words.nice_time(item.get("reviewed_at")) if item.get("reviewed_at") else "",
           "review_note": item.get("review_note"), "submitted_at": words.nice_time(item.get("taken_at")),
           "has_audio": bool(item.get("audio_path")), "voice_text": item.get("voice_text") or "",
           "level_history": [{**h, "at": words.nice_time(h.get("at"))} for h in item.get("level_history") or []]}
    said = ", ".join(tw(f"sg_{x}", lang) for x in item.get("resident_signs") or [])
    return {**card, **details, "said_signs": said, "assessment": asm, "note_text": item.get("note"), "alert": alert_part, "answer_photo_index": answer_photo, "assist_type": item.get("assist_type"), "tremor": item.get("tremor"),
            "people": item.get("people"), "history": item.get("history", []), "info_request": item.get("info_request"),
            "ai": ai_part, "next": [s for s in INC.STAGES if INC.can_move(item, s)]}


@app.post("/api/officer/incident/{iid}/move")
async def move_incident(iid: str, req: Request, authorization: str | None = Header(None)):
    """Move a card one stage forward (or close it). Needs a note. Recorded in the history."""
    o = _officer_for(authorization, _find_incident(iid)[0])
    b = await req.json()
    to, note = b.get("to"), str(b.get("note", "")).strip()
    item, kind = _find_incident(iid)
    if not item:
        raise HTTPException(404, "no incident")
    if not INC.can_move(item, to):
        raise HTTPException(400, "bad_move")
    if not note:
        raise HTTPException(400, "need_note")
    INC.add_history(item, o["name"], f"moved:{INC.stage_of(item)}->{to}", note)
    changes = {"stage": to, "history": item["history"]}
    if kind != "assist":
        changes["status"] = INC.STAGE_TO_STATUS[to]
        if to == "resolved" and b.get("dismissed"):
            changes["dismissed"] = True
    _save_incident(item, kind, **changes)
    return {"ok": True}


@app.post("/api/officer/incident/{iid}/assign")
async def assign_incident(iid: str, authorization: str | None = Header(None)):
    o = _officer_for(authorization, _find_incident(iid)[0])
    item, kind = _find_incident(iid)
    if not item:
        raise HTTPException(404, "no incident")
    INC.add_history(item, o["name"], "assigned", f"Assigned to {o['name']}")
    _save_incident(item, kind, assigned_to=o["name"], history=item["history"])
    return {"ok": True}


@app.post("/api/officer/incident/{iid}/ask")
async def ask_info(iid: str, req: Request, authorization: str | None = Header(None)):
    """GN asks the citizen for more information (a closer photo, how wide, ...)."""
    o = _officer_for(authorization, _find_incident(iid)[0])
    b = await req.json()
    q = str(b.get("question", "")).strip()
    if not q:
        raise HTTPException(400, "need_note")
    item, kind = _find_incident(iid)
    if not item:
        raise HTTPException(404, "no incident")
    INC.add_history(item, o["name"], "info_requested", q)
    _save_incident(item, kind, info_request={"question": q, "by": o["name"], "at": INC._now(), "answered": False},
                   history=item["history"])
    return {"ok": True}


@app.post("/api/officer/reports/{rid}/review")
async def review_report(rid: str, req: Request, authorization: str | None = Header(None)):
    """The GN looks at the photo and sets the level. The AI / fallback record is kept; every
    change goes into level_history (who, when, from what to what, note)."""
    r = next((x for x in load_reports() if x.get("id") == rid), None)
    if not r:
        raise HTTPException(404, "no report")
    o = _officer_for(authorization, r)
    b = await req.json()
    level, note = str(b.get("level", "")), str(b.get("note", "")).strip()[:1000]
    if level not in A.LEVELS:
        raise HTTPException(400, "bad_level")
    if not note:
        raise HTTPException(400, "note_required")
    changes = A.manual_review(r, level, o["name"], note)
    if not r.get("level_history"):
        changes["level_history"] = A.first_history(r) + changes["level_history"]
    INC.add_history(r, o["name"], "reviewed", f"{tr('level_' + level, 'en')}: {note}")
    changes["history"] = r["history"]
    upd = update_report(rid, **changes)
    A.mark_done(rid)
    if level == "red" and not upd.get("gn_alert_id"):
        # A GN-set Level 3 starts the usual alert flow (the GN then decides who is warned).
        try:
            a = raise_gn_alert(upd)
            upd = update_report(rid, gn_alert_id=a["id"] if a else None)
        except Exception as e:
            A.queue_red_alert(upd, str(e))
    return {"ok": True, "level": upd.get("level"), "assessment_source": upd.get("assessment_source"),
            "verification_status": upd.get("verification_status")}


@app.post("/api/reports/{rid}/reply")
async def reply_info(rid: str, text: str = Form(""), lang: str = Form("en"), photo: UploadFile | None = File(None),
                     authorization: str | None = Header(None)):
    """Citizen answers the GN's question (text and/or a photo)."""
    u = _resident(authorization)
    item, kind = _find_incident(rid)
    if not item or not u or item.get("reported_by") != u["id"]:
        raise HTTPException(404, "no report")
    extra = {}
    if photo:
        data = await photo.read()
        if data:
            extra["photo_path"] = save_photo(data, item.get("spot_id") or "replies")
    INC.add_history(item, u.get("name", "resident"), "info_answered", text.strip(), **extra)
    ir = dict(item.get("info_request") or {})
    ir.update({"answered": True, "answer": text.strip(), "answered_at": INC._now(), **extra})
    _save_incident(item, kind, info_request=ir, history=item["history"])
    return {"ok": True}


@app.get("/api/photo/history/{iid}/{n}")
def history_photo(iid: str, n: int, authorization: str | None = Header(None)):
    item, _ = _find_incident(iid)
    _may_see_photo(item, authorization)
    h = (item or {}).get("history", [])
    return _photo_response(h[n].get("photo_path") if 0 <= n < len(h) else None)


@app.get("/api/officer/analytics")
def analytics(lang: str = "en", authorization: str | None = Header(None)):
    """Numbers for the analytics tab, from the same records as the board."""
    from collections import Counter
    from datetime import timedelta
    o = _officer(authorization)
    items = _board_items(o["gn"])
    local = _official_names(lang)
    by_district = Counter(local.get(("d", (it.get("district") or "?").lower()), it.get("district") or "?") for it, _ in items)
    by_level = Counter(it.get("level") or "amber" for it, k in items if k != "assist")
    by_stage = Counter(INC.stage_of(it) for it, _ in items)
    by_kind = Counter(k for _, k in items)
    today = datetime.now().date()
    days = [(today - timedelta(days=i)).isoformat() for i in range(13, -1, -1)]
    per_day = Counter((it.get("taken_at") or "")[:10] for it, _ in items)
    waits = []
    for it, _ in items:
        moves = [h for h in it.get("history", []) if h["action"].startswith("moved:") or h["action"] in ("info_requested", "assigned")]
        if moves and it.get("taken_at"):
            waits.append((datetime.fromisoformat(moves[0]["at"]) - datetime.fromisoformat(it["taken_at"])).total_seconds() / 3600)
    activity = sorted([{**h, "ref": INC.ref_of(it), "id": it["id"], "kind": "incident", "at_text": words.nice_time(h["at"])} for it, _ in items for h in it.get("history", [])],
                      key=lambda h: h["at"], reverse=True)[:15]
    return {"total": len(items), "by_district": by_district.most_common(10), "by_level": dict(by_level),
            "by_stage": {s_: by_stage.get(s_, 0) for s_ in INC.STAGES}, "by_kind": dict(by_kind),
            "per_day": [{"day": d[5:], "n": per_day.get(d, 0)} for d in days],
            "avg_first_action_h": round(sum(waits) / len(waits), 1) if waits else None, "activity": activity,
            "people_in_shelters_note": True}


@app.get("/api/my_assist")
def my_assist(lang: str = "en", authorization: str | None = Header(None)):
    u = _resident(authorization)
    if not u:
        return []
    return [{"id": a["id"], "ref": INC.ref_of(a), "type": a["assist_type"], "people": a["people"], "cs": INC.citizen_status(a),
             "at": words.nice_time(a["taken_at"]), "place": place_of(a, lang),
             "history": [{"at": words.nice_time(h["at"]), "action": h["action"], "by": h.get("by", ""),
                          "note": translate_text(h.get("note"), lang)["text"] if h.get("note") else ""} for h in a.get("history", [])]}
            for a in reversed(INC.list_assist()) if a.get("reported_by") == u["id"]]


# ---------- help requests (citizen) ----------

@app.post("/api/assist")
async def assist(req: Request, authorization: str | None = Header(None), x_device: str | None = Header(None)):
    b = await req.json()
    if b.get("lat") is None:
        raise HTTPException(400, "location needed")
    user = _resident(authorization)
    device = T.device_key(x_device, _ip(req))
    _limit("assist", user, device, _ip(req))
    place = find_gn(b["lat"], b["lng"])
    a = INC.add_assist(b.get("type", "other"), b.get("people", 1), str(b.get("note", ""))[:500], place,
                       b["lat"], b["lng"], user,
                       tremor=b.get("tremor") if isinstance(b.get("tremor"), dict) else None,
                       extra=_trust_fields(None, user, device, b.get("recaptcha"), "assist", _contact(b.get("contact_phone"))))
    return {"id": a["id"], "ref": INC.ref_of(a), "gn": place.get("gn")}


# ---------- shelters ----------

NEAR_KM = 15      # a safety centre farther than this is not offered to residents or in a warning


def _open_centres(lat: float | None, lng: float | None, km: float | None = NEAR_KM, real: bool = False) -> list:
    """Open, GN-verified safety centres, nearest first; only those within `km` when a place is given.
    real=True leaves out the made-up examples the app starts with: use it for anything people act on."""
    from core.geo import distance_km
    out = []
    for s in INC.list_shelters():
        if not (s.get("verified") and s.get("open")) or (real and s.get("demo")):
            continue
        d = round(distance_km(lat, lng, s["lat"], s["lng"]), 1) if lat is not None and lng is not None else None
        if km is not None and d is not None and d > km:
            continue
        out.append({**s, "km": d})
    out.sort(key=lambda s: s["km"] if s["km"] is not None else 1e9)
    return out


def centres_near(lat: float | None, lng: float | None) -> list[str]:
    """Names of open safety centres near a place, for the officer's 'safe place' list and SOS replies.
    Never an example centre: if no officer has added a real one, the list is empty and the officer types the place."""
    return [s["name"] for s in _open_centres(lat, lng, real=True)][:6]


@app.get("/api/shelters")
def shelters(lat: float | None = None, lng: float | None = None, lang: str = "en", at: str = "", at_ds: str = ""):
    """For residents. The examples (marked "demo") are shown only where no officer has added a real centre.
    at / at_ds: a GN code or "district|DS" from an SMS link, used instead of the phone's place."""
    from core.geo import find_area, gn_by_code
    a = gn_by_code(at) if at else find_area(*at_ds.split("|", 1)) if "|" in at_ds else {}
    if a:
        lat, lng = a["lat"], a["lng"]
    rows = _open_centres(lat, lng, real=True) or _open_centres(lat, lng)
    return [{**{k: s.get(k) for k in ("id", "name", "lat", "lng", "capacity", "km", "demo")}, "place": place_of(s, lang),
             "checked_h": INC.checked_hours(s), "check_old": INC.check_is_old(s),
             "directions": f"https://www.google.com/maps/dir/?api=1&destination={s['lat']},{s['lng']}"} for s in rows]


@app.post("/api/officer/shelters")
async def add_shelter(req: Request, authorization: str | None = Header(None)):
    o = _officer(authorization)
    b = await req.json()
    if not str(b.get("name", "")).strip() or b.get("lat") is None:
        raise HTTPException(400, "need_note")
    place = find_gn(b["lat"], b["lng"])
    if not _in_own_ds(o, place):
        raise HTTPException(403, "not_your_area")
    return INC.add_shelter(b["name"].strip()[:120], b["lat"], b["lng"], b.get("capacity", 0), place, o["name"])


@app.post("/api/officer/shelters/{sid}/{state}")
def shelter_state(sid: str, state: str, authorization: str | None = Header(None)):
    """state: open, closed, or checked (the officer looked and nothing has changed). Each one renews "last checked"."""
    o = _officer(authorization)
    s = next((x for x in INC.list_shelters() if x["id"] == sid), None)
    if not s or state not in ("open", "closed", "checked"):
        raise HTTPException(404, "not found")
    if not _in_own_ds(o, s):
        raise HTTPException(403, "not_your_area")
    INC.check_shelter(sid, o["name"], None if state == "checked" else state == "open")
    return {"ok": True}


@app.get("/api/officer/shelters")
def officer_shelters(authorization: str | None = Header(None)):
    """All centres, the ones this officer looks after first."""
    o = _officer(authorization)
    rows = [{**s, "mine": _in_own_ds(o, s), "checked_h": INC.checked_hours(s), "check_old": INC.check_is_old(s)}
            for s in INC.list_shelters()]
    return sorted(rows, key=lambda s: (not s["mine"], bool(s.get("demo")), not s["open"], not s["check_old"]))


# ---------- posters with a QR code, sharing, and how many phones came from them ----------

PUBLIC_URL = os.getenv("GEOCRACK_PUBLIC_URL", "").strip().rstrip("/")


def _base_url(req: Request) -> str:
    """The address people open, for links on paper. GEOCRACK_PUBLIC_URL wins (an official short name)."""
    if PUBLIC_URL:
        return PUBLIC_URL
    host = req.headers.get("host", "")
    if not re.fullmatch(r"[A-Za-z0-9.-]+(:\d+)?", host):
        raise HTTPException(400, "bad host")
    local = host.split(":")[0] in ("localhost", "127.0.0.1")
    return f"{'http' if local else req.headers.get('x-forwarded-proto', req.url.scheme).split(',')[0]}://{host}"


@app.get("/poster/{code}", include_in_schema=False)
def poster(code: str, req: Request, lang: str = "en"):
    """The A4 poster of one GN division, or of a whole DS division ("Nuwara Eliya|Norwood"), ready to print."""
    from core.geo import areas_in, gn_by_code
    from core.localize import gn_names_ta
    places = areas_in(*code.split("|", 1)) if "|" in code else [gn_by_code(code)]
    if not places or not places[0]:
        raise HTTPException(404, "not found")
    places = [{**p, "gn_ta": p.get("gn_ta") or gn_names_ta().get(p["gn"], "")} for p in places]
    return HTMLResponse(REACH.poster_page(places, _base_url(req), labels(lang)["po_print"]))


@app.post("/api/visit", status_code=204)
async def visit(req: Request):
    """A phone opened GeoCrack from a poster, a shared message or an SMS. Only a number goes up by one."""
    b = await req.json()
    if T.allow("visit:all", 5000, 3600):
        REACH.hit(str(b.get("src", ""))[:20])
    return Response(status_code=204)


@app.get("/api/officer/reach")
def reach_counts(req: Request, authorization: str | None = Header(None)):
    from core.geo import find_area, gn_by_code
    o = _officer(authorization)
    rows = []
    for code, n in REACH.week().items():
        p = gn_by_code(code)
        if p and _in_own_ds(o, p):
            rows.append({"gn_code": code, "gn": p["gn"], "ds": p["ds"], **n, "all": sum(n.values())})
    rows.sort(key=lambda r: -r["all"])
    base, h = _base_url(req), _home_of(o)
    home = find_area(h["district"], h["ds"], h["gn"]) if h.get("ds") else {}
    return {"rows": rows[:50], "total": {k: sum(r[k] for r in rows) for k in REACH.SOURCES}, "base": base,
            "local": "://localhost" in base or "://127.0.0.1" in base, "home": home if home.get("gn_code") else None}


# ---------- SMS to a whole area: preview only, nothing is ever sent ----------

def _sms_area(o: dict, b: dict) -> dict:
    """The area of a message, checked against what this officer may write for."""
    from core.geo import find_area
    kind = str(b.get("kind", ""))
    if kind not in SMS.KINDS:
        raise HTTPException(400, "bad_type")
    home = _home_of(o)
    whole_ds = b.get("level") == "ds" and kind != "leave"        # "leave now" is for one GN division, never a whole DS
    if o["gn"] == words.ALL:
        district, ds, gn = (str(b.get(k) or "") for k in ("district", "ds", "gn"))
    else:
        district, ds, gn = home.get("district", ""), home.get("ds", ""), home.get("gn", "")
    a = find_area(district, ds, "" if whole_ds else gn or "?")
    if not a:
        raise HTTPException(400, "need_area")
    return {**a, "key": a.get("gn_code") or f"{district}|{ds}", "level": "ds" if whole_ds else "gn"}


def _sms_build(o: dict, b: dict, code: str) -> dict:
    """Words, cost and what still stops this message. The same code makes the preview and the prepared message."""
    a = _sms_area(o, b)
    kind, name = b["kind"], "ds" if a["level"] == "ds" else "gn"
    areas = {lang: place_name(a[name], lang, a.get(f"{name}_{lang}")) for lang in SMS.LANGS}
    near = [s for s in _open_centres(a["lat"], a["lng"], None, real=True)
            if s["km"] <= NEAR_KM or (s.get("district"), s.get("ds")) == (a["district"], a["ds"])]
    centres = [{"id": s["id"], "name": s["name"], "km": s["km"], "check_old": INC.check_is_old(s), "checked_h": INC.checked_hours(s)} for s in near]
    chosen = next((c for c in centres if c["id"] == b.get("centre_id")), None) or next((c for c in centres if not c["check_old"]), None) \
        or (centres[0] if centres else None)
    problem = None
    if kind != "rain" and not centres:
        problem = "no_open_centre"
    elif kind == "leave" and chosen["check_old"]:
        problem = "centre_old"
    from core.nbro_feed import nbro_level
    return {"kind": kind, "area": a, "area_text": areas, "centres": centres, "centre_id": chosen and chosen["id"],
            "centre": chosen["name"] if chosen and kind == "leave" else "", "problem": problem,
            "nbri_level": nbro_level(a["district"], a["ds"]),
            "texts": SMS.write(kind, areas, code, chosen["name"] if chosen else "-"), "example_link": not SMS.SHORT_BASE}


@app.post("/api/officer/sms/preview")
async def sms_preview(req: Request, authorization: str | None = Header(None)):
    o = _officer(authorization)
    r = _sms_build(o, await req.json(), "ab2cd")
    again = SMS.repeat_of(r["kind"], r["area"]["key"])
    return {**r, "repeat": again and {"id": again["id"], "at": again["at"], "by": again["by"]}}


@app.post("/api/officer/sms/prepare")
async def sms_prepare(req: Request, authorization: str | None = Header(None)):
    """Saves the message and makes its link work, so it can be shown and tested. Does not send anything."""
    o = _officer(authorization)
    b = await req.json()
    code = SMS.new_code()
    r = _sms_build(o, b, code)
    if r["problem"]:
        raise HTTPException(400, r["problem"])
    extra = {}
    if r["kind"] == "leave":
        who, ref = str(b.get("approved_by", "")), str(b.get("approval_note", "")).strip()[:200]
        if who not in SMS.APPROVERS or len(ref) < 5:
            raise HTTPException(400, "need_approval")
        extra = {"approved_by": who, "approval_note": ref, "centre": r["centre"]}
    if SMS.repeat_of(r["kind"], r["area"]["key"]):
        raise HTTPException(409, "sms_repeat")
    return _sms_card(SMS.prepare(r["kind"], r["area"], r["texts"], code, o["name"], **extra), o)


def _sms_card(d: dict, o: dict) -> dict:
    return {**{k: d.get(k) for k in ("id", "kind", "area", "texts", "by", "at", "expires_at", "ended_at", "ended_by", "approved_by", "approval_note", "centre")},
            "active": SMS.is_active(d), "try_link": f"/s/{d['code']}" if d["kind"] != "leave" else "", "mine": _in_own_ds(o, d["area"])}


@app.get("/api/officer/sms")
def sms_list(authorization: str | None = Header(None)):
    o = _officer(authorization)
    return [c for c in (_sms_card(d, o) for d in reversed(SMS.list_all())) if c["mine"]][:30]


@app.post("/api/officer/sms/{mid}/end")
def sms_end(mid: str, authorization: str | None = Header(None)):
    """Takes the message out of use: its link then says that it has ended."""
    o = _officer(authorization)
    d = next((x for x in SMS.list_all() if x["id"] == mid), None)
    if not d:
        raise HTTPException(404, "not found")
    if not _in_own_ds(o, d["area"]):
        raise HTTPException(403, "not_your_area")
    SMS.end(mid, o["name"])
    return {"ok": True}


@app.get("/s/{code}", include_in_schema=False)
def sms_link(code: str):
    """The short link inside an SMS. After 3 days, or when an officer ended it, people see that instead of an old list."""
    d = SMS.by_code(code)
    if d and SMS.is_active(d) and d["kind"] != "leave":
        gn = d["area"].get("gn_code") or ""
        q = f"?src=sms-{gn}&at={gn}" if gn else f"?at_ds={quote(d['area']['key'])}"
        return RedirectResponse(("/report" if d["kind"] == "rain" else "/centres") + q, 302, {"Cache-Control": "no-store"})
    lines = [labels(x)["sms_link_over"] for x in ("si", "ta", "en")]
    return HTMLResponse("<!doctype html><html lang=si><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>GeoCrack</title>"
                        "<body style='margin:0;padding:1.5rem;font:600 1.15rem/1.5 system-ui,sans-serif;background:#eef3f4;color:#123'>"
                        + "".join(f"<p style='background:#fff;border-radius:16px;padding:1rem 1.2rem'>{x}</p>" for x in lines)
                        + "<p><a href='tel:117' style='display:block;background:#b3261e;color:#fff;border-radius:16px;padding:1rem;text-align:center;font-size:1.3rem;text-decoration:none'>117</a>"
                          "<p><a href='/' style='display:block;padding:1rem;text-align:center;color:#0b5a5e'>GeoCrack</a>", 410 if d else 404)


# ---------- GN notices (local warnings) ----------

def _notice_card(n: dict, lang: str) -> dict:
    tt, mt = translate_text(n["title"], lang), translate_text(n["message"], lang)
    a = n.get("area") or {}
    local = _official_names(lang)
    key = {"province": "p", "district": "d", "ds": "s"}.get(a.get("level"))
    area = local.get((key, (a.get("name") or "").lower()), a.get("name")) if key else place_name(a.get("name"), lang)
    return {**n, "title": tt["text"], "message": mt["text"], "translated": tt["translated"] or mt["translated"],
            "original": f"{n['title']} - {n['message']}", "area_text": area, "at_text": words.nice_time(n["at"])}


@app.get("/api/notices")
def notices(lat: float, lng: float, lang: str = "en"):
    place = find_gn(lat, lng)
    return [_notice_card(n, lang) for n in reversed(INC.list_notices()) if INC.notice_applies(n, place)]


@app.post("/api/officer/notices")
async def add_notice(req: Request, authorization: str | None = Header(None)):
    o = _officer(authorization)
    b = await req.json()
    if not (str(b.get("title", "")).strip() and str(b.get("message", "")).strip() and (b.get("area") or {}).get("name")):
        raise HTTPException(400, "need_note")
    n = INC.add_notice(b.get("kind", "general"), b.get("level", "advisory"), b["title"], b["message"], b["area"], o["name"])
    if PUSH.is_on():
        try:
            n["pushed"] = PUSH.send(PUSH.subscribers(lambda x: INC.notice_applies(n, x)),
                                    lambda lang: (translate_text(n["title"], lang)["text"],
                                                  translate_text(n["message"], lang)["text"]))["sent"]
        except Exception as e:
            print("push failed:", e, flush=True)
    return n


@app.get("/api/officer/notices")
def officer_notices(lang: str = "en", authorization: str | None = Header(None)):
    _officer(authorization)
    return [_notice_card(n, lang) for n in reversed(INC.list_notices(active_only=False))]


@app.post("/api/officer/notices/{nid}/end")
def end_notice(nid: str, authorization: str | None = Header(None)):
    o = _officer(authorization)
    INC.end_notice(nid, o["name"])
    return {"ok": True}


# ---------- DMC situation report ----------

@app.get("/api/situation")
def situation(lang: str = "en", district: str = "", demo: bool = False):
    s = INC.situation(demo=demo)
    if not s:
        return {"available": False}
    local = _official_names(lang)
    return {"available": True, **s, "districts_text": [local.get(("d", d.lower()), d) for d in s.get("districts") or []],
            "yours": bool(district) and district.lower() in [d.lower() for d in s.get("districts") or []],
            "event_text": translate_text(s.get("event"), lang)["text"] if s.get("event") else ""}


# ---------- tile badges (one call for the home screen) ----------

@app.get("/api/tile_status")
def tile_status(lat: float, lng: float, lang: str = "en", demo: bool = False):
    w = warnings(lat, lng, lang, demo)
    by = {}
    for x in w["here"] + w["forecast"]:
        cur = by.get(x["hazard"])
        rank = {"red": 0, "amber": 1, "yellow": 2, "advisory": 3}
        if not cur or rank.get(x["level"], 4) < rank.get(cur, 4):
            by[x["hazard"]] = x["level"]
    roads = len([h for h in hz.public_hazards() if h["status"] != "cleared"])
    n_notices = len(notices(lat, lng, lang))
    sit = situation(lang, find_gn(lat, lng).get("district", ""), demo)
    return {"levels": by, "roads": roads, "notices": n_notices, "cracks_here": _cracks_near(lat, lng),
            "cyclone_name": sit.get("event") if sit.get("available") and "cyclone" in (sit.get("event") or "").lower() else "",
            "situation_yours": sit.get("yours", False)}


def _cracks_near(lat: float, lng: float, days: int = 14, km: float = 10.0) -> int:
    """Warning-sign reports in the same GN division (and within 10 km) in the last 14 days. A count only."""
    from core.geo import distance_km
    gn = find_gn(lat, lng).get("gn")
    if not gn:
        return 0
    since = datetime.now() - timedelta(days=days)
    n = 0
    for r in load_reports():
        if r.get("gn") != gn or r.get("kind") == "road" or r.get("lat") is None:
            continue
        try:
            if datetime.fromisoformat(str(r.get("taken_at"))[:19]) < since:
                continue
        except ValueError:
            pass
        if distance_km(lat, lng, r["lat"], r["lng"]) <= km:
            n += 1
    return n


# ---------- trip check ----------

@app.get("/api/trip")
def trip(from_lat: float, from_lng: float, to_lat: float, to_lng: float, lang: str = "en", demo: bool = False,
         corridor_km: float = 8.0):
    """Closed roads and warnings along a trip. Never says the trip is safe."""
    from core import official_warnings as OW
    from core.geo import distance_km
    a, b_ = (from_lat, from_lng), (to_lat, to_lng)
    places = INC.route_places(a, b_)
    local = _official_names(lang)
    districts = []
    for g in places:
        if g["district"] not in districts:
            districts.append(g["district"])
    # closed roads: GN-verified ones near the line, plus news ones in the districts passed
    roads = []
    for h in hz.public_hazards():
        if h.get("status") == "cleared":
            continue
        if h.get("lat") is not None and INC.dist_to_segment_km((h["lat"], h["lng"]), a, b_) <= corridor_km:
            roads.append({**_hazard_card(h, lang), "verified": True})
        elif h.get("lat") is None and (h.get("district") or "") in districts:
            roads.append({**_hazard_card(h, lang), "verified": True})
    try:
        from core.road_news import road_news
        for it in road_news("Sri Lanka")["items"]:
            if it.get("gn_decision") or it.get("status") == "reopened":
                continue
            if (it.get("district") or "") in districts:
                roads.append({"id": it["id"], "type": it.get("cause", ""), "road": it["road"], "place": it.get("place", ""),
                              "title": translate_text(it["title"], lang)["text"], "source_url": it["source_url"],
                              "source": it.get("source"), "verified": False})
    except Exception:
        pass
    # warnings for every district / DS on the way
    res = OW.current(demo=demo)
    warns, seen = [], set()
    for it in res["items"]:
        if any(OW.applies(it, g) for g in places) and it["id"] not in seen:
            seen.add(it["id"])
            warns.append({**it, "title": translate_text(it["title"], lang)["text"], "summary": translate_text(it["summary"], lang)["text"],
                          "official": True})
    nbri = []
    try:
        from core.nbro_feed import is_valid, latest_notice, load_bulletin, nbro_level, warned_districts
        active = warned_districts(latest_notice() or {})
        bl = load_bulletin()
        ok = bl and is_valid(bl)
        for g in places:
            lvl = nbro_level(g["district"], g["ds"], bl) if ok else 0
            if lvl or g["district"] in active:
                nbri.append({"district": local.get(("d", g["district"].lower()), g["district"]),
                             "ds": local.get(("s", g["ds"].lower()), g["ds"]), "level": lvl})
    except Exception:
        pass
    notices_ = [_notice_card(x, lang) for x in INC.list_notices() if any(INC.notice_applies(x, g) for g in places)]
    return {"km": round(distance_km(*a, *b_), 1), "districts": [local.get(("d", d.lower()), d) for d in districts],
            "roads": roads, "warnings": warns, "nbri": nbri, "notices": notices_, "ok": res["ok"],
            "maps": f"https://www.google.com/maps/dir/?api=1&origin={from_lat},{from_lng}&destination={to_lat},{to_lng}&travelmode=driving",
            "to": find_gn(to_lat, to_lng)}


@app.get("/api/place_search")
def place_search(q: str, lang: str = "en", limit: int = 8):
    """Find a district, DS division, town or GN by name (English, Sinhala or Tamil) for trip check.
    Exact names first, then names that start with the text, then the rest."""
    from core.geo import _load_gn
    ql = q.strip().lower()
    if len(ql) < 2:
        return []
    def rank(names):
        names = [n.lower() for n in names if n]
        if ql in names:
            return 0
        if any(n.startswith(ql) for n in names):
            return 1
        if any(ql in n for n in names):
            return 2
        return None
    groups = {}          # key -> [rank, label, xs, ys]
    for x0, y0, x1, y1, polys, p in _load_gn():
        for level, names, label in (
                ("district", [p.get("district"), p.get("district_si"), p.get("district_ta")], local_or(p, "district", lang)),
                ("ds", [p.get("ds"), p.get("ds_si"), p.get("ds_ta")], f"{local_or(p, 'ds', lang)} · {local_or(p, 'district', lang)}"),
                ("gn", [p.get("gn"), p.get("gn_si"), p.get("gn_ta")],
                 f"{place_name(p.get('gn'), lang, p.get(f'gn_{lang}'))} · {local_or(p, 'ds', lang)} · {local_or(p, 'district', lang)}")):
            r = rank(names)
            if r is None:
                continue
            key = (level, label)
            g = groups.setdefault(key, [r + {"district": 0, "ds": 0.1, "gn": 0.2}[level], label, [], []])
            g[2].append((x0 + x1) / 2)
            g[3].append((y0 + y1) / 2)
    if not groups and lang in ("si", "ta"):
        # GN names missing in the official file: search the names Gemini already wrote in this script
        from core.views import _load_cache
        english = [k.split("|", 2)[2] for k, v in _load_cache().items()
                   if k.startswith(f"place|{lang}|") and isinstance(v, str) and ql in v.lower()]
        if english:
            return place_search(english[0], lang, limit)
    out = sorted(groups.values(), key=lambda g: g[0])[:limit]
    return [{"label": g[1], "lat": round(sum(g[3]) / len(g[3]), 5), "lng": round(sum(g[2]) / len(g[2]), 5)} for g in out]


def local_or(p: dict, key: str, lang: str) -> str:
    return (p.get(f"{key}_{lang}") if lang != "en" else "") or p.get(key) or ""


# ---------- the React app itself (after `npm run build` in web/) ----------

from core import cloud_sync  # noqa: E402

cloud_sync.start()


def _sweep_pending(minutes: int = 10) -> int:
    """Reports still 'checking' long after they were saved (the server restarted mid-check)
    get the fallback, so no report is ever left without a level or hidden from the GN."""
    n = 0
    for r in A.stale_pending(load_reports(), minutes):
        if not any(j.get("state") == "running" for j in JOBS.values()):
            _apply_fallback(r["id"], "check did not finish (server restarted?)")
            n += 1
    return n


def _housekeeping():
    while True:
        try:
            A.retry_queue()
            _sweep_pending()
        except Exception:
            traceback.print_exc()
        time.sleep(30)


def _mark_legacy() -> dict:
    """Once at start-up (safe to repeat): old reports/road reports get LEGACY_UNCLASSIFIED."""
    from core import storage as ST
    with ST._lock:
        reps = ST._read_all()
        n_r = A.mark_legacy(reps)
        if n_r:
            ST._write_all(reps)
    counts = {"reports": n_r, "hazards": 0}

    def f(items):
        counts["hazards"] = A.mark_legacy(items)
        return items or []
    update_json(hz.HAZARDS_FILE, [], f)
    if n_r or counts["hazards"]:
        print(f"legacy records marked: {counts}")
    return counts


try:
    _mark_legacy()
    U.protect_old_hashes()
except Exception:
    traceback.print_exc()
threading.Thread(target=_housekeeping, daemon=True, name="housekeeping").start()
if os.getenv("K_SERVICE"):                       # on Google Cloud Run: get the assistant ready once the first page is out
    from core.assistant import warm_up
    threading.Timer(5, warm_up).start()


@app.get("/api/officer/storage_check")
def storage_check(authorization: str | None = Header(None)):
    """Is the data on persistent storage, and can every photo / voice note be read back?"""
    _officer(authorization)
    data = Path("data").resolve()
    persistent = os.path.ismount(data) or os.environ.get("GEOCRACK_PERSISTENT") == "1"
    reps, hzs = load_reports(), hz.list_hazards()
    links, missing = 0, []
    for it in reps + hzs:
        for key in ("photo_path", "audio_path"):
            if it.get(key):
                links += 1
                p = Path(it[key])
                try:
                    with open(p, "rb") as f:
                        f.read(16)
                except OSError:
                    missing.append({"id": it["id"], "field": key})
    files = [p for p in Path("data").rglob("*") if p.is_file()] if Path("data").exists() else []
    return {"data_dir": str(data), "persistent_mount": bool(persistent), "reports": len(reps), "road_reports": len(hzs),
            "files": len(files), "photo_audio_links": links, "readable": links - len(missing), "missing": missing[:50],
            "notifications_waiting": A.queue_size()}


def _gemini_backend() -> str:
    try:
        from core import ai
        return ai.backend_name()
    except Exception:
        return "unavailable"


# ---------- push notifications (Firebase Cloud Messaging) ----------

@app.post("/api/push/subscribe")
async def push_subscribe(req: Request, authorization: str | None = Header(None)):
    """Save this phone's Firebase token with the GN division of the resident's location."""
    if not PUSH.is_on():
        raise HTTPException(404, "push_off")
    b = await req.json()
    user = _resident(authorization)
    if b.get("lat") is not None and b.get("lng") is not None:
        place = find_gn(float(b["lat"]), float(b["lng"]))
    elif user:
        place = {"gn": user.get("home_gn"), "ds": user.get("home_ds"), "district": user.get("home_district")}
    else:
        raise HTTPException(400, "location needed")
    if not place.get("gn"):
        raise HTTPException(400, "location needed")
    try:
        PUSH.subscribe(str(b.get("token", "")), place, str(b.get("lang", "si")), (user or {}).get("id"))
    except ValueError:
        raise HTTPException(400, "bad_token")
    return {"ok": True, "gn": place.get("gn")}


@app.post("/api/push/unsubscribe")
async def push_unsubscribe(req: Request):
    b = await req.json()
    PUSH.unsubscribe(str(b.get("token", "")))
    return {"ok": True}


@app.get("/api/push/sw-config.js")
def push_sw_config():
    """Loaded by the service worker (sw.js): the public Firebase web config, or nothing."""
    cfg = PUSH.web_config() if PUSH.is_on() else None
    return Response(f"self.GEOCRACK_FIREBASE = {json.dumps(cfg)};", media_type="application/javascript",
                    headers={"Cache-Control": "no-cache"})


# ---------- GN officer enters a report from a phone call ----------

ENTER_TYPES = ("emergency", "sign_seen", "missing", "medical", "transport", "food_water", "shelter", "other")


@app.post("/api/officer/enter_report")
async def enter_report(req: Request, authorization: str | None = Header(None)):
    """For people without a smartphone or internet: they call the GN (or 117) and the GN enters it.
    Goes on the board like any other report, marked "entered by the GN officer". Only in the officer's
    own division. No AI and no alert to households: the GN decides what to do next, as always."""
    o = _officer(authorization)
    b = await req.json()
    kind = str(b.get("type", "")).strip()
    if kind not in ENTER_TYPES:
        raise HTTPException(400, "bad_type")
    if b.get("lat") is None or b.get("lng") is None:
        raise HTTPException(400, "location needed")
    lat, lng = float(b["lat"]), float(b["lng"])
    place = find_gn(lat, lng)
    if not _in_gn({"gn": place.get("gn"), "lat": lat, "lng": lng}, o["gn"]):
        raise HTTPException(403, "not_your_area")
    note = str(b.get("note", "")).strip()[:500]
    if not note:
        raise HTTPException(400, "need_note")
    a = INC.add_assist(kind, int(b.get("people") or 1), note, place, lat, lng, None,
                       extra={"entered_by": o["name"], "caller_name": str(b.get("caller_name", "")).strip()[:80],
                              "contact_phone": _contact(b.get("caller_phone")),
                              "address_note": _clean_address(b.get("address"))})
    return {"id": a["id"], "ref": INC.ref_of(a), "gn": place.get("gn")}


@app.get("/api/health")
def health(authorization: str | None = Header(None)):
    out = {"ok": True, "time": datetime.now().isoformat(timespec="seconds"), "firestore": cloud_sync.status(),
           "notifications_waiting": A.queue_size(),
           "persistent_storage": os.path.ismount(Path("data").resolve()) or os.environ.get("GEOCRACK_PERSISTENT") == "1",
           "official_warnings": _warnings_health(),
           "google": {"gemini": _gemini_backend(), "photo_web_check": T.VISION_ON, "recaptcha": T.recaptcha_on(),
                      "push": PUSH.is_on(), "sms_login": U.sms_on(), "quick_model": DRIVE.QUICK_MODELS[0]},
           "roar_ai": {"on": ROAR.is_on(), "model": ROAR.MODEL if ROAR.is_on() else ""}}
    try:                                     # whether the AI key is resting is for signed-in officers only
        _officer(authorization)
        out["gemini_keys"] = _gemini_key_health()
        from core import ai
        out["ai_today"] = {"usd": round(ai.spent["usd"], 2), "limit": ai.DAY_LIMIT_USD}
    except HTTPException:
        pass
    return out


def _warnings_health() -> dict:
    """Where official warnings last came from (met = Department of Meteorology feed) and when."""
    from core import official_warnings as OW
    c = OW._load()
    at = lambda t: time.strftime("%H:%M", time.localtime(t)) if t else ""
    return {"source": c.get("source", ""), "checked": at(c.get("at")), "last_failed_try": at(c.get("tried_at")),
            "count": len(c.get("items", []))}


def _gemini_key_health() -> dict:
    """How many keys are set and how many are resting after a quota/key error (never the keys themselves)."""
    from core import ai
    now = time.time()
    return {"configured": len(ai.API_KEYS), "resting": sum(1 for t in ai._key_rest_until.values() if t > now)}


if WEB_DIST.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = WEB_DIST / path
        if path and f.is_file() and WEB_DIST in f.resolve().parents:
            if path == "sw.js":            # the service worker must always be fresh, or an update never arrives
                return FileResponse(f, media_type="text/javascript", headers={"Cache-Control": "no-cache"})
            if path == "manifest.webmanifest":
                return FileResponse(f, media_type="application/manifest+json", headers={"Cache-Control": "no-cache"})
            return FileResponse(f, headers={"Cache-Control": "public, max-age=3600"})     # logo and icons: a new one shows within the hour
        # The page must be re-checked on every visit, or browsers keep showing an old version after
        # an update (the build stamps files with a 1980 date, which makes browsers cache them for years).
        return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-cache"})


@app.exception_handler(HTTPException)
async def http_error(_, exc: HTTPException):
    wait = (exc.headers or {}).get("Retry-After")
    return JSONResponse({"error": exc.detail, **({"wait_s": int(wait)} if wait else {})},
                        status_code=exc.status_code, headers=exc.headers)
