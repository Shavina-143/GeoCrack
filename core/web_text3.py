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
