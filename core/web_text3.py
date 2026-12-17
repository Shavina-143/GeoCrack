"""core/web_text3.py — assessment status texts (AI / fallback / manual review).

Hand-written in all three languages, never machine-translated: these tell people how sure
the app is about a danger level. The English fallback texts are the agreed wording.
"""

WEB_TEXT3 = {
    "en": {
        "as_status_text": "AI Assessment Unavailable – Manual Verification Required",
        "as_new_manual": "New Report – Manual Verification Required",
        "as_fallback_citizen": "Your report has been successfully submitted. However, automated AI assessment is currently unavailable. Your report has been saved and forwarded for manual verification. A temporary Amber classification has been assigned until the report can be reviewed. This does not confirm the actual risk level.",
        "as_fallback_explain": "AI analysis could not be completed. This report has been temporarily assigned Level 2 (Amber) to ensure it is not overlooked. This is not an AI-confirmed risk assessment. Manual verification by the relevant GN officer is required.",
        "as_officer_box": "This report has been temporarily classified as Level 2 (Amber). No AI-confirmed risk assessment is available. Please review the original photograph and update the risk classification.",
        "as_pending": "Report saved. The automatic check is still running.",
        "as_ai_done": "This level comes from the AI photo check. Your GN officer has not reviewed it yet.",
        "as_reviewed": "Checked by your GN officer ({by}, {at}).",
        "as_temp": "Temporary",
        "as_src": "Source", "as_ver": "Verification",
        "as_src_GEMINI": "AI (Gemini)", "as_src_SYSTEM_FALLBACK": "System fallback",
        "as_src_MANUAL": "GN officer (manual)", "as_src_RESIDENT_SOS": "Resident emergency (SOS) – fixed rule, no AI", "as_src_PENDING": "Checking…",
        "as_ver_PENDING_REVIEW": "Waiting for GN review", "as_ver_PENDING_MANUAL_REVIEW": "Manual verification required",
        "as_ver_VERIFIED": "Verified by GN",
        "as_review_title": "Review the risk level", "as_review_note_ph": "Why? What do you see in the photo?",
        "as_review_save": "Save level", "as_review_saved": "Level saved", "as_level_history": "Level history",
        "as_filter_manual": "Needs manual check", "as_saved_ref": "Report saved · {ref}",
        "as_review_open": "Review", "as_voice": "Voice note", "as_submitted": "Submitted",
        "as_resident_sent": "What the resident sent", "as_system": "System",
        "save_failed": "Your report could not be saved, so nothing was sent. Please try again.",
        "web_retry": "Try again", "cat_road": "Road problem", "all_reports": "All reports", "f_all_cat": "All categories", "f_all_gn": "All GN divisions", "f_all_ver": "All verification states", "f_count": "{n} shown", "as_src_LEGACY": "Older report – how its level was set was not recorded", "as_legacy_citizen": "This is an older report. How its level was set was not recorded. Your GN officer can review it.", "as_st_LEGACY_UNCLASSIFIED": "Legacy – not classified", "audio_missing": "The recording is not available.", "send_unsure": "No connection: we could not confirm that your report reached us. Tap Try again – it will not be sent twice.", "act_reviewed": "Risk level reviewed",
    },
    "si": {
        "as_status_text": "AI තක්සේරුව ලබා ගත නොහැක – අතින් තහවුරු කිරීම අවශ්‍යයි",
        "as_new_manual": "නව වාර්තාව – අතින් තහවුරු කිරීම අවශ්‍යයි",
        "as_fallback_citizen": "ඔබගේ වාර්තාව සාර්ථකව ලැබුණා. නමුත් ස්වයංක්‍රීය AI පරීක්ෂාව දැනට ක්‍රියා නොකරයි. ඔබගේ වාර්තාව සුරැකී ඇති අතර අතින් තහවුරු කිරීම සඳහා යොමු කර ඇත. එය පරීක්ෂා කරන තුරු තාවකාලිකව ඇම්බර් (මට්ටම 2) ලෙස සලකුණු කර ඇත. මෙය සැබෑ අවදානම් මට්ටම තහවුරු කිරීමක් නොවේ.",
        "as_fallback_explain": "AI පරීක්ෂාව සම්පූර්ණ කළ නොහැකි විය. මෙම වාර්තාව නොසලකා හැරීම වැළැක්වීමට තාවකාලිකව මට්ටම 2 (ඇම්බර්) ලෙස සලකුණු කර ඇත. මෙය AI මගින් තහවුරු කළ අවදානම් තක්සේරුවක් නොවේ. අදාළ ග්‍රාම නිලධාරී විසින් අතින් තහවුරු කිරීම අවශ්‍යයි.",
        "as_officer_box": "මෙම වාර්තාව තාවකාලිකව මට්ටම 2 (ඇම්බර්) ලෙස සලකුණු කර ඇත. AI මගින් තහවුරු කළ අවදානම් තක්සේරුවක් නොමැත. කරුණාකර මුල් ඡායාරූපය බලා අවදානම් මට්ටම යාවත්කාලීන කරන්න.",
        "as_pending": "වාර්තාව සුරැකුණා. ස්වයංක්‍රීය පරීක්ෂාව තවමත් සිදු වෙමින් පවතී.",
        "as_ai_done": "මෙම මට්ටම AI ඡායාරූප පරීක්ෂාවෙන් ලැබුණකි. ඔබගේ ග්‍රාම නිලධාරී තවම එය සමාලෝචනය කර නැත.",
        "as_reviewed": "ඔබගේ ග්‍රාම නිලධාරී පරීක්ෂා කළා ({by}, {at}).",
        "as_temp": "තාවකාලික",
        "as_src": "මූලාශ්‍රය", "as_ver": "තහවුරු කිරීම",
        "as_src_GEMINI": "AI (Gemini)", "as_src_SYSTEM_FALLBACK": "පද්ධතියේ තාවකාලික මට්ටම",
        "as_src_MANUAL": "ග්‍රාම නිලධාරී (අතින්)", "as_src_RESIDENT_SOS": "පදිංචිකරුගේ හදිසි ඇමතුම (SOS) – ස්ථාවර නීතිය, AI නැත", "as_src_PENDING": "පරීක්ෂා කරමින්…",
        "as_ver_PENDING_REVIEW": "ග්‍රාම නිලධාරී සමාලෝචනය බලාපොරොත්තුවෙන්", "as_ver_PENDING_MANUAL_REVIEW": "අතින් තහවුරු කිරීම අවශ්‍යයි",
        "as_ver_VERIFIED": "ග්‍රාම නිලධාරී තහවුරු කළා",
        "as_review_title": "අවදානම් මට්ටම සමාලෝචනය", "as_review_note_ph": "ඇයි? ඡායාරූපයේ ඔබ දකින්නේ කුමක්ද?",
        "as_review_save": "මට්ටම සුරකින්න", "as_review_saved": "මට්ටම සුරැකුණා", "as_level_history": "මට්ටම් ඉතිහාසය",
        "as_filter_manual": "අතින් පරීක්ෂාව අවශ්‍යයි", "as_saved_ref": "වාර්තාව සුරැකුණා · {ref}",
        "as_review_open": "සමාලෝචනය", "as_voice": "හඬ සටහන", "as_submitted": "එවූ වේලාව",
        "as_resident_sent": "පදිංචිකරු එවූ දේ", "as_system": "පද්ධතිය",
        "save_failed": "ඔබගේ වාර්තාව සුරැකීමට නොහැකි වූ නිසා කිසිවක් යවා නැත. කරුණාකර නැවත උත්සාහ කරන්න.",
        "web_retry": "නැවත උත්සාහ කරන්න", "cat_road": "මාර්ග ගැටලුව", "all_reports": "සියලු වාර්තා", "f_all_cat": "සියලු වර්ග", "f_all_gn": "සියලු ග්‍රාම නිලධාරී වසම්", "f_all_ver": "සියලු තහවුරු කිරීම් තත්ත්ව", "f_count": "{n} පෙන්වයි", "as_src_LEGACY": "පැරණි වාර්තාව – මට්ටම තීරණය කළ ආකාරය සටහන් කර නැත", "as_legacy_citizen": "මෙය පැරණි වාර්තාවකි. එහි මට්ටම තීරණය කළ ආකාරය සටහන් කර නැත. ඔබගේ ග්‍රාම නිලධාරීට එය සමාලෝචනය කළ හැක.", "as_st_LEGACY_UNCLASSIFIED": "පැරණි – වර්ගීකරණය කර නැත", "audio_missing": "හඬ පටිගත කිරීම ලබා ගත නොහැක.", "send_unsure": "සම්බන්ධතාවයක් නැත: ඔබගේ වාර්තාව අපට ලැබුණාදැයි තහවුරු කළ නොහැකි විය. නැවත උත්සාහ කරන්න ඔබන්න – එය දෙවරක් යැවෙන්නේ නැත.", "act_reviewed": "අවදානම් මට්ටම සමාලෝචනය කළා",
    },
    "ta": {
        "as_status_text": "AI மதிப்பீடு கிடைக்கவில்லை – கைமுறை சரிபார்ப்பு தேவை",
        "as_new_manual": "புதிய அறிக்கை – கைமுறை சரிபார்ப்பு தேவை",
        "as_fallback_citizen": "உங்கள் அறிக்கை வெற்றிகரமாகச் சமர்ப்பிக்கப்பட்டது. ஆனால் தானியங்கி AI மதிப்பீடு தற்போது கிடைக்கவில்லை. உங்கள் அறிக்கை சேமிக்கப்பட்டு கைமுறைச் சரிபார்ப்புக்காக அனுப்பப்பட்டுள்ளது. சரிபார்க்கப்படும் வரை தற்காலிகமாக அம்பர் (நிலை 2) வகைப்பாடு வழங்கப்பட்டுள்ளது. இது உண்மையான ஆபத்து நிலையை உறுதிப்படுத்தவில்லை.",
        "as_fallback_explain": "AI பகுப்பாய்வை முடிக்க முடியவில்லை. இந்த அறிக்கை கவனிக்கப்படாமல் போகாமல் இருக்க தற்காலிகமாக நிலை 2 (அம்பர்) வழங்கப்பட்டுள்ளது. இது AI உறுதிப்படுத்திய ஆபத்து மதிப்பீடு அல்ல. உரிய கிராம உத்தியோகத்தர் கைமுறையாகச் சரிபார்க்க வேண்டும்.",
        "as_officer_box": "இந்த அறிக்கை தற்காலிகமாக நிலை 2 (அம்பர்) என வகைப்படுத்தப்பட்டுள்ளது. AI உறுதிப்படுத்திய ஆபத்து மதிப்பீடு இல்லை. மூலப் புகைப்படத்தைப் பார்த்து ஆபத்து நிலையைப் புதுப்பிக்கவும்.",
        "as_pending": "அறிக்கை சேமிக்கப்பட்டது. தானியங்கி சரிபார்ப்பு இன்னும் நடைபெறுகிறது.",
        "as_ai_done": "இந்த நிலை AI புகைப்படச் சரிபார்ப்பிலிருந்து வந்தது. உங்கள் கிராம உத்தியோகத்தர் இன்னும் இதை மீளாய்வு செய்யவில்லை.",
        "as_reviewed": "உங்கள் கிராம உத்தியோகத்தர் சரிபார்த்தார் ({by}, {at}).",
        "as_temp": "தற்காலிகம்",
        "as_src": "மூலம்", "as_ver": "சரிபார்ப்பு",
        "as_src_GEMINI": "AI (Gemini)", "as_src_SYSTEM_FALLBACK": "கணினியின் தற்காலிக நிலை",
        "as_src_MANUAL": "கிராம உத்தியோகத்தர் (கைமுறை)", "as_src_RESIDENT_SOS": "குடியிருப்பாளர் அவசரம் (SOS) – நிலையான விதி, AI இல்லை", "as_src_PENDING": "சரிபார்க்கப்படுகிறது…",
        "as_ver_PENDING_REVIEW": "கிராம உத்தியோகத்தர் மீளாய்வுக்காகக் காத்திருக்கிறது", "as_ver_PENDING_MANUAL_REVIEW": "கைமுறைச் சரிபார்ப்பு தேவை",
        "as_ver_VERIFIED": "கிராம உத்தியோகத்தர் உறுதிப்படுத்தினார்",
        "as_review_title": "ஆபத்து நிலை மீளாய்வு", "as_review_note_ph": "ஏன்? புகைப்படத்தில் நீங்கள் என்ன காண்கிறீர்கள்?",
        "as_review_save": "நிலையைச் சேமி", "as_review_saved": "நிலை சேமிக்கப்பட்டது", "as_level_history": "நிலை வரலாறு",
        "as_filter_manual": "கைமுறைச் சரிபார்ப்பு தேவை", "as_saved_ref": "அறிக்கை சேமிக்கப்பட்டது · {ref}",
        "as_review_open": "மீளாய்வு", "as_voice": "குரல் குறிப்பு", "as_submitted": "சமர்ப்பித்த நேரம்",
        "as_resident_sent": "குடியிருப்பாளர் அனுப்பியவை", "as_system": "கணினி",
        "save_failed": "உங்கள் அறிக்கையைச் சேமிக்க முடியாததால் எதுவும் அனுப்பப்படவில்லை. மீண்டும் முயற்சிக்கவும்.",
        "web_retry": "மீண்டும் முயற்சி", "cat_road": "வீதிப் பிரச்சினை", "all_reports": "அனைத்து அறிக்கைகளும்", "f_all_cat": "அனைத்து வகைகளும்", "f_all_gn": "அனைத்து கிராம உத்தியோகத்தர் பிரிவுகளும்", "f_all_ver": "அனைத்து சரிபார்ப்பு நிலைகளும்", "f_count": "{n} காட்டப்படுகிறது", "as_src_LEGACY": "பழைய அறிக்கை – நிலை எவ்வாறு தீர்மானிக்கப்பட்டது என்பது பதிவு செய்யப்படவில்லை", "as_legacy_citizen": "இது ஒரு பழைய அறிக்கை. இதன் நிலை எவ்வாறு தீர்மானிக்கப்பட்டது என்பது பதிவு செய்யப்படவில்லை. உங்கள் கிராம உத்தியோகத்தர் இதை மீளாய்வு செய்யலாம்.", "as_st_LEGACY_UNCLASSIFIED": "பழையது – வகைப்படுத்தப்படவில்லை", "audio_missing": "குரல் பதிவு கிடைக்கவில்லை.", "send_unsure": "இணைப்பு இல்லை: உங்கள் அறிக்கை எங்களை அடைந்ததா என்பதை உறுதிப்படுத்த முடியவில்லை. மீண்டும் முயற்சி என்பதைத் தட்டவும் – இது இரண்டு முறை அனுப்பப்படாது.", "act_reviewed": "ஆபத்து நிலை மீளாய்வு செய்யப்பட்டது",
    },
}


# Shown when the browser's location is rough (laptops without GPS use Wi-Fi/internet location).
WEB_TEXT3["en"]["web_loc_rough"] = "Your device could only give an approximate location (about {km} km). If the place above is wrong, use \u201cPick on the map\u201d."
WEB_TEXT3["si"]["web_loc_rough"] = "\u0d94\u0db6\u0dda \u0d8b\u0db4\u0dcf\u0d82\u0d9c\u0dba\u0da7 \u0daf\u0dd2\u0dba \u0dc4\u0dd0\u0d9a\u0dd2 \u0dc0\u0dd6\u0dba\u0dda \u0d86\u0dc3\u0db1\u0dca\u0db1 \u0dc3\u0dca\u0dae\u0dcf\u0db1\u0dba\u0d9a\u0dca \u0db4\u0db8\u0dab\u0dd2 (\u0d9a\u0dd2.\u0db8\u0dd3. {km} \u0d9a\u0dca \u0db4\u0db8\u0dab). \u0d89\u0dc4\u0dad \u0dc3\u0dca\u0dae\u0dcf\u0db1\u0dba \u0dc0\u0dd0\u0dbb\u0daf\u0dd2 \u0db1\u0db8\u0dca, \u201c\u0dc3\u0dd2\u0dad\u0dd2\u0dba\u0db8\u0dd9\u0db1\u0dca \u0dad\u0ddd\u0dbb\u0db1\u0dca\u0db1\u201d \u0db7\u0dcf\u0dc0\u0dd2\u0dad \u0d9a\u0dbb\u0db1\u0dca\u0db1."
WEB_TEXT3["ta"]["web_loc_rough"] = "\u0b89\u0b99\u0bcd\u0b95\u0bb3\u0bcd \u0b9a\u0bbe\u0ba4\u0ba9\u0bae\u0bcd \u0ba4\u0bcb\u0bb0\u0bbe\u0baf\u0bae\u0bbe\u0ba9 \u0b87\u0b9f\u0ba4\u0bcd\u0ba4\u0bc8 \u0bae\u0b9f\u0bcd\u0b9f\u0bc1\u0bae\u0bc7 \u0ba4\u0ba8\u0bcd\u0ba4\u0ba4\u0bc1 (\u0b9a\u0bc1\u0bae\u0bbe\u0bb0\u0bcd {km} \u0b95\u0bbf.\u0bae\u0bc0.). \u0bae\u0bc7\u0bb2\u0bc7 \u0b89\u0bb3\u0bcd\u0bb3 \u0b87\u0b9f\u0bae\u0bcd \u0ba4\u0bb5\u0bb1\u0bbe\u0ba9\u0bbe\u0bb2\u0bcd, \u201c\u0bb5\u0bb0\u0bc8\u0baa\u0b9f\u0ba4\u0bcd\u0ba4\u0bbf\u0bb2\u0bcd \u0ba4\u0bc7\u0bb0\u0bcd\u0ba8\u0bcd\u0ba4\u0bc6\u0b9f\u0bc1\u201d \u0b8e\u0ba9\u0bcd\u0baa\u0ba4\u0bc8\u0baa\u0bcd \u0baa\u0baf\u0ba9\u0bcd\u0baa\u0b9f\u0bc1\u0ba4\u0bcd\u0ba4\u0bb5\u0bc1\u0bae\u0bcd."

WEB_TEXT3["en"]["warn_checking"] = "Checking official warnings\u2026"
WEB_TEXT3["si"]["warn_checking"] = "\u0db1\u0dd2\u0dbd \u0d85\u0db1\u0dad\u0dd4\u0dbb\u0dd4 \u0d87\u0d9f\u0dc0\u0dd3\u0db8\u0dca \u0db4\u0dbb\u0dd3\u0d9a\u0dca\u0dc2\u0dcf \u0d9a\u0dbb\u0db8\u0dd2\u0db1\u0dca\u2026"
WEB_TEXT3["ta"]["warn_checking"] = "\u0b85\u0ba4\u0bbf\u0b95\u0bbe\u0bb0\u0baa\u0bc2\u0bb0\u0bcd\u0bb5 \u0b8e\u0b9a\u0bcd\u0b9a\u0bb0\u0bbf\u0b95\u0bcd\u0b95\u0bc8\u0b95\u0bb3\u0bcd \u0b9a\u0bb0\u0bbf\u0baa\u0bbe\u0bb0\u0bcd\u0b95\u0bcd\u0b95\u0baa\u0bcd\u0baa\u0b9f\u0bc1\u0b95\u0bbf\u0ba9\u0bcd\u0bb1\u0ba9\u2026"
WEB_TEXT3["en"]["src_forecast_not_official"] = "Forecast model, not an official warning. Source:"
WEB_TEXT3["si"]["src_forecast_not_official"] = "\u0d85\u0db1\u0dcf\u0dc0\u0dd0\u0d9a\u0dd2 \u0d86\u0d9a\u0dd8\u0dad\u0dd2\u0dba\u0d9a\u0dd2, \u0db1\u0dd2\u0dbd \u0d85\u0db1\u0dad\u0dd4\u0dbb\u0dd4 \u0d87\u0d9f\u0dc0\u0dd3\u0db8\u0d9a\u0dca \u0db1\u0ddc\u0dc0\u0dda. \u0db8\u0dd6\u0dbd\u0dcf\u0dc1\u0dca\u200d\u0dbb\u0dba:"
WEB_TEXT3["ta"]["src_forecast_not_official"] = "\u0bae\u0bc1\u0ba9\u0bcd\u0ba9\u0bb1\u0bbf\u0bb5\u0bbf\u0baa\u0bcd\u0baa\u0bc1 \u0bae\u0bbe\u0ba4\u0bbf\u0bb0\u0bbf, \u0b85\u0ba4\u0bbf\u0b95\u0bbe\u0bb0\u0baa\u0bc2\u0bb0\u0bcd\u0bb5 \u0b8e\u0b9a\u0bcd\u0b9a\u0bb0\u0bbf\u0b95\u0bcd\u0b95\u0bc8 \u0b85\u0bb2\u0bcd\u0bb2. \u0bae\u0bc2\u0bb2\u0bae\u0bcd:"

# Flood and cyclone pages use Sri Lankan government sources only.
WEB_TEXT3["en"].update({
    "flood_sub": "Official flood warnings for your area from the Irrigation Department (river levels), the Disaster Management Centre and the Department of Meteorology.",
    "cyc_sub": "Official cyclone and strong-wind warnings for your area from the Department of Meteorology and the Disaster Management Centre.",
    "gov_check_here": "For the latest river levels and cyclone bulletins, check the official sites:"})
WEB_TEXT3["si"].update({
    "flood_sub": "වාරිමාර්ග දෙපාර්තමේන්තුව (ගංගා ජල මට්ටම්), ආපදා කළමනාකරණ මධ්‍යස්ථානය සහ කාලගුණ විද්‍යා දෙපාර්තමේන්තුව නිකුත් කරන, ඔබේ ප්‍රදේශයට අදාළ නිල ගංවතුර අනතුරු ඇඟවීම්.",
    "cyc_sub": "කාලගුණ විද්‍යා දෙපාර්තමේන්තුව සහ ආපදා කළමනාකරණ මධ්‍යස්ථානය නිකුත් කරන, ඔබේ ප්‍රදේශයට අදාළ නිල සුළි කුණාටු සහ තද සුළං අනතුරු ඇඟවීම්.",
    "gov_check_here": "නවතම ගංගා ජල මට්ටම් සහ සුළි කුණාටු නිවේදන සඳහා නිල වෙබ් අඩවි බලන්න:"})
WEB_TEXT3["ta"].update({
    "flood_sub": "நீர்ப்பாசனத் திணைக்களம் (ஆற்று நீர் மட்டங்கள்), அனர்த்த முகாமைத்துவ நிலையம் மற்றும் வளிமண்டலவியல் திணைக்களம் வெளியிடும், உங்கள் பகுதிக்கான அதிகாரபூர்வ வெள்ள எச்சரிக்கைகள்.",
    "cyc_sub": "வளிமண்டலவியல் திணைக்களம் மற்றும் அனர்த்த முகாமைத்துவ நிலையம் வெளியிடும், உங்கள் பகுதிக்கான அதிகாரபூர்வ சூறாவளி மற்றும் பலத்த காற்று எச்சரிக்கைகள்.",
    "gov_check_here": "சமீபத்திய ஆற்று நீர் மட்டங்கள் மற்றும் சூறாவளி அறிவிப்புகளுக்கு அதிகாரபூர்வ இணையதளங்களைப் பார்க்கவும்:"})

# Hazard Hub: landslide & rain, flood, storm & cyclone on one screen (added 17 Dec).
# Level words follow the Department of Meteorology's own wording in its feed.
WEB_TEXT3["en"].update({
    "hub_title": "Hazard watch",
    "hub_tab_landslide": "Landslide & rain", "hub_tab_flood": "Flood", "hub_tab_storm": "Storm & cyclone",
    "hub_highest": "Highest now",
    "hub_lv_0": "No warning names your area right now", "hub_lv_1": "Be aware", "hub_lv_2": "Be prepared",
    "hub_lv_3": "Take action now",
    "hub_r_rain": "{mm} mm of rain in the last 24 hours – above NBRO's Level {n} line ({line} mm)",
    "hub_r_nbri": "NBRI landslide warning for {d} district",
    "hub_compound": "Heavy rain, storms and floods raise landslide risk together. Watch for new cracks, leaning trees or muddy water, and report them.",
    "hub_t_rain": "Rain", "hub_past_next": "last 24 h · next 24 h", "hub_t_official": "Official warnings here",
    "hub_t_ground": "Cracks · closed roads", "hub_ground_sub": "reported near you · island-wide",
    "hub_hourly": "Next 24 hours: rain and wind", "hub_legend_rain": "Rain (mm per hour)", "hub_legend_wind": "Wind gusts (km/h)",
    "hub_rivers": "River levels and flood warnings are issued by the Irrigation Department.",
    "hub_sea": "Sea area warnings", "warn_advice": "What to do",
})
WEB_TEXT3["si"].update({
    "hub_title": "අවදානම් නිරීක්ෂණය",
    "hub_tab_landslide": "නායයෑම් සහ වැසි", "hub_tab_flood": "ගංවතුර", "hub_tab_storm": "කුණාටු සහ සුළි කුණාටු",
    "hub_highest": "දැන් ඉහළම",
    "hub_lv_0": "දැනට ඔබේ ප්‍රදේශය නම් කරන අනතුරු ඇඟවීමක් නැත", "hub_lv_1": "අවධානයෙන් සිටින්න",
    "hub_lv_2": "සූදානම් වන්න", "hub_lv_3": "දැන්ම ක්‍රියාත්මක වන්න",
    "hub_r_rain": "පසුගිය පැය 24 තුළ වැසි මි.මී. {mm} – NBRO {n} වන මට්ටමේ සීමාවට (මි.මී. {line}) වඩා වැඩියි",
    "hub_r_nbri": "{d} දිස්ත්‍රික්කයට NBRI නායයෑම් අනතුරු ඇඟවීමක් ඇත",
    "hub_compound": "අධික වැසි, කුණාටු සහ ගංවතුර එක්ව නායයෑම් අවදානම වැඩි කරයි. නව ඉරිතැලීම්, ඇල වූ ගස් හෝ මඩ සහිත ජලය ගැන අවධානයෙන් සිට ඒවා වාර්තා කරන්න.",
    "hub_t_rain": "වැසි", "hub_past_next": "පසුගිය පැය 24 · ඉදිරි පැය 24", "hub_t_official": "මෙහි නිල අනතුරු ඇඟවීම්",
    "hub_t_ground": "ඉරිතැලීම් · වසා ඇති මාර්ග", "hub_ground_sub": "ඔබ අසල වාර්තා වූ · මුළු දිවයිනේම",
    "hub_hourly": "ඉදිරි පැය 24: වැසි සහ සුළඟ", "hub_legend_rain": "වැසි (පැයකට මි.මී.)", "hub_legend_wind": "සුළං වේගය (පැයට කි.මී.)",
    "hub_rivers": "ගංගා ජල මට්ටම් සහ ගංවතුර අනතුරු ඇඟවීම් නිකුත් කරන්නේ වාරිමාර්ග දෙපාර්තමේන්තුවයි.",
    "hub_sea": "මුහුදු ප්‍රදේශ අනතුරු ඇඟවීම්", "warn_advice": "කළ යුතු දේ",
})
WEB_TEXT3["ta"].update({
    "hub_title": "அபாயக் கண்காணிப்பு",
    "hub_tab_landslide": "மண்சரிவு மற்றும் மழை", "hub_tab_flood": "வெள்ளம்", "hub_tab_storm": "புயல் மற்றும் சூறாவளி",
    "hub_highest": "இப்போது அதிகம்",
    "hub_lv_0": "தற்போது உங்கள் பகுதியைக் குறிப்பிடும் எச்சரிக்கை இல்லை", "hub_lv_1": "விழிப்புடன் இருங்கள்",
    "hub_lv_2": "தயாராக இருங்கள்", "hub_lv_3": "உடனே நடவடிக்கை எடுங்கள்",
    "hub_r_rain": "கடந்த 24 மணி நேரத்தில் {mm} மி.மீ மழை – NBRO இன் நிலை {n} எல்லைக்கு ({line} மி.மீ) மேல்",
    "hub_r_nbri": "{d} மாவட்டத்துக்கு NBRI மண்சரிவு எச்சரிக்கை உள்ளது",
    "hub_compound": "கனமழை, புயல் மற்றும் வெள்ளம் சேர்ந்து மண்சரிவு அபாயத்தை அதிகரிக்கின்றன. புதிய வெடிப்புகள், சாய்ந்த மரங்கள் அல்லது சேற்று நீரைக் கவனித்து அவற்றை அறிவிக்கவும்.",
    "hub_t_rain": "மழை", "hub_past_next": "கடந்த 24 மணி · அடுத்த 24 மணி", "hub_t_official": "இங்கு அதிகாரபூர்வ எச்சரிக்கைகள்",
    "hub_t_ground": "வெடிப்புகள் · மூடிய வீதிகள்", "hub_ground_sub": "உங்கள் அருகில் அறிவிக்கப்பட்டவை · நாடு முழுவதும்",
    "hub_hourly": "அடுத்த 24 மணி: மழை மற்றும் காற்று", "hub_legend_rain": "மழை (மணிக்கு மி.மீ)", "hub_legend_wind": "காற்று வேகம் (கி.மீ/மணி)",
    "hub_rivers": "ஆற்று நீர் மட்டங்கள் மற்றும் வெள்ள எச்சரிக்கைகளை நீர்ப்பாசனத் திணைக்களம் வெளியிடுகிறது.",
    "hub_sea": "கடற்பகுதி எச்சரிக்கைகள்", "warn_advice": "என்ன செய்ய வேண்டும்",
})
WEB_TEXT3["en"].update({"haz_landslide": "Landslide", "haz_marine": "Sea areas"})
WEB_TEXT3["si"].update({"haz_landslide": "නායයෑම", "haz_marine": "මුහුදු ප්‍රදේශ"})
WEB_TEXT3["ta"].update({"haz_landslide": "மண்சரிவு", "haz_marine": "கடற்பகுதிகள்"})

# Officer accounts (17 Dec): the area comes from the account, set by the admin.
WEB_TEXT3["en"].update({
    "officer_id": "Officer ID", "officer_id_hint": "Leave empty if you were given only a PIN.",
    "wrong_login": "Wrong officer ID or PIN.", "officer_login_off": "Officer sign-in is not set up on this server.",
    "too_many_tries": "Too many wrong tries. Wait one minute and try again.",
    "officer_area_fixed": "Your GN division is set by your account.",
})
WEB_TEXT3["si"].update({
    "officer_id": "නිලධාරී හැඳුනුම් අංකය", "officer_id_hint": "ඔබට ලැබුණේ PIN අංකය පමණක් නම් මෙය හිස්ව තබන්න.",
    "wrong_login": "නිලධාරී හැඳුනුම් අංකය හෝ PIN අංකය වැරදියි.", "officer_login_off": "මෙම සේවාදායකයේ නිලධාරී පිවිසුම සකසා නැත.",
    "too_many_tries": "වැරදි උත්සාහයන් වැඩියි. විනාඩියක් රැඳී නැවත උත්සාහ කරන්න.",
    "officer_area_fixed": "ඔබේ ග්‍රාම නිලධාරී වසම ඔබේ ගිණුම මගින් සකසා ඇත.",
})
WEB_TEXT3["ta"].update({
    "officer_id": "உத்தியோகத்தர் அடையாள எண்", "officer_id_hint": "உங்களுக்கு PIN மட்டும் வழங்கப்பட்டிருந்தால் இதை வெறுமையாக விடவும்.",
    "wrong_login": "உத்தியோகத்தர் அடையாள எண் அல்லது PIN தவறு.", "officer_login_off": "இந்தச் சேவையகத்தில் உத்தியோகத்தர் உள்நுழைவு அமைக்கப்படவில்லை.",
    "too_many_tries": "தவறான முயற்சிகள் அதிகம். ஒரு நிமிடம் காத்திருந்து மீண்டும் முயற்சிக்கவும்.",
    "officer_area_fixed": "உங்கள் கிராம உத்தியோகத்தர் பிரிவு உங்கள் கணக்கின் மூலம் அமைக்கப்பட்டுள்ளது.",
})

# Round 2 (17 Dec): expired NBRI notices, clearer numbers, nearby centres, pin address, photo tips,
# "someone is missing", home status line, rain watch list. Sinhala and Tamil are drafts (see CHECKED).
_R2 = {
    "nbri_expired": ("No current NBRI landslide warning.", "දැනට බලපවත්නා NBRI නායයෑම් අනතුරු ඇඟවීමක් නැත.",
                     "தற்போது நடைமுறையில் உள்ள NBRI மண்சரிவு எச்சரிக்கை இல்லை."),
    "nbri_last_one": ("Last one:", "අවසාන එක:", "கடைசியானது:"),
    "nbri_age_unknown": ("We couldn't check when this was issued. Check nbri.gov.lk.",
                         "මෙය නිකුත් කළේ කවදාදැයි පරීක්ෂා කිරීමට නොහැකි විය. nbri.gov.lk බලන්න.",
                         "இது எப்போது வெளியிடப்பட்டது என்பதைச் சரிபார்க்க முடியவில்லை. nbri.gov.lk ஐப் பாருங்கள்."),
    "hub_t_rain24": ("Rain, last 24 h", "වැසි, පසුගිය පැය 24", "மழை, கடந்த 24 மணி"),
    "hub_rain_next": ("Next 24 h: {mm} mm expected", "ඉදිරි පැය 24: මි.මී. {mm} අපේක්ෂිතයි",
                      "அடுத்த 24 மணி: {mm} மி.மீ. எதிர்பார்க்கப்படுகிறது"),
    "hub_t_cracks": ("Cracks reported near you", "ඔබ අසල වාර්තා වූ ඉරිතැලීම්", "உங்கள் அருகில் அறிவிக்கப்பட்ட வெடிப்புகள்"),
    "hub_roads_n": ("{n} closed roads island-wide", "මුළු දිවයිනේම වසා ඇති මාර්ග {n}", "நாடு முழுவதும் மூடப்பட்ட வீதிகள் {n}"),
    "shelters_none_15": ("No safety centre listed within 15 km yet. In danger, call 117.",
                         "කි.මී. 15ක් ඇතුළත ආරක්ෂිත මධ්‍යස්ථානයක් තවම ලැයිස්තුගත කර නැත. අනතුරක නම් 117 අමතන්න.",
                         "15 கி.மீ.க்குள் பாதுகாப்பு நிலையம் இன்னும் பட்டியலிடப்படவில்லை. ஆபத்தில் இருந்தால் 117 ஐ அழைக்கவும்."),
    "shelters_halls_map": ("Schools and community halls near this place", "මෙම ස්ථානය අසල පාසල් සහ ප්‍රජා ශාලා",
                           "இந்த இடத்திற்கு அருகிலுள்ள பாடசாலைகள் மற்றும் சமூக மண்டபங்கள்"),
    "shelters_halls_note": ("Not checked by a GN officer. Ask your GN officer before going there.",
                            "ග්‍රාම නිලධාරී විසින් පරීක්ෂා කර නැත. එහි යාමට පෙර ඔබේ ග්‍රාම නිලධාරීගෙන් අසන්න.",
                            "கிராம உத்தியோகத்தரால் சரிபார்க்கப்படவில்லை. அங்கு செல்லும் முன் உங்கள் கிராம உத்தியோகத்தரிடம் கேளுங்கள்."),
    "no_centre_type": ("No safety centre within 15 km. Type the place to send people to.",
                       "කි.මී. 15ක් ඇතුළත ආරක්ෂිත මධ්‍යස්ථානයක් නැත. ජනතාව යැවිය යුතු ස්ථානය ටයිප් කරන්න.",
                       "15 கி.மீ.க்குள் பாதுகாப்பு நிலையம் இல்லை. மக்களை அனுப்ப வேண்டிய இடத்தைத் தட்டச்சு செய்யுங்கள்."),
    "addr_label": ("Address or landmark (you can correct this)", "ලිපිනය හෝ හඳුනාගත හැකි ස්ථානය (ඔබට මෙය නිවැරදි කළ හැක)",
                   "முகவரி அல்லது அடையாளம் (நீங்கள் இதைத் திருத்தலாம்)"),
    "addr_wait": ("Finding the address…", "ලිපිනය සොයමින්…", "முகவரியைத் தேடுகிறது…"),
    "addr_placeholder": ("e.g. near the temple, Main Street", "උදා: පන්සල අසල, ප්‍රධාන වීදිය", "உதா: கோவிலுக்கு அருகில், பிரதான வீதி"),
    "addr_found": ("Found from the map (OpenStreetMap).", "සිතියමෙන් සොයාගත්තා (OpenStreetMap).",
                   "வரைபடத்திலிருந்து கண்டறியப்பட்டது (OpenStreetMap)."),
    "addr_none": ("No address found. You can type one.", "ලිපිනයක් හමු නොවීය. ඔබට එකක් ටයිප් කළ හැක.",
                  "முகவரி கிடைக்கவில்லை. நீங்கள் தட்டச்சு செய்யலாம்."),
    "addr_gn_note": ("The GN officer is chosen from the pin, not from this text.",
                     "ග්‍රාම නිලධාරී තෝරන්නේ සිතියමේ ලක්ෂ්‍යයෙන් මිස මෙම පෙළෙන් නොවේ.",
                     "கிராம உத்தியோகத்தர் வரைபடப் புள்ளியிலிருந்து தேர்ந்தெடுக்கப்படுகிறார், இந்த உரையிலிருந்து அல்ல."),
    "addr_given": ("Address given", "ලබා දුන් ලිපිනය", "வழங்கப்பட்ட முகவரி"),
    "tip_safe": ("Stay off the slope and don't stand below it. If the ground is moving, leave and call 117.",
                 "බෑවුම මත හෝ ඊට පහළින් නොසිටින්න. පොළොව චලනය වේ නම්, ඉවත් වී 117 අමතන්න.",
                 "சரிவின் மீதோ அதற்குக் கீழோ நிற்காதீர்கள். நிலம் நகர்ந்தால், வெளியேறி 117 ஐ அழைக்கவும்."),
    "tip_coin": ("If you can reach it safely, put a coin beside the crack.",
                 "ආරක්ෂිතව ළඟා විය හැකි නම්, ඉරිතැලීම අසලින් කාසියක් තබන්න.",
                 "பாதுகாப்பாக அணுக முடிந்தால், வெடிப்பின் அருகில் ஒரு நாணயத்தை வையுங்கள்."),
    "tip_two": ("Take the photo in daylight, close enough that the crack fills most of the picture.",
                "දිවා ආලෝකයේ, ඉරිතැලීම පින්තූරයෙන් වැඩි කොටසක් පිරෙන තරම් ළඟින් ඡායාරූපය ගන්න.",
                "பகல் வெளிச்சத்தில், வெடிப்பு படத்தின் பெரும்பகுதியை நிரப்பும் அளவுக்கு அருகில் புகைப்படம் எடுங்கள்."),
    "as_missing": ("Someone from my home is missing", "මගේ නිවසේ කෙනෙක් අතුරුදහන්", "என் வீட்டில் ஒருவர் காணவில்லை"),
    "missing_call": ("Also call Police 119 or the Disaster Management Centre 117 now.",
                     "දැන්ම පොලිසිය 119 හෝ ආපදා කළමනාකරණ මධ්‍යස්ථානය 117 ද අමතන්න.",
                     "இப்போதே பொலிஸ் 119 அல்லது அனர்த்த முகாமைத்துவ நிலையம் 117 ஐயும் அழைக்கவும்."),
    "missing_private": ("This goes only to your GN officer and is never shown to the public. Do not add photos or ID numbers.",
                        "මෙය යන්නේ ඔබේ ග්‍රාම නිලධාරීට පමණි, කිසිවිටෙක මහජනයාට පෙන්වන්නේ නැත. ඡායාරූප හෝ හැඳුනුම්පත් අංක එක් නොකරන්න.",
                        "இது உங்கள் கிராம உத்தியோகத்தருக்கு மட்டுமே செல்லும், ஒருபோதும் பொதுமக்களுக்குக் காட்டப்படாது. புகைப்படங்களையோ அடையாள எண்களையோ சேர்க்க வேண்டாம்."),
    "missing_people": ("How many people are missing?", "අතුරුදහන් වූයේ කී දෙනෙක්ද?", "எத்தனை பேர் காணவில்லை?"),
    "missing_note": ("Where and when were they last seen?", "ඔවුන් අවසන් වරට දුටුවේ කොහේද, කවදාද?",
                     "அவர்கள் கடைசியாக எங்கே, எப்போது காணப்பட்டார்கள்?"),
    "missing_note_hint": ("e.g. went to the tea estate at 3 pm. Add a phone number to reach you.",
                          "උදා: ප.ව. 3ට තේ වත්තට ගියා. ඔබව සම්බන්ධ කර ගත හැකි දුරකථන අංකයක් එක් කරන්න.",
                          "உதா: மாலை 3 மணிக்கு தேயிலைத் தோட்டத்திற்குச் சென்றார். உங்களைத் தொடர்புகொள்ள ஒரு தொலைபேசி எண்ணைச் சேர்க்கவும்."),
    "home_none": ("No warnings for {p}", "{p} සඳහා අනතුරු ඇඟවීම් නැත", "{p}: எச்சரிக்கைகள் இல்லை"),
    "home_unknown": ("We couldn't check warnings right now", "දැන් අනතුරු ඇඟවීම් පරීක්ෂා කිරීමට නොහැකි විය",
                     "இப்போது எச்சரிக்கைகளைச் சரிபார்க்க முடியவில்லை"),
    "home_rain_next": ("{mm} mm of rain expected in the next 24 h", "ඉදිරි පැය 24 තුළ මි.මී. {mm} ක වැසි අපේක්ෂිතයි",
                       "அடுத்த 24 மணி நேரத்தில் {mm} மி.மீ. மழை எதிர்பார்க்கப்படுகிறது"),
    "home_keep_watching": ("Keep watching for new cracks", "නව ඉරිතැලීම් ගැන දිගටම අවධානයෙන් සිටින්න",
                           "புதிய வெடிப்புகளைத் தொடர்ந்து கவனியுங்கள்"),
    "rw_title": ("Rain watch: every DS division", "වැසි නිරීක්ෂණය: සියලු ප්‍රාදේශීය ලේකම් කොට්ඨාස",
                 "மழைக் கண்காணிப்பு: அனைத்து பிரதேச செயலகப் பிரிவுகளும்"),
    "rw_sub": ("Forecast rain for the next 24 hours, against NBRO's lines (75, 100, 150 mm). Updates by itself.",
               "ඉදිරි පැය 24 සඳහා වැසි පුරෝකථනය, NBRO සීමා (මි.මී. 75, 100, 150) සමඟ. ස්වයංක්‍රීයව යාවත්කාලීන වේ.",
               "அடுத்த 24 மணி நேர மழை முன்னறிவிப்பு, NBRO வரம்புகளுடன் (75, 100, 150 மி.மீ.). தானாகவே புதுப்பிக்கப்படும்."),
    "rw_sub_ditwah": ("Demo: the wettest day of Cyclone Ditwah (25–29 Nov 2025), rain that fell.",
                      "නිරූපණය: ඩිට්වා සුළි කුණාටුවේ (2025 නොවැ. 25–29) වැඩිම වැසි දිනය, ඇද හැලුණු වැසි.",
                      "மாதிரி: டித்வா சூறாவளியின் (25–29 நவ. 2025) அதிக மழை பெய்த நாள், பெய்த மழை."),
    "rw_unavailable": ("We couldn't load the rain forecast right now.", "දැන් වැසි පුරෝකථනය ලබා ගැනීමට නොහැකි විය.",
                       "இப்போது மழை முன்னறிவிப்பைப் பெற முடியவில்லை."),
    "rw_mm_next": ("{mm} mm expected in the next 24 h", "ඉදිරි පැය 24 තුළ මි.මී. {mm} අපේක්ෂිතයි",
                   "அடுத்த 24 மணி நேரத்தில் {mm} மி.மீ. எதிர்பார்க்கப்படுகிறது"),
    "rw_mm_fell": ("{mm} mm fell in one day", "එක් දිනකදී මි.මී. {mm} ඇද හැලුණි", "ஒரே நாளில் {mm} மி.மீ. பெய்தது"),
    "rw_urgent": ("Urgent (150 mm+)", "හදිසි (මි.මී. 150+)", "அவசரம் (150 மி.மீ.+)"),
    "rw_act": ("Act (100 mm+)", "ක්‍රියා කරන්න (මි.මී. 100+)", "செயல்படுங்கள் (100 மி.மீ.+)"),
    "rw_watch": ("Watch (75 mm+)", "නිරීක්ෂණය (මි.මී. 75+)", "கவனியுங்கள் (75 மி.மீ.+)"),
    "rw_below": ("below 75 mm", "මි.මී. 75ට අඩු", "75 மி.மீ.க்குக் குறைவு"),
    "rw_none": ("None of the {n} divisions expects 75 mm or more.", "කොට්ඨාස {n} න් එකකටවත් මි.මී. 75 හෝ ඊට වැඩි වැසි අපේක්ෂිත නැත.",
                "{n} பிரிவுகளில் எதிலும் 75 மி.மீ. அல்லது அதற்கு மேல் எதிர்பார்க்கப்படவில்லை."),
    "rw_open": ("Open crack reports: {n}", "විවෘත ඉරිතැලීම් වාර්තා {n}", "{n} திறந்த வெடிப்பு அறிக்கைகள்"),
    "rw_not_official": ("Rain forecast (Open-Meteo), not an official NBRO warning. Use it to get ready.",
                        "වැසි පුරෝකථනය (Open-Meteo), නිල NBRO අනතුරු ඇඟවීමක් නොවේ. සූදානම් වීමට භාවිත කරන්න.",
                        "மழை முன்னறிவிப்பு (Open-Meteo), அதிகாரபூர்வ NBRO எச்சரிக்கை அல்ல. தயாராவதற்குப் பயன்படுத்துங்கள்."),
    "tile_hazard": ("Warnings & weather", "අනතුරු ඇඟවීම් සහ කාලගුණය", "எச்சரிக்கைகள் & வானிலை"),
    "tile_hazard_rain": ("Next 24 h: {mm} mm", "ඉදිරි පැය 24: මි.මී. {mm}", "அடுத்த 24 மணி: {mm} மி.மீ."),
    "rw_spots": ("Your open report spots", "ඔබේ විවෘත වාර්තා ස්ථාන", "உங்கள் திறந்த அறிக்கை இடங்கள்"),
}
for _k, (_en, _si, _ta) in _R2.items():
    WEB_TEXT3["en"][_k], WEB_TEXT3["si"][_k], WEB_TEXT3["ta"][_k] = _en, _si, _ta
