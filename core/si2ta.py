"""core/si2ta.py — write a Sinhala place name in Tamil script, offline.

The GN boundary data has Sinhala names for almost every GN division but no Tamil ones.
This rule-based conversion gives a readable Tamil spelling at once (no AI call), the way
Sinhala place names are usually written in Tamil (b -> ப, d -> த, g -> க, s -> ஸ ...).
A Gemini spelling, when cached, is still preferred over this.
"""
from __future__ import annotations

VIRAMA_SI, VIRAMA_TA = "්", "்"
ZWJ = "‍"

CONS = {
    "ක": "க", "ඛ": "க", "ග": "க", "ඝ": "க", "ඞ": "ங", "ඟ": "ங்க",
    "ච": "ச", "ඡ": "ச", "ජ": "ஜ", "ඣ": "ஜ", "ඤ": "ஞ", "ඥ": "ஞ", "ඦ": "ஞ்ஜ",
    "ට": "ட", "ඨ": "ட", "ඩ": "ட", "ඪ": "ட", "ණ": "ண", "ඬ": "ண்ட",
    "ත": "த", "ථ": "த", "ද": "த", "ධ": "த", "න": "ந", "ඳ": "ந்த",
    "ප": "ப", "ඵ": "ப", "බ": "ப", "භ": "ப", "ම": "ம", "ඹ": "ம்ப",
    "ය": "ய", "ර": "ர", "ල": "ல", "ව": "வ", "ශ": "ஷ", "ෂ": "ஷ", "ස": "ஸ",
    "හ": "ஹ", "ළ": "ள", "ෆ": "ப",
}
VOWELS = {
    "අ": "அ", "ආ": "ஆ", "ඇ": "எ", "ඈ": "ஏ", "ඉ": "இ", "ඊ": "ஈ", "උ": "உ", "ඌ": "ஊ",
    "ඍ": "ரு", "එ": "எ", "ඒ": "ஏ", "ඓ": "ஐ", "ඔ": "ஒ", "ඕ": "ஓ", "ඖ": "ஔ",
}
SIGNS = {
    "ා": "ா", "ැ": "ெ", "ෑ": "ே", "ි": "ி", "ී": "ீ", "ු": "ு", "ූ": "ூ", "ෘ": "்ரு", "ෲ": "்ரூ",
    "ෙ": "ெ", "ේ": "ே", "ෛ": "ை", "ො": "ொ", "ෝ": "ோ", "ෞ": "ௌ", VIRAMA_SI: VIRAMA_TA,
}


def si_to_ta(text: str) -> str:
    """Sinhala script -> Tamil script. Other characters (spaces, digits, Latin) are kept."""
    out = []
    for ch in (text or "").replace(ZWJ, ""):
        if ch in CONS:
            out.append(CONS[ch])
        elif ch in VOWELS:
            out.append(VOWELS[ch])
        elif ch in SIGNS:
            out.append(SIGNS[ch])
        elif ch == "ං":          # anusvara
            out.append("ம்")
        elif ch == "ඃ":
            out.append("ஃ")
        else:
            out.append(ch)
    ta = "".join(out)
    # Tamil writes a word-final n as ன் (ஹட்டன்), not ந்
    return " ".join(w[:-2] + "ன்" if w.endswith("ந்") else w for w in ta.split(" "))


# English words in GN names that are words, not names: translate them instead of spelling the sound.
WORDS_TA = {
    "east": "கிழக்கு", "west": "மேற்கு", "north": "வடக்கு", "south": "தெற்கு",
    "upper": "மேல்", "lower": "கீழ்", "middle": "மத்தி", "central": "மத்தி", "centre": "மத்தி", "center": "மத்தி",
    "town": "நகரம்", "colony": "குடியேற்றம்", "division": "பிரிவு", "unit": "அலகு", "new": "புதிய", "old": "பழைய",
    "estate": "தோட்டம்", "village": "கிராமம்", "track": "தடம்", "ward": "வட்டாரம்",
}
# The same words written in Sinhala (used when the English and Sinhala names don't line up word for word).
SI_WORDS_TA = {
    "නැගෙනහිර": "கிழக்கு", "බටහිර": "மேற்கு", "උතුර": "வடக்கு", "දකුණ": "தெற்கு",
    "උතුරු": "வடக்கு", "දකුණු": "தெற்கு", "මධ්‍යම": "மத்தி", "මධ්යම": "மத்தி", "නගරය": "நகரம்",
    "ජනපදය": "குடியேற்றம்", "කොලනිය": "குடியேற்றம்", "කොටස": "பிரிவு", "වත්ත": "தோட்டம்",
}


def gn_name_ta(en: str, si: str) -> str:
    """Tamil fallback for a GN name from its English and Sinhala names (no AI).
    Direction and other plain words are translated (East -> கிழக்கு); names are spelled from Sinhala."""
    en_w, si_w = (en or "").split(), (si or "").replace(ZWJ, "‍").split()
    out = []
    if si_w and len(en_w) == len(si_w):
        for e, s_ in zip(en_w, si_w):
            out.append(WORDS_TA.get(e.lower()) or (e if e.isascii() and not e.isalpha() else si_to_ta(s_)))
    elif si_w:
        out = [SI_WORDS_TA.get(w.replace(ZWJ, "")) or SI_WORDS_TA.get(w) or si_to_ta(w) for w in si_w]
    else:
        out = [WORDS_TA.get(e.lower(), e) for e in en_w]
    return " ".join(out)


if __name__ == "__main__":
    print(gn_name_ta("Alapalawala East", "අලපලාවල නැගෙනහිර"), "|", gn_name_ta("Kandy Town 2", "මහනුවර නගරය 2"))
    for s in ["අබ්බෝව", "කොළඹ", "ගම්පහ", "නුවරඑළිය", "හැටන්", "මහනුවර", "සම්මන්ත්‍රණපුර", "බදුල්ල", "නොර්වුඩ්"]:
        print(s, "->", si_to_ta(s))
