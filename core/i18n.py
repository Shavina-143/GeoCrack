"""GeoCrack - every word on the app's screens, in 3 languages (owner: Heashalla).

Imara's pages never type words directly. They ask for a word like this:
    from core.i18n import t, LANGS
    st.button(t("check_button", lang))      # shows the button in the chosen language

STATUS: Sinhala and Tamil are DRAFTS. Ask a native speaker of each language to
read every line, then change CHECKED below to True for that language.

To edit: only change the words INSIDE the quotes " ". Don't change the key on the left.
To see everything side by side:   python -m core.i18n
"""

LANGS = {"si": "සිංහල", "ta": "தமிழ்", "en": "English"}
CHECKED = {"en": True, "si": False, "ta": False}

TEXT = {
    # ----- Start and Report page (residents) -----
    "app_title": {
        "en": "GeoCrack - Landslide warning signs",
        "si": "ජියෝක්‍රැක් - නායයෑම් අනතුරු ඇඟවීමේ ලකුණු",
        "ta": "ஜியோகிராக் - மண்சரிவு எச்சரிக்கை அறிகுறிகள்",
    },
    "choose_language": {
        "en": "Choose your language",
        "si": "ඔබේ භාෂාව තෝරන්න",
        "ta": "உங்கள் மொழியைத் தேர்ந்தெடுக்கவும்",
    },
    "choose_spot": {
        "en": "Choose your location",
        "si": "ඔබේ ස්ථානය තෝරන්න",
        "ta": "உங்கள் இடத்தைத் தேர்ந்தெடுக்கவும்",
    },
    "take_photo": {
        "en": "Take a photo of the crack or sign",
        "si": "ඉරිතැලීමේ හෝ ලකුණේ ඡායාරූපයක් ගන්න",
        "ta": "வெடிப்பு அல்லது அறிகுறியைப் புகைப்படம் எடுக்கவும்",
    },
    "upload_photo": {
        "en": "Or upload a photo",
        "si": "නැතහොත් ඡායාරූපයක් උඩුගත කරන්න",
        "ta": "அல்லது புகைப்படத்தைப் பதிவேற்றவும்",
    },
    "note_label": {
        "en": "Describe what you see (optional)",
        "si": "ඔබ දකින දේ විස්තර කරන්න (අනිවාර්ය නොවේ)",
        "ta": "நீங்கள் காண்பதை விவரிக்கவும் (விருப்பத்தேர்வு)",
    },
    "check_button": {
        "en": "Check and send",
        "si": "පරීක්ෂා කර යවන්න",
        "ta": "சரிபார்த்து அனுப்பவும்",
    },
    "checking": {
        "en": "Checking your photo...",
        "si": "ඔබේ ඡායාරූපය පරීක්ෂා කරමින්...",
        "ta": "உங்கள் புகைப்படம் சரிபார்க்கப்படுகிறது...",
    },
    "level_red": {
        "en": "Level 3 - Evacuate now",
        "si": "අදියර 3 - දැන්ම ඉවත් වන්න",
        "ta": "மட்டம் 3 - உடனே வெளியேறுங்கள்",
    },
    "level_amber": {
        "en": "Level 2 - Be ready",
        "si": "අදියර 2 - ඉවත් වීමට සූදානම් වන්න",
        "ta": "மட்டம் 2 - வெளியேறத் தயாராக இருங்கள்",
    },
    "level_yellow": {
        "en": "Level 1 - Watch",
        "si": "අදියර 1 - විමසිලිමත් වන්න",
        "ta": "மட்டம் 1 - அவதானமாக இருங்கள்",
    },
    "level_green": {
        "en": "No warning signs",
        "si": "අනතුරු ලකුණු හමු නොවීය",
        "ta": "எச்சரிக்கை அறிகுறி எதுவும் இல்லை",
    },
    "reasons": {
        "en": "Why",
        "si": "හේතු",
        "ta": "காரணங்கள்",
    },
    "followup_needed": {
        "en": "Please send a new photo of the same crack, from the same place and angle.",
        "si": "කරුණාකර එම ඉරිතැලීමේම නව ඡායාරූපයක්, එම ස්ථානයේ සිට එම කෝණයෙන් එවන්න.",
        "ta": "தயவுசெய்து அதே வெடிப்பின் புதிய புகைப்படத்தை, அதே இடத்திலிருந்து அதே கோணத்தில் அனுப்பவும்.",
    },
    "rain_24h": {
        "en": "Rain in the last 24 hours",
        "si": "පසුගිය පැය 24 තුළ වර්ෂාපතනය",
        "ta": "கடந்த 24 மணிநேர மழை",
    },
    "news_title": {
        "en": "Latest landslide warnings",
        "si": "නවතම නායයෑම් අනතුරු ඇඟවීම්",
        "ta": "சமீபத்திய மண்சரிவு எச்சரிக்கைகள்",
    },
    # ----- Officer page (Grama Niladhari) -----
    "officer_title": {
        "en": "Grama Niladhari dashboard",
        "si": "ග්‍රාම නිලධාරී පුවරුව",
        "ta": "கிராம உத்தியோகத்தர் தகவல் பலகை",
    },
    "urgent_alerts": {
        "en": "Urgent alerts",
        "si": "හදිසි අනතුරු ඇඟවීම්",
        "ta": "அவசர எச்சரிக்கைகள்",
    },
    "confirm_alert": {
        "en": "Confirm and alert residents",
        "si": "තහවුරු කර පදිංචිකරුවන්ට දැනුම් දෙන්න",
        "ta": "உறுதிசெய்து குடியிருப்பாளர்களுக்கு அறிவிக்கவும்",
    },
    "dismiss_alert": {
        "en": "Dismiss (false alarm)",
        "si": "ඉවත් කරන්න (වැරදි අනතුරු ඇඟවීමක්)",
        "ta": "நிராகரிக்கவும் (தவறான எச்சரிக்கை)",
    },
    "dismiss_reason": {
        "en": "Reason for dismissing",
        "si": "ඉවත් කිරීමට හේතුව",
        "ta": "நிராகரிப்பதற்கான காரணம்",
    },
    "messages_sent": {
        "en": "Messages sent to residents",
        "si": "පදිංචිකරුවන්ට යැවූ පණිවිඩ",
        "ta": "குடியிருப்பாளர்களுக்கு அனுப்பப்பட்ட செய்திகள்",
    },
    "waiting_for_photo": {
        "en": "Waiting for a new photo",
        "si": "නව ඡායාරූපයක් බලාපොරොත්තුවෙන්",
        "ta": "புதிய புகைப்படத்திற்காகக் காத்திருக்கிறது",
    },
    "summary": {
        "en": "Summary",
        "si": "සාරාංශය",
        "ta": "சுருக்கம்",
    },
    "machine_translated": {
        "en": "Machine translated",
        "si": "යන්ත්‍ර පරිවර්තනය",
        "ta": "இயந்திர மொழிபெயர்ப்பு",
    },
    "show_original": {
        "en": "Show original",
        "si": "මුල් පිටපත පෙන්වන්න",
        "ta": "மூலத்தைக் காட்டு",
    },
    "status_new": {
        "en": "New",
        "si": "නව",
        "ta": "புதியது",
    },
    "status_visited": {
        "en": "Visited",
        "si": "පරීක්ෂා කළා",
        "ta": "பார்வையிடப்பட்டது",
    },
    "status_closed": {
        "en": "Closed",
        "si": "අවසන්",
        "ta": "மூடப்பட்டது",
    },
}


def t(key: str, lang: str) -> str:
    """The word or sentence for `key` in `lang`. Falls back to English, then to the key."""
    entry = TEXT.get(key)
    if not entry:
        return key
    return entry.get(lang) or entry.get("en") or key


# ---------- Print everything for checking ----------
if __name__ == "__main__":
    for key, entry in TEXT.items():
        print(f"\n{key}")
        for lang in ("en", "si", "ta"):
            flag = "" if CHECKED[lang] else "  (DRAFT)"
            print(f"  {lang}: {entry.get(lang, '--- MISSING ---')}{flag}")
        