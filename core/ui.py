"""core/ui.py — look and feel, language and role screens (owner: Imara).

Shared by app.py and the pages: styling, translated labels, level colours,
the language screen, the "who are you?" screen and the sidebar account box.
"""

from __future__ import annotations

import hmac
import html
import os

import streamlit as st

try:
    from core.i18n import t as _t, LANGS
except ImportError:  # Heashalla's i18n.py not pulled yet
    LANGS = {"en": "English", "si": "සිංහල", "ta": "தமிழ்"}

    def _t(key: str, lang: str) -> str:
        return key

# Shown if i18n.py has no word for a key (i18n falls back to English, then to the key itself).
# Keys after "NEW" are not in the plan's minimum list — ask Heashalla to add them to i18n.py.
ENGLISH = {
    "app_title": "BimSanna",
    "choose_language": "Choose your language",
    "choose_spot": "Where is the crack?",
    "take_photo": "Take a photo",
    "upload_photo": "Or upload a photo",
    "check_button": "Check this photo",
    "checking": "Checking the photo…",
    "level_red": "Level 3 — Evacuate now",
    "level_amber": "Level 2 — Be ready",
    "level_yellow": "Level 1 — Watch",
    "level_green": "No warning signs",
    "reasons": "Why",
    "followup_needed": "Please take a new photo of this spot",
    "officer_title": "GN Officer",
    "urgent_alerts": "Urgent alerts",
    "confirm_alert": "Confirm and alert residents",
    "dismiss_alert": "Dismiss (false alarm)",
    "dismiss_reason": "Reason for dismissing",
    "messages_sent": "Messages sent to residents",
    "waiting_for_photo": "Waiting for a new photo",
    "news_title": "Latest landslide warnings",
    "status_new": "New",
    "status_visited": "Visited",
    "status_closed": "Closed",
    # NEW
    "app_subtitle": "Photograph a crack. Get a landslide warning in your language.",
    "describe_note": "Describe what you see (optional)",
    "demo_mode": "Demo mode (Cyclone Ditwah rainfall)",
    "previous_photo": "Previous photo of this spot",
    "same_angle_hint": "Only if it is safe to go there: take the new photo from the same place and angle as before. A pen or a slipper next to the crack helps show its size.",
    "your_message": "What to do",
    "machine_translated": "Machine translated",
    "ai_written": "Written by AI",
    "show_original": "Show original",
    "reported_in": "Reported in",
    "summary": "Summary",
    "rain_24h": "Rain, last 24 h",
    "rain_72h": "Rain, last 72 h",
    "officer_name": "Your name",
    "no_reports": "No reports yet.",
    "no_alerts": "No urgent alerts right now.",
    "status": "Status",
    "open_report": "Open",
    "map_title": "Map",
    "all_reports": "Reports",
    "go_report": "Report a crack",
    "go_officer": "Alerts and reports",
    "need_photo": "Take or upload a photo first.",
    "error_check": "The check did not finish. Please try again.",
    "alert_dismissed": "Alert dismissed.",
    "details": "Details",
    "latest_photo": "This photo",
    "role_title": "Who are you?",
    "role_resident": "I live here",
    "role_resident_sub": "Report a crack near my home",
    "role_officer": "I am a GN officer",
    "role_officer_sub": "See reports and send alerts",
    "officer_pin": "Officer PIN",
    "wrong_pin": "Wrong PIN.",
    "continue": "Continue",
    "back": "Back",
    "change_role": "Change role",
    "signed_in_as": "Signed in as",
    "resident": "Resident",
    "step_place": "1 · Choose the place",
    "step_photo": "2 · Take a photo of the crack",
    "step_note": "3 · Tell us more",
    "count_red": "Red",
    "count_amber": "Amber",
    "count_green": "Green",
    "count_alerts": "Open alerts",
}

# Sinhala and Tamil for the labels that are not in Heashalla's i18n.py yet.
# DRAFTS — send to Heashalla so native speakers check them and she can move them into i18n.py.
SINHALA = {
    "app_subtitle": "ඉරිතැලීමක ඡායාරූපයක් ගන්න. ඔබේ භාෂාවෙන් නායයෑම් අනතුරු ඇඟවීමක් ලබා ගන්න.",
    "describe_note": "ඔබ දකින දේ විස්තර කරන්න (අවශ්‍ය නම් පමණක්)",
    "demo_mode": "ආදර්ශන ක්‍රමය (දිට්වා සුළි කුණාටුවේ වර්ෂාපතනය)",
    "previous_photo": "මෙම ස්ථානයේ පෙර ඡායාරූපය",
    "same_angle_hint": "එහි යාම ආරක්ෂිත නම් පමණක්: නව ඡායාරූපය පෙර ස්ථානයේ සිටම එකම කෝණයෙන් ගන්න. ඉරිතැලීම අසල පෑනක් හෝ සෙරෙප්පුවක් තැබීමෙන් එහි ප්‍රමාණය පෙන්වයි.",
    "your_message": "ඔබ කළ යුතු දේ",
    "machine_translated": "යන්ත්‍ර පරිවර්තනය",
    "ai_written": "AI මගින් ලියන ලදී",
    "show_original": "මුල් පිටපත පෙන්වන්න",
    "reported_in": "වාර්තා කළ භාෂාව",
    "summary": "සාරාංශය",
    "rain_24h": "වර්ෂාව, පසුගිය පැය 24",
    "rain_72h": "වර්ෂාව, පසුගිය පැය 72",
    "officer_name": "ඔබේ නම",
    "no_reports": "තවම වාර්තා නැත.",
    "no_alerts": "දැනට හදිසි අනතුරු ඇඟවීම් නැත.",
    "status": "තත්ත්වය",
    "open_report": "විවෘත කරන්න",
    "map_title": "සිතියම",
    "all_reports": "වාර්තා",
    "go_report": "ඉරිතැලීමක් වාර්තා කරන්න",
    "go_officer": "අනතුරු ඇඟවීම් සහ වාර්තා",
    "need_photo": "පළමුව ඡායාරූපයක් ගන්න, නැතහොත් උඩුගත කරන්න.",
    "error_check": "පරීක්ෂාව අවසන් නොවීය. කරුණාකර නැවත උත්සාහ කරන්න.",
    "alert_dismissed": "අනතුරු ඇඟවීම ඉවත් කරන ලදී.",
    "latest_photo": "මෙම ඡායාරූපය",
    "role_title": "ඔබ කවුද?",
    "role_resident": "මම මෙහි පදිංචිකරුවෙක්",
    "role_resident_sub": "මගේ නිවස අසල ඉරිතැලීමක් වාර්තා කරන්න",
    "role_officer": "මම ග්‍රාම නිලධාරී",
    "role_officer_sub": "වාර්තා බලා අනතුරු ඇඟවීම් යවන්න",
    "officer_pin": "නිලධාරී PIN අංකය",
    "wrong_pin": "PIN අංකය වැරදියි.",
    "continue": "ඉදිරියට",
    "back": "ආපසු",
    "change_role": "භූමිකාව වෙනස් කරන්න",
    "signed_in_as": "පිවිසී ඇත්තේ",
    "resident": "පදිංචිකරු",
    "step_place": "1 · ස්ථානය තෝරන්න",
    "step_photo": "2 · ඉරිතැලීමේ ඡායාරූපයක් ගන්න",
    "step_note": "3 · තවත් විස්තර කියන්න",
    "count_red": "රතු",
    "count_amber": "කහ",
    "count_green": "කොළ",
    "count_alerts": "විවෘත අනතුරු ඇඟවීම්",
    "officer_title": "ග්‍රාම නිලධාරී",
    "details": "විස්තර",
}

TAMIL = {
    "app_subtitle": "விரிசலைப் படம் எடுங்கள். உங்கள் மொழியில் மண்சரிவு எச்சரிக்கையைப் பெறுங்கள்.",
    "describe_note": "நீங்கள் பார்ப்பதை விவரியுங்கள் (விரும்பினால்)",
    "demo_mode": "செயல்விளக்க முறை (டித்வா சூறாவளி மழைப்பொழிவு)",
    "previous_photo": "இந்த இடத்தின் முந்தைய படம்",
    "same_angle_hint": "அங்கு செல்வது பாதுகாப்பானது என்றால் மட்டும்: புதிய படத்தை முன்பு போல அதே இடத்திலிருந்து அதே கோணத்தில் எடுங்கள். வெடிப்பின் அருகில் ஒரு பேனா அல்லது செருப்பு வைத்தால் அதன் அளவு தெரியும்.",
    "your_message": "நீங்கள் செய்ய வேண்டியது",
    "machine_translated": "இயந்திர மொழிபெயர்ப்பு",
    "ai_written": "AI எழுதியது",
    "show_original": "மூலத்தைக் காட்டு",
    "reported_in": "அறிவித்த மொழி",
    "summary": "சுருக்கம்",
    "rain_24h": "மழை, கடந்த 24 மணி நேரம்",
    "rain_72h": "மழை, கடந்த 72 மணி நேரம்",
    "officer_name": "உங்கள் பெயர்",
    "no_reports": "இன்னும் அறிக்கைகள் இல்லை.",
    "no_alerts": "தற்போது அவசர எச்சரிக்கைகள் இல்லை.",
    "status": "நிலை",
    "open_report": "திற",
    "map_title": "வரைபடம்",
    "all_reports": "அறிக்கைகள்",
    "go_report": "விரிசலைப் புகாரளிக்க",
    "go_officer": "எச்சரிக்கைகளும் அறிக்கைகளும்",
    "need_photo": "முதலில் ஒரு படத்தை எடுக்கவும் அல்லது பதிவேற்றவும்.",
    "error_check": "சரிபார்ப்பு முடியவில்லை. மீண்டும் முயற்சிக்கவும்.",
    "alert_dismissed": "எச்சரிக்கை நிராகரிக்கப்பட்டது.",
    "latest_photo": "இந்தப் படம்",
    "role_title": "நீங்கள் யார்?",
    "role_resident": "நான் இங்கு வசிப்பவர்",
    "role_resident_sub": "என் வீட்டருகே உள்ள விரிசலைப் புகாரளிக்க",
    "role_officer": "நான் கிராம அலுவலர்",
    "role_officer_sub": "அறிக்கைகளைப் பார்த்து எச்சரிக்கைகளை அனுப்ப",
    "officer_pin": "அலுவலர் PIN எண்",
    "wrong_pin": "PIN எண் தவறு.",
    "continue": "தொடர்க",
    "back": "பின்செல்",
    "change_role": "பங்கை மாற்று",
    "signed_in_as": "உள்நுழைந்தவர்",
    "resident": "குடியிருப்பாளர்",
    "step_place": "1 · இடத்தைத் தேர்ந்தெடுக்கவும்",
    "step_photo": "2 · விரிசலைப் படம் எடுக்கவும்",
    "step_note": "3 · மேலும் கூறுங்கள்",
    "count_red": "சிவப்பு",
    "count_amber": "மஞ்சள்",
    "count_green": "பச்சை",
    "count_alerts": "திறந்த எச்சரிக்கைகள்",
    "officer_title": "கிராம அலுவலர்",
    "details": "விவரங்கள்",
}

DRAFTS = {"si": SINHALA, "ta": TAMIL}

LEVEL_COLOURS = {"red": "#D32F2F", "amber": "#E68A00", "yellow": "#C9A200", "green": "#2E7D32"}
LEVEL_SOFT = {"red": "#FDECEA", "amber": "#FFF3DC", "yellow": "#FFF9D6", "green": "#E8F5E9"}
LEVEL_ICONS = {"red": "⚠️", "amber": "⏳", "yellow": "👀", "green": "✅"}
LEVEL_ORDER = {"red": 0, "amber": 1, "yellow": 2, "green": 3}
STATUSES = ["new", "visited", "closed"]

# Sri Lankan palette: deep maroon, temple gold, saffron, flag green, ola-leaf cream
MAROON, GOLD, SAFFRON, GREEN, CREAM = "#1D4B36", "#E0A11B", "#E36414", "#1D4B36", "#F3F6F4"


def logo(size: int = 44) -> str:
    return LOGO_SVG.replace("width='44' height='44'", f"width='{size}' height='{size}'")


# Hill country under a rising sun, with a crack running down the slope.
LOGO_SVG = (
    "<svg width='44' height='44' viewBox='0 0 44 44' xmlns='http://www.w3.org/2000/svg' "
    "style='flex-shrink:0'>"
    "<rect width='44' height='44' rx='10' fill='#1D4B36'/>"
    ""
    "<circle cx='29' cy='15' r='5' fill='#E0A11B'/>"
    "<path d='M5 35 L16 16 L22 25 L27 19 L39 35 Z' fill='#F3F6F4'/>"
    "<path d='M5 35 L13 27 L19 31 L27 25 L39 35 Z' fill='#7FB08F'/>"
    "<path d='M16 16 L18 21 L15 24 L18 28' stroke='#E36414' stroke-width='2' fill='none' "
    "stroke-linecap='round' stroke-linejoin='round'/></svg>"
)

# A row of lotus petals (palapethi-style border), used under headers and as dividers.
_PETALS = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='28' height='14'>"
           "<path d='M0 14 Q7 -2 14 14 Z' fill='%23E8A317'/>"
           "<path d='M14 14 Q21 -2 28 14 Z' fill='%23E36414'/>"
           "<circle cx='14' cy='12' r='1.6' fill='%237A1230'/></svg>")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;600;700&family=Noto+Sans+Sinhala:wght@400;600;700&family=Noto+Sans+Tamil:wght@400;600;700&family=Noto+Serif:wght@700&family=Noto+Serif+Sinhala:wght@700&family=Noto+Serif+Tamil:wght@700&display=swap');
html, body, [class*="st-"], .stMarkdown, button, input, textarea {
  font-family: 'Noto Sans', 'Noto Sans Sinhala', 'Noto Sans Tamil', sans-serif;
}
[data-testid="stIconMaterial"], .material-symbols-rounded, [class*="material-symbols"] {
  font-family: 'Material Symbols Rounded' !important;
}
#MainMenu, footer, [data-testid="stToolbarActions"], [data-testid="stDecoration"] {display: none;}
.block-container {padding-top: 3.2rem; max-width: 1100px;}
.stApp {background: #F3F6F4;}
h1, h2, h3, h4 {color: #163A2A;}

/* sidebar: maroon with a gold edge */
section[data-testid="stSidebar"] {background: linear-gradient(180deg, #1D4B36 0%, #163A2A 100%);
                                  border-right: 4px solid #E0A11B;}
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
section[data-testid="stSidebar"] label p {color: #F3F6F4;}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color: #C9DDD0;}
section[data-testid="stSidebar"] button p {color: #163A2A !important; font-weight:600;}

/* header band */
.bs-band {background: linear-gradient(90deg, #1D4B36 0%, #9B1B3F 55%, #1D4B36 100%);
          border-radius: 18px 18px 0 0; padding: .9rem 1.3rem; display:flex; align-items:center; gap:.9rem;}
.bs-band .name {font-family:'Noto Serif','Noto Serif Sinhala','Noto Serif Tamil',serif; font-size:1.7rem;
                font-weight:700; color:#F3F6F4; line-height:1.1;}
.bs-band .tag {color:#C9DDD0; font-size:.95rem;}
.bs-petals {height:14px; background: url("PETALS") repeat-x; background-size:28px 14px; margin-bottom:1.1rem;}
.bs-petals.round {border-radius: 0 0 6px 6px;}

/* welcome screens */
.bs-center {text-align:center; margin: 2.2rem 0 .6rem;}
.bs-center .name {font-family:'Noto Serif',serif; font-size:2.7rem; font-weight:700; color:#1D4B36; margin-top:.4rem;}
.bs-center .greet {font-family:'Noto Serif Sinhala','Noto Serif Tamil','Noto Serif',serif; font-size:1.6rem;
                   color:#1D4B36; font-weight:700; margin-top:.2rem;}
.bs-center .tag {color:#6B5A48; font-size:1.05rem; margin-top:.4rem;}
.bs-center-petals {height:14px; width:280px; margin:0 auto 1.6rem; background:url("PETALS") repeat-x; background-size:28px 14px;}

/* cards and steps */
div[data-testid="stElementContainer"]:has(iframe[title*="streamlit_js_eval"]) {height:0; overflow:hidden; margin:0;}
.bs-step {display:flex; align-items:center; gap:.6rem; font-weight:700; color:#163A2A; font-size:1.05rem; margin:.9rem 0 .3rem;}
.bs-step .num {background:#E0A11B; color:#163A2A; width:1.8rem; height:1.8rem; border-radius:50%;
               display:inline-flex; align-items:center; justify-content:center; font-size:.95rem;}

/* result */
.bs-level {border-radius:18px; padding:1.4rem 1.6rem; color:white; display:flex; align-items:center; gap:1rem;
           box-shadow:0 4px 14px rgba(0,0,0,.12);}
.bs-level .icon {font-size:2.6rem;}
.bs-level .title {font-size:1.9rem; font-weight:700; line-height:1.15;}
.bs-level .place {opacity:.92; font-size:1rem;}
.bs-message {font-size:1.35rem; line-height:1.65; padding:1.1rem 1.3rem; border-radius:14px;
             border-left:8px solid; background:#FFFFFF; box-shadow:0 1px 4px rgba(90,14,36,.08);}
.bs-pill {display:inline-block; padding:.15rem .6rem; border-radius:999px; font-size:.8rem;
          font-weight:600; margin-right:.3rem;}

/* big choice buttons (language + role screens) */
.st-key-bigchoice button {min-height:5.2rem; border-radius:18px; border:2px solid #E0A11B;
                          background:#FFFFFF; box-shadow:0 2px 0 #E0A11B;}
.st-key-bigchoice button:hover {background:#1D4B36; border-color:#1D4B36;}
.st-key-bigchoice button:hover p {color:#F3F6F4;}
.st-key-bigchoice button p {font-size:1.6rem; font-weight:700; color:#163A2A;}
.st-key-rolechoice button {min-height:7rem; border-radius:18px; border:2px solid #E0A11B; background:#FFFFFF;
                           box-shadow:0 2px 0 #E0A11B;}
.st-key-rolechoice button:hover {border-color:#1D4B36; background:#FFF8EA;}
.st-key-rolechoice button p {font-size:1.25rem; line-height:1.5; color:#2B2620;}
.st-key-rolechoice button * {white-space:normal !important; overflow:visible !important;
                             text-overflow:clip !important;}

/* alert box */
[class*="st-key-alertbox"] {border:2px solid #D32F2F; background:#FDECEA; border-radius:16px; padding:1rem 1.2rem;}

/* metrics, buttons, tabs */
[data-testid="stMetric"] {background:#FFFFFF; border:1px solid #EAD9B5; border-top:4px solid #E0A11B;
                          border-radius:14px; padding:.7rem 1rem;}
[data-testid="stMetricValue"] {font-weight:700; color:#163A2A;}
.stButton > button[kind="primary"], .stFormSubmitButton > button {border-radius:12px; font-weight:700;
    min-height:3rem; background:#1D4B36; border-color:#1D4B36; color:#FFFFFF;}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button:hover {background:#E0A11B;
    border-color:#E0A11B; color:#163A2A;}
.stTabs [aria-selected="true"] {color:#1D4B36 !important;}
[data-testid="stVerticalBlockBorderWrapper"] {background:#FFFFFF; border-color:#EAD9B5 !important;}
/* ===== modern look (Tue 8 Dec): tea-country greens, contour-line hero, mixed radii ===== */
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@600;700;800&display=swap');
:root {--tea:#1D4B36; --tea-dark:#0F2A1E; --mist:#F3F6F4; --ink:#1B2620; --muted:#5B6B63;
       --saffron:#E0A11B; --laterite:#9E3B22; --line:#D7E0DA; --r-sm:8px; --r-md:12px;}
.stApp {background: var(--mist); color: var(--ink);}
h1, h2, h3, h4 {font-family: 'Sora', 'Noto Sans Sinhala', 'Noto Sans Tamil', sans-serif !important;
                color: var(--tea-dark); font-weight: 700; letter-spacing: -.01em;}
[data-testid="stHeaderActionElements"] {display: none;}
section[data-testid="stSidebar"] {background: var(--tea-dark); border-right: none;}
section[data-testid="stSidebar"] button {border-radius: var(--r-sm); background: transparent; border: 1px solid #3F7A5A; color: #F3F6F4;}
section[data-testid="stSidebar"] button p, section[data-testid="stSidebar"] button div {color: #F3F6F4 !important;}
section[data-testid="stSidebar"] button:hover {background: #1D4B36; border-color: #8DB89E;}
.bs-petals, .bs-center-petals {display: none;}

/* hero: landscape with contour lines, title card overlapping its lower edge */
.bs-hero {position: relative; margin: 0 0 4.2rem; border-radius: 0 0 var(--r-md) var(--r-md); overflow: visible;}
.bs-hero svg.land {display: block; width: 100%; height: 190px; border-radius: var(--r-md);}
.bs-hero .card {position: absolute; left: 1.6rem; bottom: -2.8rem; background: #fff; border-radius: var(--r-md);
                padding: 1rem 1.4rem; display: flex; gap: .9rem; align-items: center; max-width: 560px;
                box-shadow: 0 10px 30px rgba(15,42,30,.12); border-left: 5px solid var(--saffron);}
.bs-hero .card .name {font-family: 'Sora', sans-serif; font-weight: 800; font-size: 1.5rem; color: var(--tea-dark);
                      line-height: 1.1;}
.bs-hero .card .tag {color: var(--muted); font-size: .95rem; margin-top: .15rem;}
.bs-hero.big svg.land {height: 300px;}
.bs-hero.big .card {left: 50%; transform: translateX(-50%); bottom: -3.4rem; flex-direction: column; text-align: center;
                    max-width: 640px; width: calc(100% - 2rem); border-left: none; border-top: 5px solid var(--saffron);}
.bs-hero.big .card .name {font-size: 2.1rem;}
.bs-hero.big .card .greet {font-family: 'Noto Sans Sinhala', 'Noto Sans Tamil', sans-serif; color: var(--tea);
                           font-weight: 700; font-size: 1.15rem;}
.bs-band, .bs-center {display: none;}

/* steps: a short saffron rule, not a badge */
.bs-step {display: flex; align-items: center; gap: .6rem; font-family: 'Sora', 'Noto Sans Sinhala', 'Noto Sans Tamil', sans-serif;
          font-weight: 700; color: var(--tea-dark); font-size: 1.1rem; margin: 1.6rem 0 .5rem; border: none;}
.bs-step .num {background: none; color: var(--saffron); width: auto; height: auto; font-size: 1.1rem; border-radius: 0;}

/* result */
.bs-level {border-radius: var(--r-md); padding: 1.3rem 1.5rem; box-shadow: none;}
.bs-message {border-radius: 0 var(--r-md) var(--r-md) 0; border: 1px solid var(--line); border-left: 6px solid;
             background: #fff; font-size: 1.2rem; box-shadow: none;}

/* choices */
.st-key-bigchoice button {border-radius: var(--r-md); border: 1px solid var(--line); background: #fff; box-shadow: none;
                          min-height: 4.6rem;}
.st-key-bigchoice button:hover {background: var(--tea); border-color: var(--tea);}
.st-key-bigchoice button:hover p {color: #fff;}
.st-key-bigchoice button p {color: var(--tea-dark); font-size: 1.5rem;}
.st-key-rolechoice button {border-radius: var(--r-md); border: 1px solid var(--line); background: #fff; box-shadow: none;}
.st-key-rolechoice button:hover {border-color: var(--tea); background: #EEF4F0;}

/* metrics: a number with a coloured base line */
[data-testid="stMetric"] {background: #fff; border: 1px solid var(--line); border-top: none;
                          border-bottom: 3px solid var(--tea); border-radius: var(--r-md) var(--r-md) 0 0; padding: .8rem 1rem;}
[data-testid="stMetricValue"] {font-family: 'Sora', sans-serif; color: var(--tea-dark); font-weight: 800;}

/* buttons, inputs, containers */
.stButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] button {border-radius: var(--r-sm);}
.stButton > button[kind="primary"], .stFormSubmitButton > button {background: var(--tea); border-color: var(--tea);
    color: #fff; font-weight: 700; min-height: 2.9rem;}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button:hover {background: var(--tea-dark);
    border-color: var(--tea-dark); color: #fff;}
input, textarea, [data-baseweb="select"] > div, [data-baseweb="input"] {border-radius: var(--r-sm) !important;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius: var(--r-md) !important; border-color: var(--line) !important;
                                               background: #fff;}
[data-testid="stAlert"] {border-radius: var(--r-sm);}
[data-testid="stPills"] button {border-radius: 999px;}
.stTabs [data-baseweb="tab-highlight"] {background: var(--saffron);}
.stTabs [aria-selected="true"] {color: var(--tea-dark) !important; font-weight: 700;}
</style>
""".replace("PETALS", _PETALS)


def apply_style() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def _i18n(key: str, lang: str) -> str | None:
    try:
        text = _t(key, lang)
    except Exception:
        return None
    return None if not text or text == key else text


def tr_or(key: str, lang: str | None, default: str | None) -> str | None:
    """Label in the chosen language, or `default` if nobody has written this word yet.

    Order: Heashalla's i18n.py → the drafts above → English.
    If i18n.py only has the English word, our Sinhala/Tamil draft is shown instead.
    """
    lang = lang or st.session_state.get("lang", "en")
    text = _i18n(key, lang)
    draft = DRAFTS.get(lang, {}).get(key)
    if text and not (draft and lang != "en" and text == _i18n(key, "en")):
        return text
    return draft or ENGLISH.get(key) or (_i18n(key, "en") if lang != "en" else None) or default


def tr(key: str, lang: str | None = None) -> str:
    """Label in the chosen language; never shows a raw key to the user."""
    return tr_or(key, lang, key)


_LAND = None


def _landscape(height: int = 190) -> str:
    """Hill-country picture drawn in SVG: layered ridges, tea-terrace contour lines, a rain band.
    No photo files, so it loads offline and on slow mobile data."""
    global _LAND
    if _LAND is None:
        ridges = [("#C9DDD0", "M0 120 C120 70 210 95 320 60 C430 25 520 80 640 55 C760 30 860 70 1000 40 L1000 200 L0 200 Z"),
                  ("#8DB89E", "M0 150 C140 110 230 135 360 100 C470 70 560 120 700 95 C820 75 900 110 1000 85 L1000 200 L0 200 Z"),
                  ("#3F7A5A", "M0 175 C150 140 260 165 400 135 C520 110 640 150 760 130 C860 115 930 140 1000 125 L1000 200 L0 200 Z"),
                  ("#1D4B36", "M0 200 L0 185 C160 165 300 190 460 170 C600 152 760 182 1000 160 L1000 200 Z")]
        paths = "".join(f"<path d='{d}' fill='{c}'/>" for c, d in ridges)
        lines = "".join(
            f"<path d='M{x0} {y} C{x0+90} {y-14} {x0+170} {y+6} {x0+260} {y-8}' fill='none' stroke='#E9F2EC' "
            f"stroke-opacity='.55' stroke-width='1.4'/>"
            for x0, y in [(400, 110), (410, 118), (420, 126), (680, 104), (690, 112), (120, 142)])
        rain = "".join(f"<line x1='{x}' y1='{8 + (x % 17)}' x2='{x - 10}' y2='{40 + (x % 23)}' stroke='#5E7C8E' "
                       f"stroke-opacity='.35' stroke-width='1.3'/>" for x in range(560, 1000, 22))
        _LAND = (f"<svg class='land' viewBox='0 0 1000 200' preserveAspectRatio='xMidYMax slice' "
                 f"xmlns='http://www.w3.org/2000/svg' role='img' aria-label='Hill country'>"
                 f"<defs><linearGradient id='sky' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#DCE7EE'/>"
                 f"<stop offset='1' stop-color='#EEF4F0'/></linearGradient></defs>"
                 f"<rect width='1000' height='200' fill='url(#sky)'/>{rain}{paths}{lines}</svg>")
    return _LAND


def brand_header(subtitle: str | None = None, centered: bool = False, greeting: str | None = None) -> None:
    tag = f"<div class='tag'>{html.escape(subtitle)}</div>" if subtitle else ""
    if centered:
        greet = f"<div class='greet'>{html.escape(greeting)}</div>" if greeting else ""
        st.markdown(f"<div class='bs-hero big'>{_landscape()}<div class='card'>{logo(64)}"
                    f"<div><div class='name'>BimSanna</div>{greet}{tag}</div></div></div>", unsafe_allow_html=True)
        return
    st.markdown(f"<div class='bs-hero'>{_landscape()}<div class='card'>{logo(46)}"
                f"<div><div class='name'>BimSanna</div>{tag}</div></div></div>", unsafe_allow_html=True)


# ---------- language screen ----------

def _set(**values) -> None:
    st.session_state.update(values)


def language_screen() -> None:
    brand_header("භාෂාව තෝරන්න · மொழியைத் தேர்ந்தெடுக்கவும் · Choose your language", centered=True,
                 greeting="ආයුබෝවන් · வணக்கம் · Welcome")
    _, mid, _ = st.columns([1, 3, 1])
    with mid.container(key="bigchoice"):
        for code in ["si", "ta", "en"]:
            st.button(LANGS.get(code, code), key=f"lang_btn_{code}", width="stretch",
                      on_click=_set, kwargs={"lang": code})


# ---------- role screen ("who are you?") ----------

def _officer_pin() -> str:
    return os.getenv("OFFICER_PIN", "").strip()


def role_screen() -> None:
    lang = st.session_state.get("lang", "en")
    brand_header(tr("app_subtitle", lang), centered=True)
    _, mid, _ = st.columns([1, 3, 1])

    if st.session_state.get("_officer_form"):
        from core.ui_extra import ALL, gn_picker
        with mid.container(border=True):
            st.markdown(f"### {tr('role_officer', lang)}")
            name = st.text_input(tr("officer_name", lang), key="of_name")
            all_div = st.toggle(tr("all_divisions", lang), value=True, key="of_all")
            gn = ALL if all_div else gn_picker(lang, "of")
            pin = st.text_input(tr("officer_pin", lang), type="password", key="of_pin") if _officer_pin() else ""
            ok = st.button(tr("continue", lang), type="primary", width="stretch", key="of_go")
        mid.button(f"{tr('back', lang)}", on_click=_set, kwargs={"_officer_form": False})
        if ok:
            if _officer_pin() and not hmac.compare_digest(pin.strip(), _officer_pin()):
                mid.error(tr("wrong_pin", lang))
            elif not name.strip():
                mid.error(tr("officer_name", lang) + " ?")
            else:
                _set(role="officer", officer_name=name.strip(), officer_gn=gn, _officer_form=False)
                st.rerun()
        return

    mid.markdown(f"<h3 style='text-align:center'>{html.escape(tr('role_title', lang))}</h3>",
                 unsafe_allow_html=True)
    with mid.container(key="rolechoice"):
        a, b = st.columns(2)
        a.button(f"🏠  **{tr('role_resident', lang)}**  \n{tr('role_resident_sub', lang)}",
                 key="role_resident", width="stretch", on_click=_set, kwargs={"role": "resident"})
        b.button(f"🛡️  **{tr('role_officer', lang)}**  \n{tr('role_officer_sub', lang)}",
                 key="role_officer", width="stretch", on_click=_set, kwargs={"_officer_form": True})


# ---------- sidebar ----------

def _change_role() -> None:
    for k in ("role", "officer_name", "officer_gn", "result", "_officer_form", "loc", "_want_loc"):
        st.session_state.pop(k, None)


def _sign_out() -> None:
    st.session_state["_forget_login"] = True
    for k in ("user", "role", "officer_name", "officer_gn", "result", "loc", "_want_loc", "_officer_form"):
        st.session_state.pop(k, None)


def sidebar_account() -> None:
    lang = st.session_state["lang"]
    role = st.session_state.get("role")
    with st.sidebar:
        st.markdown(f"<div style='display:flex;align-items:center;gap:.6rem;margin-bottom:.6rem'>{logo(40)}"
                    f"<span style='font-family:Sora,sans-serif;font-size:1.35rem;font-weight:800;color:#F3F6F4'>"
                    f"BimSanna</span></div>", unsafe_allow_html=True)
        user = st.session_state.get("user")
        if role == "officer":
            gn = st.session_state.get("officer_gn")
            gn_txt = tr("all_divisions", lang) if not gn or gn == "__all__" else gn
            st.caption(f"{tr('signed_in_as', lang)}: 🛡️ {st.session_state.get('officer_name', '')}  \n🏛️ {gn_txt}")
        elif user:
            st.caption(f"{tr('signed_in_as', lang)}: 🏠 {user['name']}  \n🏛️ {user.get('home_gn', '')}  \n"
                       f"🪪 {user.get('nic_masked', '')} · 📱 {user.get('phone', '')}")
        st.button(tr("change_role", lang), on_click=_change_role, width="stretch")
        st.button(tr("sign_out", lang), on_click=_sign_out, width="stretch")
        st.divider()
        st.toggle(f"{tr('demo_mode', lang)}", key="demo_mode", help=tr("demo_help", lang))
        if st.session_state.get("demo_mode"):
            st.caption(tr("demo_help", lang))


# ---------- small display helpers ----------

def level_box(level: str, lang: str, place: str = "") -> None:
    level = (level or "amber").lower()
    st.markdown(
        f"<div class='bs-level' style='background:{LEVEL_COLOURS.get(level, '#777')}'>"
        f"<div style='font-size:2.6rem'>{LEVEL_ICONS.get(level, '')}</div>"
        f"<div><div style='font-size:1.9rem;font-weight:700;line-height:1.15;color:#fff'>"
        f"{html.escape(tr('level_' + level, lang))}</div>"
        f"<div style='font-size:1rem;opacity:.92;color:#fff'>{html.escape(place)}</div></div></div>",
        unsafe_allow_html=True,
    )


def message_box(text: str, level: str) -> None:
    safe = html.escape(text).replace("\n", "<br>")
    st.markdown(f"<div class='bs-message' style='border-color:{LEVEL_COLOURS.get(level, '#777')}'>"
                f"{safe}</div>", unsafe_allow_html=True)


def pill(text: str, level: str) -> str:
    return (f"<span class='bs-pill' style='background:{LEVEL_SOFT.get(level, '#eee')};"
            f"color:{LEVEL_COLOURS.get(level, '#555')}'>{html.escape(text)}</span>")


def step(text: str) -> None:
    """'1 · Choose the place' -> gold number badge + text."""
    num, _, label = text.partition("·")
    if label:
        st.markdown(f"<div class='bs-step'><span class='num'>{html.escape(num.strip())}</span>"
                    f"{html.escape(label.strip())}</div>", unsafe_allow_html=True)
    else:
        st.markdown(f"<div class='bs-step'>{html.escape(text)}</div>", unsafe_allow_html=True)


def level_dot(level: str) -> str:
    return {"red": "🔴", "amber": "🟠", "yellow": "🟡", "green": "🟢"}.get((level or "").lower(), "⚪")


def nice_time(iso: str | None) -> str:
    if not iso:
        return ""
    return iso.replace("T", " ")[:16]
