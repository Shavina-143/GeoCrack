"""core/ui_extra.py — new screens and pieces added Tue 8 Dec (owner: Haritha).

    top_bar()                language buttons at the top of every page (like nbri.gov.lk)
    check_saved_login()      "stay signed in": reads the token this browser saved
    save_login(token) / forget_login()
    signup_screen()          residents sign up once (name, NIC, phone, home GN)
    officer_gn_options()     GN divisions an officer can pick at sign-in
    get_location()           the phone's location (browser asks permission)
    rain_bar(mm)             rain in 24 h against NBRI's 75 / 100 / 150 mm levels
    emergency_card(lat, lng) 117 / 1990 / 119 + nearest hospitals on Google Maps
    hazard_card(h)           one road hazard for the public feed

New labels are below in English, Sinhala and Tamil. The Sinhala and Tamil are DRAFTS:
Heashala checks them before the demo.
"""

from __future__ import annotations

import html
import time

import streamlit as st

from core import ui
from core.ui import tr, LANGS

try:
    from streamlit_js_eval import get_geolocation, streamlit_js_eval
except ImportError:  # pip install streamlit-js-eval
    get_geolocation = streamlit_js_eval = None

TOKEN_KEY = "bimsanna_token"

# ---------- new labels ----------
NEW_TEXT = {
    "lang_label": ("Language", "භාෂාව", "மொழி"),
    "signup_title": ("Create your account (only once)", "ඔබගේ ගිණුම සාදන්න (එක් වරක් පමණි)",
                     "உங்கள் கணக்கை உருவாக்குங்கள் (ஒரு முறை மட்டும்)"),
    "full_name": ("Full name", "සම්පූර්ණ නම", "முழுப் பெயர்"),
    "nic": ("NIC number", "ජාතික හැඳුනුම්පත් අංකය", "தேசிய அடையாள அட்டை எண்"),
    "phone": ("Mobile number", "ජංගම දුරකථන අංකය", "கைபேசி எண்"),
    "home_district": ("District you live in", "ඔබ පදිංචි දිස්ත්‍රික්කය", "நீங்கள் வசிக்கும் மாவட்டம்"),
    "home_ds": ("DS division", "ප්‍රාදේශීය ලේකම් කොට්ඨාසය", "பிரதேச செயலகப் பிரிவு"),
    "home_gn": ("GN division", "ග්‍රාම නිලධාරී වසම", "கிராம உத்தியோகத்தர் பிரிவு"),
    "consent": ("I agree that my details are used only for landslide reporting and so my GN officer can contact me.",
                "මගේ තොරතුරු නායයෑම් වාර්තා කිරීමට සහ මගේ ග්‍රාම නිලධාරීට මා හා සම්බන්ධ වීමට පමණක් භාවිත කිරීමට මම එකඟ වෙමි.",
                "எனது விவரங்கள் மண்சரிவு அறிக்கையிடலுக்கும் எனது கிராம உத்தியோகத்தர் என்னைத் தொடர்புகொள்வதற்கும் மட்டுமே பயன்படுத்தப்படுவதற்கு நான் சம்மதிக்கிறேன்."),
    "privacy_note": ("Your NIC is never stored in full. Only the last 4 characters are kept.",
                     "ඔබගේ හැඳුනුම්පත් අංකය සම්පූර්ණයෙන් ගබඩා නොකෙරේ. අවසාන අක්ෂර 4 පමණක් තබා ගනී.",
                     "உங்கள் அடையாள அட்டை எண் முழுமையாகச் சேமிக்கப்படாது. கடைசி 4 எழுத்துகள் மட்டுமே வைக்கப்படும்."),
    "send_code": ("Send code", "කේතය යවන්න", "குறியீட்டை அனுப்பு"),
    "code_sent_sim": ("SMS (simulated in this prototype). Your code is",
                      "SMS (මෙම මූලාකෘතියේ අනුකරණයකි). ඔබගේ කේතය",
                      "SMS (இந்த முன்மாதிரியில் போலியானது). உங்கள் குறியீடு"),
    "enter_code": ("Enter the 6-digit code", "ඉලක්කම් 6 කේතය ඇතුළත් කරන්න", "6 இலக்கக் குறியீட்டை உள்ளிடவும்"),
    "create_account": ("Create account", "ගිණුම සාදන්න", "கணக்கை உருவாக்கு"),
    "bad_name": ("Please enter your name.", "කරුණාකර ඔබගේ නම ඇතුළත් කරන්න.", "தயவுசெய்து உங்கள் பெயரை உள்ளிடவும்."),
    "bad_nic": ("NIC must be 9 digits + V or X, or 12 digits.",
                "හැඳුනුම්පත් අංකය ඉලක්කම් 9 + V හෝ X, නැතහොත් ඉලක්කම් 12 විය යුතුය.",
                "அடையாள அட்டை எண் 9 இலக்கங்கள் + V அல்லது X, அல்லது 12 இலக்கங்கள் இருக்க வேண்டும்."),
    "bad_phone": ("Mobile number must look like 07XXXXXXXX.", "ජංගම අංකය 07XXXXXXXX ලෙස විය යුතුය.",
                  "கைபேசி எண் 07XXXXXXXX போல இருக்க வேண்டும்."),
    "bad_code": ("Wrong code.", "කේතය වැරදියි.", "குறியீடு தவறு."),
    "need_consent": ("Please tick the agreement.", "කරුණාකර එකඟතාව සලකුණු කරන්න.", "தயவுசெய்து ஒப்புதலைக் குறிக்கவும்."),
    "demo_signin": ("Quick demo sign-in (for judges)", "ඉක්මන් demo පිවිසුම (විනිසුරුවන් සඳහා)",
                    "விரைவு demo உள்நுழைவு (நடுவர்களுக்கு)"),
    "hello": ("Hello", "ආයුබෝවන්", "வணக்கம்"),
    "sign_out": ("Sign out", "ඉවත් වන්න", "வெளியேறு"),
    "use_location": ("Use my location", "මගේ ස්ථානය භාවිත කරන්න", "எனது இருப்பிடத்தைப் பயன்படுத்து"),
    "location_wait": ("Allow location in your browser. It can take a few seconds.",
                      "ඔබගේ බ්‍රවුසරයේ ස්ථානයට ඉඩ දෙන්න. තත්පර කිහිපයක් ගත විය හැක.",
                      "உலாவியில் இருப்பிட அனுமதியை வழங்கவும். சில வினாடிகள் ஆகலாம்."),
    "location_failed": ("Could not get your location. Pick a place below.",
                        "ඔබගේ ස්ථානය ලබා ගත නොහැකි විය. පහතින් ස්ථානයක් තෝරන්න.",
                        "உங்கள் இருப்பிடத்தைப் பெற முடியவில்லை. கீழே ஒரு இடத்தைத் தேர்ந்தெடுக்கவும்."),
    "or_pick_place": ("Or pick a demo place", "නැතහොත් demo ස්ථානයක් තෝරන්න", "அல்லது ஒரு demo இடத்தைத் தேர்ந்தெடுக்கவும்"),
    "my_location": ("My location", "මගේ ස්ථානය", "எனது இருப்பிடம்"),
    "sent_to_gn": ("Goes to the GN officer of", "යවනු ලබන ග්‍රාම නිලධාරී වසම", "அனுப்பப்படும் கிராம உத்தியோகத்தர் பிரிவு"),
    "nbro_level_here": ("Official NBRI warning for this area", "මෙම ප්‍රදේශයට NBRI නිල අනතුරු ඇඟවීම",
                        "இந்தப் பகுதிக்கான NBRI அதிகாரப்பூர்வ எச்சரிக்கை"),
    "nbro_none": ("No NBRI warning for this area right now.", "මේ මොහොතේ මෙම ප්‍රදේශයට NBRI අනතුරු ඇඟවීමක් නැත.",
                  "தற்போது இந்தப் பகுதிக்கு NBRI எச்சரிக்கை இல்லை."),
    "voice_note": ("Or record a voice note", "නැතහොත් හඬ පණිවිඩයක් පටිගත කරන්න", "அல்லது குரல் குறிப்பைப் பதிவுசெய்யவும்"),
    "voice_heard": ("We heard", "අපට ඇසුණේ", "நாங்கள் கேட்டது"),
    "mode_sign": ("Warning sign near a home", "නිවසක් අසල අනතුරු ලකුණක්", "வீட்டருகே எச்சரிக்கை அறிகுறி"),
    "mode_road": ("Road blocked or damaged", "මාර්ගය අවහිර හෝ හානි වී ඇත", "சாலை தடைப்பட்டது அல்லது சேதமடைந்தது"),
    "road_name": ("Road name (optional, e.g. A5 Badulla–Hali-Ela)", "මාර්ගයේ නම (අවශ්‍ය නම්, උදා. A5 බදුල්ල–හාලි-ඇල)",
                  "சாலையின் பெயர் (விருப்பம், எ.கா. A5 பதுளை–ஹாலிஎல)"),
    "send_road": ("Send to the GN officer for checking", "පරීක්ෂාවට ග්‍රාම නිලධාරීට යවන්න",
                  "சரிபார்க்க கிராம உத்தியோகத்தருக்கு அனுப்பு"),
    "road_sent": ("Sent. It appears in public road alerts only after the GN officer checks it.",
                  "යවන ලදී. ග්‍රාම නිලධාරී පරීක්ෂා කළ පසු පමණක් එය පොදු මාර්ග අනතුරු ඇඟවීම්වල පෙන්වයි.",
                  "அனுப்பப்பட்டது. கிராம உத்தியோகத்தர் சரிபார்த்த பின்னரே இது பொது சாலை எச்சரிக்கைகளில் தோன்றும்."),
    "traffic_ahead": ("Road alerts near you", "ඔබ අසල මාර්ග අනතුරු ඇඟවීම්", "உங்கள் அருகிலுள்ள சாலை எச்சரிக்கைகள்"),
    "road_alerts": ("Road alerts", "මාර්ග අනතුරු ඇඟවීම්", "சாலை எச்சரிக்கைகள்"),
    "no_road_alerts": ("No checked road alerts right now.", "මේ මොහොතේ පරීක්ෂා කළ මාර්ග අනතුරු ඇඟවීම් නැත.",
                       "தற்போது சரிபார்க்கப்பட்ட சாலை எச்சரிக்கைகள் இல்லை."),
    "open_maps": ("Open in Google Maps", "Google Maps හි විවෘත කරන්න", "Google Maps இல் திற"),
    "hz_reported": ("Reported, not checked yet", "වාර්තා කළා, තවම පරීක්ෂා කර නැත", "அறிவிக்கப்பட்டது, இன்னும் சரிபார்க்கவில்லை"),
    "hz_verified": ("Checked by GN", "ග්‍රාම නිලධාරී පරීක්ෂා කළා", "கிராம உத்தியோகத்தர் சரிபார்த்தார்"),
    "hz_clearing": ("Clearing in progress", "ඉවත් කිරීම සිදුවෙමින්", "அகற்றும் பணி நடைபெறுகிறது"),
    "hz_cleared": ("Road cleared", "මාර්ගය විවෘතයි", "சாலை திறக்கப்பட்டது"),
    "hz_dismissed": ("Dismissed", "ප්‍රතික්ෂේප කළා", "நிராகரிக்கப்பட்டது"),
    "blk_completely_blocked": ("Completely blocked", "සම්පූර්ණයෙන්ම අවහිරයි", "முழுமையாகத் தடைப்பட்டுள்ளது"),
    "blk_one_lane_blocked": ("One lane blocked", "එක් මංතීරුවක් අවහිරයි", "ஒரு வழித்தடம் தடைப்பட்டுள்ளது"),
    "blk_passable_with_caution": ("Passable with care", "ප්‍රවේශමෙන් ගමන් කළ හැක", "கவனத்துடன் செல்லலாம்"),
    "km_away": ("km away", "කි.මී. දුරින්", "கி.மீ தொலைவில்"),
    "emergency": ("Emergency numbers", "හදිසි අංක", "அவசர இலக்கங்கள்"),
    "nearest_hospital": ("Nearest hospitals (Google Maps)", "ළඟම රෝහල් (Google Maps)", "அருகிலுள்ள மருத்துவமனைகள் (Google Maps)"),
    "gn_alerted": ("Your GN officer has been alerted. Residents are warned after the GN confirms.",
                   "ඔබගේ ග්‍රාම නිලධාරීට දැනුම් දී ඇත. ග්‍රාම නිලධාරී තහවුරු කළ පසු පදිංචිකරුවන්ට අනතුරු අඟවනු ලැබේ.",
                   "உங்கள் கிராம உத்தியோகத்தருக்கு அறிவிக்கப்பட்டுள்ளது. அவர் உறுதிப்படுத்திய பின் குடியிருப்பாளர்கள் எச்சரிக்கப்படுவார்கள்."),
    "next_photo_due": ("Please send a new photo of this spot by", "කරුණාකර මෙම ස්ථානයේ නව ඡායාරූපයක් මෙම වේලාවට පෙර යවන්න",
                       "இந்த இடத்தின் புதிய புகைப்படத்தை இந்த நேரத்திற்குள் அனுப்பவும்"),
    "rain_scale": ("Rain in the last 24 hours, compared with NBRI levels", "පසුගිය පැය 24 වර්ෂාව, NBRI මට්ටම් සමඟ",
                   "கடந்த 24 மணிநேர மழை, NBRI நிலைகளுடன் ஒப்பிட்டு"),
    "officer_gn": ("Your GN division", "ඔබගේ ග්‍රාම නිලධාරී වසම", "உங்கள் கிராம உத்தியோகத்தர் பிரிவு"),
    "all_divisions": ("All divisions (demo)", "සියලු වසම් (demo)", "அனைத்துப் பிரிவுகளும் (demo)"),
    "nbri_bulletin": ("NBRI landslide warning", "NBRI නායයෑම් අනතුරු ඇඟවීම", "NBRI மண்சரிவு எச்சரிக்கை"),
    "valid_until": ("valid until", "වලංගු වන්නේ", "செல்லுபடியாகும் வரை"),
    "bulletin_none": ("No NBRI bulletin loaded yet.", "තවම NBRI නිවේදනයක් පූරණය කර නැත.", "இன்னும் NBRI அறிவிப்பு ஏற்றப்படவில்லை."),
    "bulletin_expired": ("The NBRI bulletin has expired. Load the latest one.", "NBRI නිවේදනය කල් ඉකුත් වී ඇත. නවතම එක පූරණය කරන්න.",
                         "NBRI அறிவிப்பு காலாவதியானது. சமீபத்தியதை ஏற்றவும்."),
    "upload_bulletin": ("Load the latest NBRI bulletin (PDF)", "නවතම NBRI නිවේදනය (PDF) පූරණය කරන්න",
                        "சமீபத்திய NBRI அறிவிப்பை (PDF) ஏற்றவும்"),
    "bulletin_link": ("Or paste the bulletin link", "නැතහොත් නිවේදන සබැඳිය අලවන්න", "அல்லது அறிவிப்பு இணைப்பை ஒட்டவும்"),
    "read_bulletin": ("Read with Gemini", "Gemini මගින් කියවන්න", "Gemini மூலம் படி"),
    "bulletin_failed": ("Could not download it. Download the PDF in your browser and upload it here.",
                        "බාගත කළ නොහැකි විය. PDF එක බ්‍රවුසරයෙන් බාගත කර මෙහි උඩුගත කරන්න.",
                        "பதிவிறக்க முடியவில்லை. PDF ஐ உலாவியில் பதிவிறக்கி இங்கே பதிவேற்றவும்."),
    "safe_place": ("Safe place for people to go", "ජනතාව යා යුතු ආරක්ෂිත ස්ථානය", "மக்கள் செல்ல வேண்டிய பாதுகாப்பான இடம்"),
    "other_place": ("Other place (type it)", "වෙනත් ස්ථානයක් (ටයිප් කරන්න)", "வேறு இடம் (தட்டச்சு செய்யவும்)"),
    "road_queue": ("Road hazards", "මාර්ග අනතුරු", "சாலை அபாயங்கள்"),
    "verify_hazard": ("Verify and publish", "තහවුරු කර ප්‍රසිද්ධ කරන්න", "உறுதிப்படுத்தி வெளியிடு"),
    "start_clearing": ("Clearing started", "ඉවත් කිරීම ආරම්භ විය", "அகற்றும் பணி தொடங்கியது"),
    "mark_cleared": ("Mark road cleared", "මාර්ගය විවෘත බව සලකුණු කරන්න", "சாலை திறக்கப்பட்டதாகக் குறி"),
    "clear_note": ("Note for the public (e.g. one lane open)", "ජනතාවට සටහන (උදා. එක් මංතීරුවක් විවෘතයි)",
                   "பொதுமக்களுக்கான குறிப்பு (எ.கா. ஒரு வழித்தடம் திறந்துள்ளது)"),
    "no_hazards": ("No road hazards waiting.", "බලාපොරොත්තුවෙන් සිටින මාර්ග අනතුරු නැත.", "காத்திருக்கும் சாலை அபாயங்கள் இல்லை."),
    "rain_watch": ("Rain watch", "වර්ෂා නිරීක්ෂණය", "மழை கண்காணிப்பு"),
    "check_forecast": ("Check the next-24-hour rain forecast", "ඉදිරි පැය 24 වර්ෂා අනාවැකිය බලන්න",
                       "அடுத்த 24 மணிநேர மழை முன்னறிவிப்பைப் பார்"),
    "no_heavy_rain": ("No open spot expects 75 mm or more in the next 24 hours.",
                      "ඉදිරි පැය 24 තුළ මි.මී. 75 හෝ ඊට වැඩි වර්ෂාවක් අපේක්ෂා කරන විවෘත ස්ථානයක් නැත.",
                      "அடுத்த 24 மணிநேரத்தில் 75 மி.மீ அல்லது அதற்கு மேல் மழை எதிர்பார்க்கப்படும் இடம் இல்லை."),
    "forecast_24h": ("Forecast, next 24 h", "අනාවැකිය, ඉදිරි පැය 24", "முன்னறிவிப்பு, அடுத்த 24 மணி"),
    "count_yellow": ("Yellow", "කහ", "மஞ்சள்"),
    "status_monitoring": ("Monitoring", "නිරීක්ෂණය වෙමින්", "கண்காணிப்பில்"),
    "status_fixed": ("Fixed", "අලුත්වැඩියා කළා", "சரிசெய்யப்பட்டது"),
    "step_where": ("1 · Where is it?", "1 · එය කොහේද?", "1 · அது எங்கே?"),
    "step_photo2": ("2 · Take a photo", "2 · ඡායාරූපයක් ගන්න", "2 · புகைப்படம் எடுக்கவும்"),
    "ai_saw": ("AI saw", "AI දුටුවේ", "AI கண்டது"),
    "reported_by_visitor": ("Reported by someone who lives in", "වාර්තා කළේ පදිංචිකරුවෙක්:", "அறிவித்தவர் வசிப்பது"),
    "role_resident_sub": ("Report a crack or a blocked road", "ඉරිතැලීමක් හෝ අවහිර මාර්ගයක් වාර්තා කරන්න",
                          "வெடிப்பு அல்லது தடைப்பட்ட சாலையை அறிவிக்கவும்"),
    "app_subtitle": ("Photograph a warning sign. Get a landslide warning in your language.",
                     "අනතුරු ලකුණක් ඡායාරූප ගන්න. ඔබේ භාෂාවෙන් නායයෑම් අනතුරු ඇඟවීමක් ලබා ගන්න.",
                     "எச்சரிக்கை அறிகுறியைப் புகைப்படம் எடுங்கள். உங்கள் மொழியில் மண்சரிவு எச்சரிக்கையைப் பெறுங்கள்."),
}

for _key, (_en, _si, _ta) in NEW_TEXT.items():
    ui.ENGLISH[_key] = _en
    ui.SINHALA[_key] = _si
    ui.TAMIL[_key] = _ta

ui.STATUSES[:] = ["new", "visited", "monitoring", "fixed", "closed"]


# ---------- language buttons at the top ----------

def _pick_lang() -> None:
    choice = st.session_state.get("_top_lang")
    if choice:
        st.session_state["lang"] = choice


def top_bar() -> None:
    lang = st.session_state.get("lang", "si")
    st.session_state["_top_lang"] = lang
    _, right = st.columns([3, 2])
    right.segmented_control(tr("lang_label", lang), options=["si", "ta", "en"],
                            format_func=lambda c: LANGS.get(c, c), key="_top_lang",
                            on_change=_pick_lang, label_visibility="collapsed", width="stretch")


# ---------- stay signed in (token kept in this browser) ----------

def check_saved_login() -> str | None:
    """None while the browser hasn't answered yet, "" if no saved login, else the token."""
    if streamlit_js_eval is None:
        return ""
    value = streamlit_js_eval(js_expressions=f"localStorage.getItem('{TOKEN_KEY}') || 'NONE'",
                              key="bs_read_token")
    if value is None:
        return None
    return "" if value == "NONE" else str(value)


def save_login(token: str) -> None:
    if streamlit_js_eval is not None:
        streamlit_js_eval(js_expressions=f"localStorage.setItem('{TOKEN_KEY}', '{token}')",
                          key=f"bs_save_{token[:8]}")


def forget_login() -> None:
    if streamlit_js_eval is not None:
        streamlit_js_eval(js_expressions=f"localStorage.removeItem('{TOKEN_KEY}')",
                          key=f"bs_forget_{int(time.time())}")


# ---------- resident sign-up ----------

def signup_screen() -> None:
    from core.geo import gn_tree
    from core.users import check_code, register, send_code, valid_nic, valid_phone

    ss = st.session_state
    lang = ss.get("lang", "si")
    ui.brand_header(tr("app_subtitle", lang), centered=True)
    _, mid, _ = st.columns([1, 3, 1])
    with mid:
        st.markdown(f"### 📝 {tr('signup_title', lang)}")
        name = st.text_input(tr("full_name", lang), key="su_name")
        nic = st.text_input(tr("nic", lang), key="su_nic", placeholder="123456789V / 200012345678")
        phone = st.text_input(tr("phone", lang), key="su_phone", placeholder="07XXXXXXXX")
        tree = gn_tree()
        districts = list(tree) or ["Badulla"]
        district = st.selectbox(tr("home_district", lang), districts, key="su_district")
        ds_list = list(tree.get(district, {})) or [""]
        ds = st.selectbox(tr("home_ds", lang), ds_list, key="su_ds")
        gn_list = tree.get(district, {}).get(ds, []) or [""]
        gn = st.selectbox(tr("home_gn", lang), gn_list, key="su_gn")
        agree = st.checkbox(tr("consent", lang), key="su_agree")
        st.caption(f"🔒 {tr('privacy_note', lang)}")

        problems = []
        if not name.strip():
            problems.append(tr("bad_name", lang))
        if nic and not valid_nic(nic):
            problems.append(tr("bad_nic", lang))
        if phone and not valid_phone(phone):
            problems.append(tr("bad_phone", lang))

        if st.button(f"📩 {tr('send_code', lang)}", width="stretch",
                     disabled=not (name.strip() and valid_nic(nic) and valid_phone(phone))):
            ss["su_code_shown"] = send_code(phone)
        if ss.get("su_code_shown"):
            st.info(f"📱 {tr('code_sent_sim', lang)}: **{ss['su_code_shown']}**")
            code = st.text_input(tr("enter_code", lang), key="su_code", max_chars=6)
            if st.button(f"✅ {tr('create_account', lang)}", type="primary", width="stretch"):
                if not agree:
                    st.error(tr("need_consent", lang))
                elif not check_code(phone, code):
                    st.error(tr("bad_code", lang))
                else:
                    user = register(name, nic, phone, gn, ds, district, lang)
                    ss.update(user=user, role="resident", _save_token=user["token"], su_code_shown=None)
                    st.rerun()
        elif nic or phone:
            for p in problems:
                st.caption(f"⚠️ {p}")

        st.divider()
        if st.button(f"⚡ {tr('demo_signin', lang)}", width="stretch"):
            first_gn = next(iter(next(iter(tree.values())).values()))[0] if tree else "Badulla GN (demo)"
            first_district = districts[0]
            first_ds = next(iter(tree.get(first_district, {"": []})))
            user = register("Demo resident", "200012345678", "0771234567", first_gn, first_ds,
                            first_district, lang)
            ss.update(user=user, role="resident", _save_token=user["token"])
            st.rerun()
        st.button(f"← {tr('back', lang)}", on_click=lambda: ss.pop("role", None))


# ---------- officer GN choice ----------

ALL = "__all__"


def officer_gn_options() -> list[str]:
    from core.spots import SPOTS
    names = {s["gn_division"] for s in SPOTS.values()}
    try:
        from core.storage import load_reports
        names |= {r["gn"] for r in load_reports() if r.get("gn")}
    except Exception:
        pass
    return [ALL] + sorted(names)


# ---------- location ----------

def get_location(key: str = "geo") -> tuple[float, float] | None:
    """Ask the browser for the phone's location (after the person presses a button).

    Returns (lat, lng) once known, else None. Kept in session_state["loc"].
    """
    ss = st.session_state
    if ss.get("loc"):
        return ss["loc"]
    if not ss.get("_want_loc") or get_geolocation is None:
        return None
    value = get_geolocation(component_key=key)
    if value and isinstance(value, dict) and value.get("coords"):
        c = value["coords"]
        ss["loc"] = (round(float(c["latitude"]), 6), round(float(c["longitude"]), 6))
        ss["_want_loc"] = False
        return ss["loc"]
    if value and isinstance(value, dict) and value.get("error"):
        ss["_want_loc"] = False
        ss["_loc_failed"] = True
    return None


# ---------- display pieces ----------

def rain_bar(mm: float, lang: str) -> None:
    """A bar from 0 to 200 mm with NBRI's 75 / 100 / 150 mm marks."""
    mm = float(mm or 0)
    top = 200.0
    pct = max(0.0, min(mm, top)) / top * 100
    colour = ("#D32F2F" if mm >= 150 else "#E68A00" if mm >= 100 else "#C9A200" if mm >= 75 else "#2E7D32")
    marks = "".join(
        f"<div style='position:absolute;left:{v / top * 100:.1f}%;top:-4px;bottom:-4px;border-left:2px dashed {c}'></div>"
        f"<div style='position:absolute;left:{v / top * 100:.1f}%;top:-20px;transform:translateX(-50%);"
        f"font-size:.72rem;font-weight:700;color:{c}'>L{n}</div>"
        for n, v, c in [(1, 75, "#A68600"), (2, 100, "#C46F00"), (3, 150, "#B71C1C")])
    st.markdown(
        f"<div style='font-weight:600;margin-bottom:1.3rem'>🌧️ {html.escape(tr('rain_scale', lang))}: "
        f"<span style='color:{colour}'>{mm:.0f} mm</span></div>"
        f"<div style='position:relative;height:22px;background:#EFE6D3;border-radius:11px'>"
        f"<div style='width:{pct:.1f}%;height:100%;background:{colour};border-radius:11px'></div>{marks}</div>"
        f"<div style='font-size:.75rem;color:#6B6257;margin:.35rem 0 .8rem'>NBRI: L1 75 mm · L2 100 mm · L3 150 mm</div>",
        unsafe_allow_html=True)


def emergency_card(lat: float | None, lng: float | None, lang: str) -> None:
    from core.emergency import EMERGENCY_NUMBERS, hospitals_link
    calls = " ".join(
        f"<a href='tel:{n['number']}' style='display:inline-block;margin:.2rem .4rem .2rem 0;padding:.45rem .8rem;"
        f"border-radius:10px;background:#7A1230;color:#fff;text-decoration:none;font-weight:700'>"
        f"📞 {n['number']} · {html.escape(n['name'])}</a>" for n in EMERGENCY_NUMBERS)
    hosp = (f"<div style='margin-top:.4rem'><a href='{hospitals_link(lat, lng)}' target='_blank'>"
            f"🏥 {html.escape(tr('nearest_hospital', lang))}</a></div>") if lat is not None and lng is not None else ""
    st.markdown(f"<div style='background:#fff;border:1px solid #EAD9B5;border-radius:12px;padding:.8rem 1rem'>"
                f"<div style='font-weight:700;margin-bottom:.3rem'>🆘 {html.escape(tr('emergency', lang))}</div>"
                f"{calls}{hosp}</div>", unsafe_allow_html=True)


HAZARD_COLOURS = {"completely_blocked": "#D32F2F", "one_lane_blocked": "#E68A00",
                  "passable_with_caution": "#C9A200"}


def hazard_card(h: dict, lang: str) -> None:
    from core.hazards import maps_link
    cleared = h.get("status") == "cleared"
    colour = "#2E7D32" if cleared else HAZARD_COLOURS.get(h.get("blockage"), "#777")
    kind = (h.get("hazard_type") or "").replace("_", " ")
    road = f" · {html.escape(h['road'])}" if h.get("road") else ""
    dist = f" · {h['distance_km']} {html.escape(tr('km_away', lang))}" if h.get("distance_km") is not None else ""
    blockage = tr(f"blk_{h.get('blockage')}", lang) if h.get("blockage") and not cleared else ""
    note = f"<div style='color:#6B6257'>{html.escape(h['gn_note'])}</div>" if h.get("gn_note") else ""
    st.markdown(
        f"<div style='border-left:6px solid {colour};background:#fff;border-radius:10px;padding:.6rem .9rem;margin:.4rem 0'>"
        f"<div style='font-weight:700'>{'✅' if cleared else '🚧'} {html.escape(kind.capitalize())}{road}</div>"
        f"<div style='color:{colour};font-weight:600'>{html.escape(blockage or tr('hz_cleared', lang))}"
        f" · {html.escape(tr('hz_' + h.get('status', 'verified'), lang))}{dist}</div>"
        f"<div style='color:#6B6257;font-size:.85rem'>{html.escape(str(h.get('gn') or ''))} · "
        f"{ui.nice_time(h.get('updated_at'))}</div>{note}"
        f"<a href='{maps_link(h)}' target='_blank'>🗺️ {html.escape(tr('open_maps', lang))}</a></div>",
        unsafe_allow_html=True)
