"""GeoCrack - warning messages to residents (owner: Heashalla).

These are FIXED messages, written once and checked by native speakers.
The AI never writes safety instructions: they must be exact.

    resident_message(level, language, place)  - what one resident is told after a report
    area_alert_message(language, place)       - sent to everyone nearby AFTER the GN confirms

language: "si" (Sinhala), "ta" (Tamil) or "en" (English)
{place} is replaced with the place name.

STATUS: Sinhala and Tamil are DRAFTS. Ask a native speaker of each language to
read every line, then change CHECKED below to True for that language.

To edit: only change the words INSIDE the quotes " ". Keep {place} as it is.
To see all messages:   python -m core.messages
"""

CHECKED = {"en": True, "si": False, "ta": False}

TEMPLATES = {
    "red": {
        "en": "URGENT: Signs of a possible landslide at {place}. Move to a safe place now "
              "and inform your Grama Niladhari. Do not wait.",
        "si": "හදිසි අවවාදයයි: {place} හි නායයෑමක අවදානම් ලකුණු දක්නට ලැබේ. දැන්ම ආරක්ෂිත "
              "ස්ථානයකට යන්න, ඔබේ ග්‍රාම නිලධාරීට දන්වන්න. බලා නොසිටින්න.",
        "ta": "அவசரம்: {place} இல் மண்சரிவு ஏற்படக்கூடிய அறிகுறிகள் தென்படுகின்றன. உடனே "
              "பாதுகாப்பான இடத்திற்குச் செல்லுங்கள், உங்கள் கிராம உத்தியோகத்தருக்குத் "
              "தெரிவியுங்கள். காத்திருக்க வேண்டாம்.",
    },
    "amber": {
        "en": "Warning: a landslide warning sign was found at {place}. Be ready to move. "
              "Send a new photo if the crack or the ground changes, and tell your Grama Niladhari.",
        "si": "අවවාදයයි: {place} හි නායයෑමේ අනතුරු ඇඟවීමේ ලකුණක් හමු විය. ඉවත් වීමට "
              "සූදානම්ව සිටින්න. ඉරිතැලීම හෝ බිම වෙනස් වුවහොත් නව ඡායාරූපයක් එවන්න, ඔබේ "
              "ග්‍රාම නිලධාරීට දන්වන්න.",
        "ta": "எச்சரிக்கை: {place} இல் மண்சரிவு எச்சரிக்கை அறிகுறி ஒன்று காணப்பட்டது. "
              "வெளியேறத் தயாராக இருங்கள். வெடிப்பு அல்லது நிலம் மாறினால் புதிய புகைப்படம் "
              "அனுப்புங்கள், உங்கள் கிராம உத்தியோகத்தருக்குத் தெரிவியுங்கள்.",
    },
    "yellow": {
        "en": "Watch: a small landslide warning sign or heavy rain at {place}. Keep watching the "
              "spot, send a new photo if it changes, and follow NBRI warnings.",
        "si": "විමසිලිමත් වන්න: {place} හි කුඩා නායයෑම් අනතුරු ලකුණක් හෝ අධික වර්ෂාවක් ඇත. "
              "එම ස්ථානය දිගටම නිරීක්ෂණය කරන්න, වෙනස් වුවහොත් නව ඡායාරූපයක් එවන්න, NBRI "
              "අනතුරු ඇඟවීම් පිළිපදින්න.",
        "ta": "அவதானமாக இருங்கள்: {place} இல் சிறிய மண்சரிவு எச்சரிக்கை அறிகுறி அல்லது கனமழை "
              "உள்ளது. அந்த இடத்தைத் தொடர்ந்து கவனியுங்கள், மாற்றம் ஏற்பட்டால் புதிய புகைப்படம் "
              "அனுப்புங்கள், NBRI எச்சரிக்கைகளைப் பின்பற்றுங்கள்.",
    },
    "green": {
        "en": "No warning sign was found in this photo at {place}. Keep watching, and "
              "report again if anything changes.",
        "si": "{place} හි මෙම ඡායාරූපයේ අනතුරු ඇඟවීමේ ලකුණක් හමු නොවීය. දිගටම නිරීක්ෂණය "
              "කරන්න, යම් වෙනසක් වුවහොත් නැවත වාර්තා කරන්න.",
        "ta": "{place} இல் இந்தப் புகைப்படத்தில் எச்சரிக்கை அறிகுறி எதுவும் காணப்படவில்லை. "
              "தொடர்ந்து கவனியுங்கள், ஏதேனும் மாற்றம் ஏற்பட்டால் மீண்டும் தெரிவியுங்கள்.",
    },
    "area": {
        "en": "Landslide warning for your area near {place}, confirmed by your Grama "
              "Niladhari. Be ready to move to the safe centre and follow your Grama "
              "Niladhari's instructions."
              " This is your Grama Niladhari's notice, not an official NBRI warning.",
        "si": "{place} අසල ඔබේ ප්‍රදේශයට නායයෑම් අනතුරු ඇඟවීමක්, ඔබේ ග්‍රාම නිලධාරී විසින් "
              "තහවුරු කර ඇත. ආරක්ෂිත මධ්‍යස්ථානයට යාමට සූදානම්ව සිටින්න, ග්‍රාම "
              "නිලධාරීගේ උපදෙස් පිළිපදින්න."
              " මෙය ඔබේ ග්‍රාම නිලධාරීගේ දැන්වීමකි, නිල NBRI අනතුරු ඇඟවීමක් නොවේ.",
        "ta": "{place} அருகே உள்ள உங்கள் பகுதிக்கு மண்சரிவு எச்சரிக்கை, உங்கள் கிராம "
              "உத்தியோகத்தரால் உறுதிப்படுத்தப்பட்டது. பாதுகாப்பு நிலையத்திற்குச் செல்லத் "
              "தயாராக இருங்கள், கிராம உத்தியோகத்தரின் அறிவுறுத்தல்களைப் பின்பற்றுங்கள்."
              " இது உங்கள் கிராம உத்தியோகத்தரின் அறிவிப்பு, அதிகாரப்பூர்வ NBRI எச்சரிக்கை அல்ல.",
    },
}


TEMPLATES["return"] = {
    "en": "Update for {place}: your Grama Niladhari has allowed residents to return. Read the GN's note. "
          "If you see new cracks, water or movement, leave again and call 117.",
    "si": "{place} සඳහා යාවත්කාලීන කිරීම: ඔබේ ග්‍රාම නිලධාරී පදිංචිකරුවන්ට ආපසු යාමට අවසර දී ඇත. ග්‍රාම "
          "නිලධාරීගේ සටහන කියවන්න. නව ඉරිතැලීම්, ජලය හෝ චලනයක් දුටුවහොත් නැවත ඉවත් වී 117 අමතන්න.",
    "ta": "{place} பற்றிய அறிவிப்பு: உங்கள் கிராம உத்தியோகத்தர் குடியிருப்பாளர்கள் திரும்பிச் செல்ல அனுமதித்துள்ளார். "
          "அவரது குறிப்பைப் படியுங்கள். புதிய வெடிப்புகள், நீர் அல்லது நில அசைவு தெரிந்தால் மீண்டும் வெளியேறி 117 ஐ அழைக்கவும்.",
}


def _fill(kind: str, language: str, place: str) -> str:
    texts = TEMPLATES[kind]
    text = texts.get(language) or texts["en"]   # unknown language -> English
    return text.format(place=place or "")


def resident_message(level: str, language: str, place: str) -> str:
    """The message one resident sees after sending a report."""
    return _fill(level if level in TEMPLATES else "amber", language, place)


def return_message(language: str, place: str) -> str:
    """Sent to everyone who got the warning, AFTER the GN allows people to return."""
    return _fill("return", language, place)


def area_alert_message(language: str, place: str) -> str:
    """The message every resident in the area gets, only after the GN confirms."""
    return _fill("area", language, place)


# ---------- Print everything for checking ----------
if __name__ == "__main__":
    for kind in TEMPLATES:
        print(f"\n===== {kind.upper()} =====")
        for lang in ("en", "si", "ta"):
            status = "checked" if CHECKED[lang] else "DRAFT - needs checking"
            print(f"[{lang} - {status}]\n{_fill(kind, lang, 'Badulla')}\n")

