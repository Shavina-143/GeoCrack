"""core/web_text5.py - words added on 2 January 2027: sign-in protection, safety-centre checks, SMS previews,
posters, sharing and driver warnings.

English is the agreed wording. Sinhala and Tamil are drafts: a fluent speaker must read them before they are used.
Rule for every text: say what is happening, then what to do. Never say that a place or road is safe.
"""

_T = {
    # ---------- officer sign-in ----------
    "too_many_tries": ("Too many wrong PINs. Wait {m} min and try again, or ask your supervisor to unlock you.",
                       "වැරදි PIN අංක වැඩියි. විනාඩි {m} ක් රැඳී නැවත උත්සාහ කරන්න, නැතහොත් අගුල හරින ලෙස ඔබේ අධීක්ෂකගෙන් ඉල්ලන්න.",
                       "தவறான PIN முயற்சிகள் அதிகம். {m} நிமிடம் காத்திருந்து மீண்டும் முயலுங்கள், அல்லது பூட்டைத் திறக்க உங்கள் மேற்பார்வையாளரிடம் கேளுங்கள்."),
    "signup_off": ("Sign-up is closed right now. You can still report danger without signing in, or call 117.",
                   "ලියාපදිංචිය දැන් වසා ඇත. පිවිසීමකින් තොරව අනතුර වාර්තා කළ හැක, නැතහොත් 117 අමතන්න.",
                   "பதிவு இப்போது மூடப்பட்டுள்ளது. உள்நுழையாமலேயே ஆபத்தைத் தெரிவிக்கலாம், அல்லது 117 ஐ அழையுங்கள்."),
    "supervisor_only": ("Only a supervisor can do this.", "මෙය කළ හැක්කේ අධීක්ෂකයෙකුට පමණි.", "இதை மேற்பார்வையாளர் மட்டுமே செய்ய முடியும்."),
    "si_tab": ("Officer sign-ins", "නිලධාරී පිවිසුම්", "அதிகாரி உள்நுழைவுகள்"),
    "si_sub": ("After 5 wrong PINs an account waits 1 minute, then 5, then 15. A phone the officer has used before is counted on its own.",
               "වැරදි PIN 5කට පසු ගිණුම විනාඩි 1ක්, ඉන්පසු 5ක්, ඉන්පසු 15ක් රැඳී සිටී. නිලධාරියා කලින් භාවිත කළ දුරකථනය වෙනම ගණන් ගැනේ.",
               "5 தவறான PIN முயற்சிகளுக்குப் பின் கணக்கு 1 நிமிடம், பின் 5, பின் 15 நிமிடம் காத்திருக்கும். அதிகாரி முன்பு பயன்படுத்திய தொலைபேசி தனியாகக் கணக்கிடப்படும்."),
    "si_ok": ("Can sign in", "පිවිසිය හැක", "உள்நுழையலாம்"),
    "si_locked": ("Locked for {m} min", "විනාඩි {m} ක් අගුලු දමා ඇත", "{m} நிமிடம் பூட்டப்பட்டுள்ளது"),
    "si_unlock": ("Unlock", "අගුල හරින්න", "பூட்டைத் திற"),
    "si_unlocked": ("Unlocked", "අගුල හැරියා", "பூட்டு திறக்கப்பட்டது"),
    "si_short": ("PIN is shorter than 6 digits. Ask the admin for a longer one.", "PIN අංකය ඉලක්කම් 6කට වඩා කෙටියි. දිගු එකක් පරිපාලකගෙන් ඉල්ලන්න.",
                 "PIN 6 இலக்கங்களை விடக் குறைவு. நீளமான ஒன்றை நிர்வாகியிடம் கேளுங்கள்."),
    "si_alone": ("PIN without an officer ID", "නිලධාරී හැඳුනුම් අංකය නැති PIN", "அதிகாரி எண் இல்லாத PIN"),
    "si_log": ("Last locks and unlocks", "අවසන් අගුලු දැමීම් සහ හැරීම්", "கடைசி பூட்டல்களும் திறப்புகளும்"),
    "si_log_locked": ("locked for {m} min after wrong PINs", "වැරදි PIN නිසා විනාඩි {m} ක් අගුලු දැමිණි", "தவறான PIN காரணமாக {m} நிமிடம் பூட்டப்பட்டது"),
    "si_log_unlocked": ("unlocked by {by}", "අගුල හැරියේ {by}", "{by} பூட்டைத் திறந்தார்"),
    "si_log_none": ("No locks so far.", "මෙතෙක් අගුලු දැමීම් නැත.", "இதுவரை பூட்டல்கள் இல்லை."),
    # ---------- safety centres ----------
    "demo_shelter": ("This is an example centre, not a real one. Type the real place people should go to.",
                     "මෙය උදාහරණයකි, සැබෑ මධ්‍යස්ථානයක් නොවේ. මිනිසුන් යා යුතු සැබෑ ස්ථානය ලියන්න.",
                     "இது ஒரு உதாரணம் மட்டுமே, உண்மையான நிலையம் அல்ல. மக்கள் செல்ல வேண்டிய உண்மையான இடத்தை எழுதுங்கள்."),
    "sh_example": ("Example only. Do not go here.", "උදාහරණයක් පමණි. මෙහි නොයන්න.", "உதாரணம் மட்டுமே. இங்கே செல்ல வேண்டாம்."),
    "sh_example_of": ("Example only. Never used in a warning.", "උදාහරණයක් පමණි. අනතුරු ඇඟවීමක කිසිවිට භාවිත නොවේ.", "உதாரணம் மட்டுமே. எச்சரிக்கையில் ஒருபோதும் பயன்படுத்தப்படாது."),
    "sh_other_area": ("Another DS division looks after this one.", "මෙය වෙනත් ප්‍රාදේශීය ලේකම් කොට්ඨාසයක් භාරයේ ඇත.", "இதை வேறு பிரதேச செயலகப் பிரிவு கவனிக்கிறது."),
    "sh_area_rule": ("You can add and change centres in your own DS division: {ds}.", "ඔබට එක් කිරීමට සහ වෙනස් කිරීමට හැක්කේ ඔබේ ප්‍රාදේශීය ලේකම් කොට්ඨාසයේ මධ්‍යස්ථාන පමණි: {ds}.",
                     "உங்கள் பிரதேச செயலகப் பிரிவில் உள்ள நிலையங்களை மட்டும் சேர்க்கலாம், மாற்றலாம்: {ds}."),
    "not_your_area": ("This place is outside your area.", "මෙම ස්ථානය ඔබේ ප්‍රදේශයෙන් පිටත ය.", "இந்த இடம் உங்கள் பகுதிக்கு வெளியே உள்ளது."),
    "sh_ck_now": ("Checked less than 1 hour ago", "පැයකට අඩු කාලයකට පෙර පරීක්ෂා කළා", "ஒரு மணி நேரத்திற்குள் சரிபார்க்கப்பட்டது"),
    "sh_ck_h": ("Checked {h} h ago", "පැය {h} කට පෙර පරීක්ෂා කළා", "{h} மணி நேரத்திற்கு முன் சரிபார்க்கப்பட்டது"),
    "sh_ck_old": ("Not checked recently. Call 117 to confirm before you go.", "මෑතකදී පරීක්ෂා කර නැත. යාමට පෙර 117 අමතා තහවුරු කරගන්න.",
                  "சமீபத்தில் சரிபார்க்கப்படவில்லை. செல்வதற்கு முன் 117 ஐ அழைத்து உறுதிசெய்யுங்கள்."),
    "sh_ck_old_of": ("Not checked for 12 hours or more. Call the centre, then press the button.", "පැය 12ක් හෝ ඊට වැඩි කාලයක් පරීක්ෂා කර නැත. මධ්‍යස්ථානයට කතා කර බොත්තම ඔබන්න.",
                     "12 மணி நேரம் அல்லது அதற்கு மேல் சரிபார்க்கப்படவில்லை. நிலையத்தை அழைத்து, பின் பொத்தானை அழுத்துங்கள்."),
    "sh_still": ("Still correct", "තවමත් නිවැරදියි", "இன்னும் சரியானது"),
    # ---------- a crack the AI thinks grew ----------
    "gr_head": ("AI thinks this crack grew. Please check.", "මෙම ඉරිතැලීම විශාල වී ඇතැයි AI සිතයි. කරුණාකර පරීක්ෂා කරන්න.", "இந்த வெடிப்பு பெரிதாகியுள்ளதாக AI கருதுகிறது. தயவுசெய்து சரிபார்க்கவும்."),
    "gr_line": ("{mm} mm of rain in 24 hours. Compare the two photos.", "පැය 24ක් තුළ වැසි මි.මී. {mm}. ඡායාරූප දෙක සසඳන්න.", "24 மணி நேரத்தில் {mm} மி.மீ. மழை. இரண்டு புகைப்படங்களையும் ஒப்பிடுங்கள்."),
    "gr_before": ("Before", "පෙර", "முன்பு"),
    "gr_now": ("Now", "දැන්", "இப்போது"),
    "gr_why": ("The AI can be wrong about growth, so it never orders people to leave because of it. You decide the level.",
               "විශාල වීම ගැන AI වැරදිය හැක. එබැවින් ඒ හේතුවෙන් එය කිසිවිට ඉවත් වීමට නියම නොකරයි. මට්ටම තීරණය කරන්නේ ඔබයි.",
               "வெடிப்பு வளர்ச்சி பற்றி AI தவறு செய்யலாம். அதனால் அதை வைத்து வெளியேற உத்தரவிடாது. நிலையை நீங்களே தீர்மானிக்கிறீர்கள்."),
    "gr_set": ("Set the level", "මට්ටම තීරණය කරන්න", "நிலையைத் தீர்மானி"),
}

WEB_TEXT5 = {lang: {k: v[i] for k, v in _T.items()} for i, lang in enumerate(("en", "si", "ta"))}
