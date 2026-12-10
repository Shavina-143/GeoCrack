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
    "demo_spot": ("demo spot", "demo ස්ථානය", "demo இடம்"),
    "sg_ground_crack": ("ground crack", "බිමේ ඉරිතැලීම", "நில வெடிப்பு"),
    "sg_wall_or_floor_crack": ("crack in a wall or floor", "බිත්තියේ හෝ පොළවේ ඉරිතැලීම", "சுவர் அல்லது தரை வெடிப்பு"),
    "sg_leaning_tree_post_or_fence": ("leaning tree, post or fence", "ඇලවූ ගසක්, කණුවක් හෝ වැටක්", "சாய்ந்த மரம், கம்பம் அல்லது வேலி"),
    "sg_new_spring_or_seepage": ("new spring or seepage", "නව උල්පතක් හෝ ජලය කාන්දු වීම", "புதிய ஊற்று அல்லது நீர்க் கசிவு"),
    "sg_muddy_water": ("muddy water", "මඩ සහිත ජලය", "சேற்று நீர்"),
    "sg_spring_blocked_or_gone": ("spring blocked or dried up", "උල්පත අවහිර වීම හෝ සිඳී යාම", "ஊற்று அடைபட்டது அல்லது வற்றியது"),
    "sg_slope_bulge_or_slump": ("slope bulging or slumping", "බෑවුම ඉදිමීම හෝ පහත වැටීම", "சரிவு வீங்குதல் அல்லது இறங்குதல்"),
    "sg_fallen_rocks_or_soil": ("fallen rocks or soil", "වැටුණු ගල් හෝ පස්", "விழுந்த பாறைகள் அல்லது மண்"),
    "sev_low": ("low", "අඩු", "குறைவு"), "sev_medium": ("medium", "මධ්‍යම", "நடுத்தரம்"), "sev_high": ("high", "ඉහළ", "அதிகம்"),
    "em_117": ("Disaster Management Centre", "ආපදා කළමනාකරණ මධ්‍යස්ථානය", "அனர்த்த முகாமைத்துவ நிலையம்"),
    "em_1990": ("Suwa Seriya ambulance", "සුව සැරිය ගිලන් රථ", "சுவ செரிய அம்புலன்ஸ்"),
    "em_119": ("Police emergency", "පොලිස් හදිසි ඇමතුම", "பொலிஸ் அவசர அழைப்பு"),
    "rain_src_live": ("Open-Meteo, live", "Open-Meteo, සජීවී", "Open-Meteo, நேரலை"),
    "rain_src_ditwah": ("Demo: Cyclone Ditwah rain", "Demo: දිට්වා සුළි කුණාටුවේ වර්ෂාව", "Demo: டித்வா புயல் மழை"),
    "rain_src_unavailable": ("rain data not reachable (not counted)", "වර්ෂා දත්ත ලබා ගත නොහැක (ගණන් නොගනී)",
                             "மழைத் தரவு கிடைக்கவில்லை (கணக்கிடப்படவில்லை)"),
    "machine_translated_short": ("machine translated", "යන්ත්‍ර පරිවර්තනය", "இயந்திர மொழிபெயர்ப்பு"),
    "original_text": ("Original", "මුල් පාඨය", "மூல உரை"),
    "ht_fallen_tree": ("Fallen tree", "ඇද වැටුණු ගසක්", "விழுந்த மரம்"),
    "ht_rocks_or_rockfall": ("Rocks on the road", "මාර්ගයේ ගල්", "சாலையில் பாறைகள்"),
    "ht_mud_or_landslide_debris": ("Mud or landslide debris", "මඩ හෝ නායයෑම් සුන්බුන්", "சேறு அல்லது மண்சரிவுக் குப்பை"),
    "ht_road_collapse_or_crack": ("Road collapsed or cracked", "මාර්ගය කඩා වැටී හෝ ඉරිතලා", "சாலை இடிந்தது அல்லது வெடித்தது"),
    "ht_flood_water": ("Flood water", "ගංවතුර", "வெள்ள நீர்"),
    "ht_other": ("Road hazard", "මාර්ග අනතුරක්", "சாலை அபாயம்"),
    "ht_none": ("Road hazard", "මාර්ග අනතුරක්", "சாலை அபாயம்"),
    "q_R1": ("What is the warning level in my area right now?", "මගේ ප්‍රදේශයේ දැන් අනතුරු මට්ටම කුමක්ද?",
             "என் பகுதியின் தற்போதைய எச்சரிக்கை நிலை என்ன?"),
    "q_R2": ("What should I do now?", "මම දැන් කුමක් කළ යුතුද?", "நான் இப்போது என்ன செய்ய வேண்டும்?"),
    "q_R3": ("What happened to my report? Has the GN seen it?", "මගේ වාර්තාවට මොකද වුණේ? ග්‍රාම නිලධාරී එය දැක්කද?",
             "என் அறிக்கைக்கு என்ன ஆனது? கிராம உத்தியோகத்தர் பார்த்தாரா?"),
    "q_R4": ("When do I need to send a new photo?", "මම නව ඡායාරූපයක් යැවිය යුත්තේ කවදාද?",
             "நான் எப்போது புதிய புகைப்படம் அனுப்ப வேண்டும்?"),
    "q_R5": ("Are there road blocks near me?", "මා අසල මාර්ග අවහිර වී තිබේද?", "என் அருகில் சாலைத் தடைகள் உள்ளனவா?"),
    "q_R6": ("How much rain has fallen here, and how much is expected?", "මෙහි කොපමණ වැසි වැටුණාද, තව කොපමණ බලාපොරොත්තු වේද?",
             "இங்கு எவ்வளவு மழை பெய்தது, இன்னும் எவ்வளவு எதிர்பார்க்கப்படுகிறது?"),
    "q_R7": ("Where is the safe place for my area?", "මගේ ප්‍රදේශයේ ආරක්ෂිත ස්ථානය කොහේද?", "என் பகுதிக்கான பாதுகாப்பான இடம் எங்கே?"),
    "q_R8": ("What warning signs should I look out for?", "මා සොයා බැලිය යුතු අනතුරු ලකුණු මොනවාද?",
             "நான் கவனிக்க வேண்டிய எச்சரிக்கை அறிகுறிகள் எவை?"),
    "q_R9": ("How do I take a good photo of a crack?", "ඉරිතැලීමක හොඳ ඡායාරූපයක් ගන්නේ කෙසේද?",
             "வெடிப்பை நன்றாகப் புகைப்படம் எடுப்பது எப்படி?"),
    "q_R10": ("Who do I call in an emergency?", "හදිසි අවස්ථාවකදී මා අමතන්නේ කාටද?", "அவசர நிலையில் யாரை அழைக்க வேண்டும்?"),
    "q_G1": ("What needs my attention right now?", "දැන් මගේ අවධානය අවශ්‍ය කුමක් සඳහාද?", "இப்போது என் கவனம் எதற்குத் தேவை?"),
    "q_G2": ("Summarise today's reports for my division", "මගේ වසමේ අද වාර්තා සාරාංශ කරන්න",
             "என் பிரிவின் இன்றைய அறிக்கைகளைச் சுருக்கவும்"),
    "q_G3": ("Which spots are overdue for a new photo?", "නව ඡායාරූපයක් ප්‍රමාද වී ඇති ස්ථාන මොනවාද?",
             "புதிய புகைப்படம் தாமதமான இடங்கள் எவை?"),
    "q_G4": ("Which Level 3 and Level 2 reports have not been visited yet?",
             "තවම පැමිණ නොබැලූ 3 සහ 2 මට්ටමේ වාර්තා මොනවාද?", "இன்னும் பார்வையிடாத நிலை 3, நிலை 2 அறிக்கைகள் எவை?"),
    "q_G5": ("What does the latest NBRI bulletin say?", "නවතම NBRI නිවේදනයේ කුමක් සඳහන්ද?", "சமீபத்திய NBRI அறிவிப்பு என்ன சொல்கிறது?"),
    "q_G6": ("Which spots expect heavy rain in the next 24 hours?", "ඉදිරි පැය 24 තුළ තද වැසි බලාපොරොත්තු වන ස්ථාන මොනවාද?",
             "அடுத்த 24 மணிநேரத்தில் கனமழை எதிர்பார்க்கப்படும் இடங்கள் எவை?"),
    "q_G7": ("Which roads are blocked, and since when?", "අවහිර වී ඇති මාර්ග මොනවාද, කවදා සිටද?",
             "எந்தச் சாலைகள் தடைப்பட்டுள்ளன, எப்போதிருந்து?"),
    "q_G8": ("Has a spot got worse over time?", "කාලයත් සමඟ යම් ස්ථානයක් නරක අතට හැරී තිබේද?", "காலப்போக்கில் ஏதாவது இடம் மோசமடைந்ததா?"),
    "q_G9": ("If I confirm the open alert, how many households get it, and in which languages?",
             "විවෘත අනතුරු ඇඟවීම තහවුරු කළොත් නිවාස කීයකට, කුමන භාෂාවලින් එය ලැබේද?",
             "திறந்த எச்சரிக்கையை உறுதிப்படுத்தினால் எத்தனை வீடுகளுக்கு, எந்த மொழிகளில் செல்லும்?"),
    "q_G10": ("Draft a short note to the DS office about today's situation",
              "අද තත්ත්වය ගැන ප්‍රාදේශීය ලේකම් කාර්යාලයට කෙටි සටහනක් කෙටුම්පත් කරන්න",
              "இன்றைய நிலைமை பற்றி பிரதேச செயலகத்துக்கு ஒரு சிறு குறிப்பு வரைவு செய்யவும்"),
    "lang_label": ("Language", "භාෂාව", "மொழி"),
    "nbri_reading": ("Reading the full NBRI bulletin for DS-level warnings…", "DS මට්ටමේ අනතුරු ඇඟවීම් සඳහා සම්පූර්ණ NBRI නිවේදනය කියවමින්…",
                     "DS மட்ட எச்சரிக்கைகளுக்காக முழு NBRI அறிவிப்பைப் படிக்கிறது…"),
    "chat_welcome": ("Hello! Ask me about the warning level in your area, your reports, roads, rain or who to call.",
                     "ආයුබෝවන්! ඔබේ ප්‍රදේශයේ අනතුරු මට්ටම, ඔබේ වාර්තා, මාර්ග, වර්ෂාව හෝ අමතන්නේ කාටද යන්න ගැන මගෙන් අහන්න.",
                     "வணக்கம்! உங்கள் பகுதியின் எச்சரிக்கை நிலை, உங்கள் அறிக்கைகள், சாலைகள், மழை அல்லது யாரை அழைப்பது என்று என்னிடம் கேளுங்கள்."),
    "chat_welcome_gn": ("Hello! Ask me what needs your attention, for a summary of today, NBRI warnings, rain or roads.",
                        "ආයුබෝවන්! ඔබේ අවධානය අවශ්‍ය දේ, අද සාරාංශය, NBRI අනතුරු ඇඟවීම්, වර්ෂාව හෝ මාර්ග ගැන මගෙන් අහන්න.",
                        "வணக்கம்! உங்கள் கவனம் தேவையானவை, இன்றைய சுருக்கம், NBRI எச்சரிக்கைகள், மழை அல்லது சாலைகள் பற்றி என்னிடம் கேளுங்கள்."),
    "chat_hint": ("Hi! Questions about warnings, your reports or roads? Ask GeoCrack.",
                  "ආයුබෝවන්! අනතුරු ඇඟවීම්, ඔබේ වාර්තා හෝ මාර්ග ගැන ප්‍රශ්න තිබේද? GeoCrack ගෙන් අහන්න.",
                  "வணக்கம்! எச்சரிக்கைகள், உங்கள் அறிக்கைகள் அல்லது சாலைகள் பற்றி கேள்விகளா? GeoCrack இடம் கேளுங்கள்."),
    "chat_online": ("Answers in your language · powered by Gemini", "ඔබේ භාෂාවෙන් පිළිතුරු · Gemini මගින්",
                    "உங்கள் மொழியில் பதில்கள் · Gemini மூலம்"),
    "my_reports": ("My reports", "මගේ වාර්තා", "எனது அறிக்கைகள்"),
    "rs_new": ("Sent to the GN officer", "ග්‍රාම නිලධාරීට යවා ඇත", "கிராம உத்தியோகத்தருக்கு அனுப்பப்பட்டது"),
    "rs_visited": ("The GN officer visited", "ග්‍රාම නිලධාරී පැමිණ බැලුවා", "கிராம உத்தியோகத்தர் வந்து பார்வையிட்டார்"),
    "rs_monitoring": ("The GN officer is monitoring it", "ග්‍රාම නිලධාරී එය නිරීක්ෂණය කරයි",
                      "கிராம உத்தியோகத்தர் இதைக் கண்காணிக்கிறார்"),
    "rs_fixed": ("Repair done (ask your GN before going back)", "අලුත්වැඩියා කර ඇත (ආපසු යාමට පෙර ග්‍රාම නිලධාරීගෙන් අහන්න)",
                 "பழுது சரிசெய்யப்பட்டது (திரும்பிச் செல்லும் முன் கிராம உத்தியோகத்தரிடம் கேளுங்கள்)"),
    "rs_closed": ("Report closed by the GN officer", "ග්‍රාම නිලධාරී වාර්තාව වසා දැමුවා", "கிராம உத்தியோகத்தர் அறிக்கையை மூடினார்"),
    "rs_return_allowed": ("Your GN officer has allowed residents to return", "ඔබේ ග්‍රාම නිලධාරී පදිංචිකරුවන්ට ආපසු යාමට අවසර දී ඇත",
                          "உங்கள் கிராம உத்தியோகத்தர் குடியிருப்பாளர்கள் திரும்ப அனுமதித்துள்ளார்"),
    "rs_return_watch": ("If you see new cracks, water or movement, leave again and call 117.",
                        "නව ඉරිතැලීම්, ජලය හෝ චලනයක් දුටුවහොත් නැවත ඉවත් වී 117 අමතන්න.",
                        "புதிய வெடிப்புகள், நீர் அல்லது நில அசைவு தெரிந்தால் மீண்டும் வெளியேறி 117 ஐ அழைக்கவும்."),
    "rs_nbri_still": ("NBRI still has a warning for this DS division", "NBRI තවමත් මෙම ප්‍රාදේශීය ලේකම් කොට්ඨාසයට අනතුරු ඇඟවීමක් දී ඇත",
                      "NBRI இன்னும் இந்தப் பிரதேச செயலகப் பிரிவுக்கு எச்சரிக்கை விடுத்துள்ளது"),
    "rs_no_return_yet": ("Do not go back yet. Your GN officer has not allowed residents to return.",
                         "තවම ආපසු නොයන්න. ඔබේ ග්‍රාම නිලධාරී තවම ආපසු යාමට අවසර දී නැත.",
                         "இன்னும் திரும்பிச் செல்ல வேண்டாம். உங்கள் கிராம உத்தியோகத்தர் இன்னும் அனுமதிக்கவில்லை."),
    "allow_return": ("Allow residents to return", "පදිංචිකරුවන්ට ආපසු යාමට අවසර දෙන්න", "குடியிருப்பாளர்கள் திரும்ப அனுமதி"),
    "allow_return_help": ("Only after the place has been checked by officials (GN, DS office or NBRI). "
                          "Your note is sent word for word to the households that were warned.",
                          "නිලධාරීන් (ග්‍රාම නිලධාරී, ප්‍රාදේශීය ලේකම් කාර්යාලය හෝ NBRI) ස්ථානය පරීක්ෂා කළ පසු පමණි. ඔබේ සටහන අනතුරු ඇඟවූ නිවාසවලට වචනයෙන් වචනය යවනු ලැබේ.",
                          "அதிகாரிகள் (கிராம உத்தியோகத்தர், பிரதேச செயலகம் அல்லது NBRI) இடத்தைச் சரிபார்த்த பின்னரே. உங்கள் குறிப்பு எச்சரிக்கப்பட்ட வீடுகளுக்கு அப்படியே அனுப்பப்படும்."),
    "return_note": ("Your note to residents", "පදිංචිකරුවන්ට ඔබේ සටහන", "குடியிருப்பாளர்களுக்கு உங்கள் குறிப்பு"),
    "return_note_eg": ("e.g. NBRI inspected on 8 Dec. Drain cleared. You may return.",
                       "උදා. NBRI දෙසැ. 8 පරීක්ෂා කළා. කාණුව පිරිසිදු කළා. ඔබට ආපසු යා හැක.",
                       "எ.கா. NBRI டிச. 8 அன்று ஆய்வு செய்தது. வடிகால் சுத்தம் செய்யப்பட்டது. நீங்கள் திரும்பலாம்."),
    "return_confirm": ("Officials have checked this place", "නිලධාරීන් මෙම ස්ථානය පරීක්ෂා කර ඇත", "அதிகாரிகள் இந்த இடத்தைச் சரிபார்த்துள்ளனர்"),
    "return_need": ("Write a note and tick the box first.", "මුලින් සටහනක් ලියා කොටුව සලකුණු කරන්න.", "முதலில் குறிப்பு எழுதி பெட்டியைக் குறிக்கவும்."),
    "waiting_return": ("Residents waiting to return", "ආපසු යාමට බලා සිටින පදිංචිකරුවන්", "திரும்பக் காத்திருக்கும் குடியிருப்பாளர்கள்"),
    "no_data_title": ("No mobile data? Send by SMS or call", "ජංගම දත්ත නැද්ද? SMS මගින් යවන්න හෝ අමතන්න",
                      "மொபைல் தரவு இல்லையா? SMS மூலம் அனுப்பவும் அல்லது அழைக்கவும்"),
    "no_data_help": ("SMS and calls often work when the internet does not. This opens your SMS app with the place and "
                     "your note filled in; choose your GN officer's number. In danger, call 117.",
                     "අන්තර්ජාලය නැති විටත් SMS සහ ඇමතුම් බොහෝ විට ක්‍රියා කරයි. මෙය ස්ථානය සහ ඔබේ සටහන සමඟ ඔබේ SMS යෙදුම විවෘත කරයි; "
                     "ඔබේ ග්‍රාම නිලධාරීගේ අංකය තෝරන්න. අනතුරේදී 117 අමතන්න.",
                     "இணையம் இல்லாதபோதும் SMS மற்றும் அழைப்புகள் பெரும்பாலும் வேலை செய்யும். இது இடம் மற்றும் உங்கள் குறிப்புடன் SMS செயலியைத் திறக்கும்; "
                     "உங்கள் கிராம உத்தியோகத்தரின் எண்ணைத் தேர்ந்தெடுக்கவும். ஆபத்தில் 117 ஐ அழைக்கவும்."),
    "sms_body": ("landslide warning sign at", "නායයෑම් අනතුරු ලකුණක්:", "மண்சரிவு எச்சரிக்கை அறிகுறி:"),
    "send_sms": ("Send as SMS", "SMS ලෙස යවන්න", "SMS ஆக அனுப்பு"),
    "rs_alert_confirmed": ("The GN officer confirmed the warning. Households nearby were warned.",
                           "ග්‍රාම නිලධාරී අනතුරු ඇඟවීම තහවුරු කළා. අවට නිවාසවලට දැනුම් දුන්නා.",
                           "கிராம உத்தியோகத்தர் எச்சரிக்கையை உறுதிப்படுத்தினார். அருகிலுள்ள வீடுகள் எச்சரிக்கப்பட்டன."),
    "rs_alert_dismissed": ("The GN officer checked and closed the alert", "ග්‍රාම නිලධාරී පරීක්ෂා කර අනතුරු ඇඟවීම වසා දැමුවා",
                           "கிராம உத்தியோகத்தர் சரிபார்த்து எச்சரிக்கையை மூடினார்"),
    "rs_safe_place": ("Safe place", "ආරක්ෂිත ස්ථානය", "பாதுகாப்பான இடம்"),
    "no_my_reports": ("You have not sent any reports yet.", "ඔබ තවම වාර්තා යවා නැත.", "நீங்கள் இன்னும் அறிக்கை அனுப்பவில்லை."),
    "red_no_photo": ("Do not go back to take photos. Move to a safe place now. Your GN officer will check the spot.",
                     "ඡායාරූප ගැනීමට ආපසු නොයන්න. දැන්ම ආරක්ෂිත ස්ථානයකට යන්න. ඔබගේ ග්‍රාම නිලධාරී එම ස්ථානය පරීක්ෂා කරයි.",
                     "புகைப்படம் எடுக்கத் திரும்பிச் செல்ல வேண்டாம். இப்போதே பாதுகாப்பான இடத்துக்குச் செல்லுங்கள். உங்கள் கிராம உத்தியோகத்தர் அந்த இடத்தைச் சரிபார்ப்பார்."),
    "next_photo_safe": ("If it is safe to go there, please send a new photo of this spot by",
                        "එහි යාම ආරක්ෂිත නම්, කරුණාකර මෙම ස්ථානයේ නව ඡායාරූපයක් මෙම වේලාවට පෙර එවන්න",
                        "அங்கு செல்வது பாதுகாப்பானது என்றால், இந்த இடத்தின் புதிய புகைப்படத்தை இந்த நேரத்திற்குள் அனுப்பவும்"),
    "visit_needed": ("Level 3 · visit needed", "3 වන මට්ටම · පැමිණ බැලීම අවශ්‍යයි", "நிலை 3 · நேரில் பார்வையிட வேண்டும்"),
    "mark_visited": ("Mark visited", "පැමිණ බැලූ බව සලකුණු කරන්න", "பார்வையிட்டதாகக் குறி"),
    "closed_hidden": ("closed reports are hidden. Turn on Show closed to see them.",
                      "වසා දැමූ වාර්තා සඟවා ඇත. ඒවා බැලීමට 'වසා දැමූ ඒවා පෙන්වන්න' ක්‍රියාත්මක කරන්න.",
                      "மூடிய அறிக்கைகள் மறைக்கப்பட்டுள்ளன. அவற்றைக் காண 'மூடியவற்றைக் காட்டு' ஐ இயக்கவும்."),
    "demo_mode": ("Demo: replay Cyclone Ditwah rain", "Demo: දිට්වා සුළි කුණාටුවේ වර්ෂාව නැවත පෙන්වන්න",
                  "Demo: டித்வா புயல் மழையை மீண்டும் காட்டு"),
    "demo_help": ("For the demo only. Uses the real rain of Cyclone Ditwah (Nov 2025, about 160 mm in a day) "
                  "instead of today's rain, so you can see what a Level 3 warning looks like. Turn it off to use "
                  "today's real rain.",
                  "demo සඳහා පමණි. අද වර්ෂාව වෙනුවට දිට්වා සුළි කුණාටුවේ (2025 නොවැ., දිනකට මි.මී. 160 පමණ) සැබෑ "
                  "වර්ෂාව භාවිත කරයි, එවිට 3 වන මට්ටමේ අනතුරු ඇඟවීමක් පෙනෙන ආකාරය බැලිය හැක. අද සැබෑ වර්ෂාව සඳහා එය අක්‍රිය කරන්න.",
                  "demo க்கு மட்டும். இன்றைய மழைக்குப் பதிலாக டித்வா புயலின் (2025 நவ., ஒரு நாளில் சுமார் 160 மி.மீ) "
                  "உண்மையான மழையைப் பயன்படுத்துகிறது, அதனால் 3 ஆம் நிலை எச்சரிக்கை எப்படி இருக்கும் என்று பார்க்கலாம். "
                  "இன்றைய உண்மையான மழைக்கு இதை அணைக்கவும்."),
    "nbri_latest": ("Latest NBRI landslide warning", "නවතම NBRI නායයෑම් අනතුරු ඇඟවීම", "சமீபத்திய NBRI மண்சரிவு எச்சரிக்கை"),
    "nbri_districts": ("Districts", "දිස්ත්‍රික්ක", "மாவட்டங்கள்"),
    "nbri_your_district": ("Your district is included", "ඔබේ දිස්ත්‍රික්කය ඇතුළත්ය", "உங்கள் மாவட்டம் சேர்க்கப்பட்டுள்ளது"),
    "nbri_not_your_district": ("Your district is not listed in this warning",
                               "ඔබේ දිස්ත්‍රික්කය මෙම අනතුරු ඇඟවීමේ නැත", "உங்கள் மாவட்டம் இந்த எச்சரிக்கையில் இல்லை"),
    "nbri_no_warning": ("NBRI has no landslide warning in force right now.",
                        "මේ මොහොතේ NBRI නායයෑම් අනතුරු ඇඟවීමක් නැත.", "தற்போது NBRI மண்சரிவு எச்சரிக்கை இல்லை."),
    "nbri_read_link": ("Read the warning on nbri.gov.lk", "nbri.gov.lk හි අනතුරු ඇඟවීම කියවන්න",
                       "nbri.gov.lk இல் எச்சரிக்கையைப் படிக்கவும்"),
    "nbri_unreachable": ("Could not reach nbri.gov.lk. Check official warnings there or call 117.",
                         "nbri.gov.lk වෙත ළඟා විය නොහැක. නිල අනතුරු ඇඟවීම් එහි බලන්න හෝ 117 අමතන්න.",
                         "nbri.gov.lk ஐ அணுக முடியவில்லை. அதிகாரப்பூர்வ எச்சரிக்கைகளை அங்கே பாருங்கள் அல்லது 117 ஐ அழைக்கவும்."),
    "read_auto": ("Read the latest bulletin automatically", "නවතම නිවේදනය ස්වයංක්‍රීයව කියවන්න",
                  "சமீபத்திய அறிவிப்பைத் தானாகப் படி"),
    "more_news": ("More news (AI summary of web news)", "තවත් පුවත් (වෙබ් පුවත්වල AI සාරාංශය)",
                  "மேலும் செய்திகள் (இணையச் செய்திகளின் AI சுருக்கம்)"),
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
    "map_nbri": ("NBRI warning", "NBRI අනතුරු ඇඟවීම", "NBRI எச்சரிக்கை"),
    "map_rain": ("Rain, last 24 h", "වර්ෂාව, පසුගිය පැය 24", "மழை, கடந்த 24 மணி"),
    "map_reports": ("Reports", "වාර්තා", "அறிக்கைகள்"),
    "map_rain_live": ("Rain from Open-Meteo, last 24 hours (live)", "Open-Meteo වර්ෂාව, පසුගිය පැය 24 (සජීවී)",
                      "Open-Meteo மழை, கடந்த 24 மணிநேரம் (நேரலை)"),
    "map_rain_ditwah": ("Demo: wettest day of Cyclone Ditwah (25–29 Nov 2025)",
                        "Demo: දිට්වා සුළි කුණාටුවේ වැඩිම වැසි දිනය (2025 නොවැ. 25–29)",
                        "Demo: டித்வா புயலின் அதிக மழை நாள் (2025 நவ. 25–29)"),
    "map_rain_unavailable": ("rain data not reachable right now", "වර්ෂා දත්ත දැන් ලබා ගත නොහැක",
                             "மழைத் தரவு தற்போது கிடைக்கவில்லை"),
    "map_page": ("Landslide map", "නායයෑම් සිතියම", "மண்சரிவு வரைபடம்"),
    "assistant_title": ("Ask GeoCrack", "GeoCrack ගෙන් අහන්න", "GeoCrack இடம் கேளுங்கள்"),
    "assistant_gn_title": ("GN assistant", "ග්‍රාම නිලධාරී සහායක", "கிராம உத்தியோகத்தர் உதவியாளர்"),
    "ask_placeholder": ("Type your question", "ඔබේ ප්‍රශ්නය ටයිප් කරන්න", "உங்கள் கேள்வியைத் தட்டச்சு செய்யவும்"),
    "assistant_hint": ("Answers come only from GeoCrack's reports, NBRI warnings, rain and road data. It never says a place is safe.",
                       "පිළිතුරු GeoCrack වාර්තා, NBRI අනතුරු ඇඟවීම්, වර්ෂා සහ මාර්ග දත්තවලින් පමණි. කිසි විටෙක ස්ථානයක් ආරක්ෂිත යැයි නොකියයි.",
                       "பதில்கள் GeoCrack அறிக்கைகள், NBRI எச்சரிக்கைகள், மழை மற்றும் சாலைத் தரவிலிருந்து மட்டுமே. எந்த இடமும் பாதுகாப்பானது என்று ஒருபோதும் சொல்லாது."),
    "thinking": ("Looking it up…", "සොයමින්…", "தேடுகிறது…"),
    "clear_chat": ("Clear chat", "කතාබහ මකන්න", "உரையாடலை அழி"),
    "progress_title": ("Checking your report…", "ඔබේ වාර්තාව පරීක්ෂා කරමින්…", "உங்கள் அறிக்கையைச் சரிபார்க்கிறது…"),
    "progress_road": ("Sending your road report…", "ඔබේ මාර්ග වාර්තාව යවමින්…", "உங்கள் சாலை அறிக்கையை அனுப்புகிறது…"),
    "pstep_received": ("Photo received", "ඡායාරූපය ලැබුණි", "புகைப்படம் பெறப்பட்டது"),
    "pstep_voice": ("Listening to your voice note", "ඔබේ හඬ පණිවිඩයට සවන් දෙමින්", "உங்கள் குரல் குறிப்பைக் கேட்கிறது"),
    "pstep_1": ("Looking for warning signs (Gemini)", "අනතුරු ලකුණු සොයමින් (Gemini)", "எச்சரிக்கை அறிகுறிகளைத் தேடுகிறது (Gemini)"),
    "pstep_2": ("Comparing with the last photo", "පෙර ඡායාරූපය සමඟ සසඳමින්", "முந்தைய புகைப்படத்துடன் ஒப்பிடுகிறது"),
    "pstep_3": ("Checking rain and the NBRI warning", "වර්ෂාව සහ NBRI අනතුරු ඇඟවීම පරීක්ෂා කරමින්",
                "மழை மற்றும் NBRI எச்சரிக்கையைச் சரிபார்க்கிறது"),
    "pstep_4": ("Deciding the level", "මට්ටම තීරණය කරමින්", "நிலையைத் தீர்மானிக்கிறது"),
    "pstep_5": ("Writing the summary for the GN officer", "ග්‍රාම නිලධාරීට සාරාංශය ලියමින්",
                "கிராம உத்தியோகத்தருக்குச் சுருக்கம் எழுதுகிறது"),
    "pstep_road": ("Checking what is on the road (Gemini)", "මාර්ගයේ ඇති දේ පරීක්ෂා කරමින් (Gemini)",
                   "சாலையில் உள்ளதைச் சரிபார்க்கிறது (Gemini)"),
    "pstep_saved": ("Saved and sent to the GN officer", "සුරැකී ග්‍රාම නිලධාරීට යවන ලදී",
                    "சேமிக்கப்பட்டு கிராம உத்தியோகத்தருக்கு அனுப்பப்பட்டது"),
    "pstep_done": ("Done", "අවසන්", "முடிந்தது"),
    "pstep_failed": ("Something went wrong. Try again.", "යමක් වැරදුණා. නැවත උත්සාහ කරන්න.",
                     "ஏதோ தவறு நடந்தது. மீண்டும் முயற்சிக்கவும்."),
    "todo_now": ("To do now", "දැන් කළ යුතු දේ", "இப்போது செய்ய வேண்டியவை"),
    "nothing_todo": ("Nothing waiting. New reports will appear here.", "බලාපොරොත්තුවෙන් කිසිවක් නැත. නව වාර්තා මෙහි පෙන්වයි.",
                     "காத்திருப்பது எதுவும் இல்லை. புதிய அறிக்கைகள் இங்கே தோன்றும்."),
    "needs_action": ("Needs action", "ක්‍රියාමාර්ග අවශ්‍යයි", "நடவடிக்கை தேவை"),
    "remind_resident": ("Remind resident", "පදිංචිකරුට මතක් කරන්න", "குடியிருப்பாளருக்கு நினைவூட்டு"),
    "reminder_sent": ("Reminder SMS sent (simulated)", "මතක් කිරීමේ SMS යවන ලදී (අනුකරණය)",
                      "நினைவூட்டல் SMS அனுப்பப்பட்டது (போலி)"),
    "overdue_by": ("photo overdue by", "ඡායාරූපය ප්‍රමාදය", "புகைப்படம் தாமதம்"),
    "hours_short": ("h", "පැය", "மணி"),
    "households": ("households", "නිවාස", "வீடுகள்"),
    "filter_level": ("Show levels", "පෙන්විය යුතු මට්ටම්", "காட்ட வேண்டிய நிலைகள்"),
    "show_closed": ("Show closed", "වසා දැමූ ඒවා පෙන්වන්න", "மூடியவற்றைக் காட்டு"),
    "details_open": ("Details", "විස්තර", "விவரங்கள்"),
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
        st.markdown(f"### {tr('signup_title', lang)}")
        name = st.text_input(tr("full_name", lang), key="su_name")
        nic = st.text_input(tr("nic", lang), key="su_nic", placeholder="123456789V / 200012345678")
        phone = st.text_input(tr("phone", lang), key="su_phone", placeholder="07XXXXXXXX")
        gn, ds, district = gn_picker(lang, "su", with_parts=True, home=True)
        agree = st.checkbox(tr("consent", lang), key="su_agree")
        st.caption(f"{tr('privacy_note', lang)}")

        problems = []
        if not name.strip():
            problems.append(tr("bad_name", lang))
        if nic and not valid_nic(nic):
            problems.append(tr("bad_nic", lang))
        if phone and not valid_phone(phone):
            problems.append(tr("bad_phone", lang))

        if st.button(f"{tr('send_code', lang)}", width="stretch",
                     disabled=not (name.strip() and valid_nic(nic) and valid_phone(phone))):
            ss["su_code_shown"] = send_code(phone)
        if ss.get("su_code_shown"):
            st.info(f"{tr('code_sent_sim', lang)}: **{ss['su_code_shown']}**")
            code = st.text_input(tr("enter_code", lang), key="su_code", max_chars=6)
            if st.button(f"{tr('create_account', lang)}", type="primary", width="stretch"):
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
        if st.button(f"{tr('demo_signin', lang)}", width="stretch"):
            user = register("Demo resident", "200012345678", "0771234567", "Mahawattagama", "Hali-Ela",
                            "Badulla", lang)
            ss.update(user=user, role="resident", _save_token=user["token"])
            st.rerun()
        st.button(f"{tr('back', lang)}", on_click=lambda: ss.pop("role", None))


# ---------- officer GN choice ----------

ALL = "__all__"


def gn_picker(lang: str, key: str, with_parts: bool = False, home: bool = False):
    """District -> DS division -> GN division dropdowns (Survey Department boundaries)."""
    from core.geo import gn_tree
    tree = gn_tree()
    districts = list(tree) or ["Badulla"]
    district = st.selectbox(tr("home_district" if home else "nbri_districts", lang), districts, key=f"{key}_district",
                            index=districts.index("Badulla") if "Badulla" in districts else 0)
    ds_list = list(tree.get(district, {})) or [""]
    ds = st.selectbox(tr("home_ds", lang), ds_list, key=f"{key}_ds")
    gn_list = tree.get(district, {}).get(ds, []) or [""]
    gn = st.selectbox(tr("home_gn", lang), gn_list, key=f"{key}_gn")
    return (gn, ds, district) if with_parts else gn


def nbri_notice_banner(lang: str, district: str = "", ds: str = "") -> None:
    """The newest NBRI warning (nbri.gov.lk RSS): which districts, with the link.

    When the full bulletin has been read (automatically, in the background), it also shows the
    level for the person's own DS division and the DS divisions warned in their district.
    """
    try:
        from core.nbro_feed import NBRI_WARNINGS_PAGE, latest_notice, load_bulletin, is_valid, \
            nbro_level, refresh_in_background
        n = latest_notice()
        state = refresh_in_background() if n else ""
        b = load_bulletin()
        b = b if (b and is_valid(b)) else None
    except Exception:
        n, b, state, NBRI_WARNINGS_PAGE = {}, None, "", "https://nbri.gov.lk"
    if not n:
        st.info(f"{tr('nbri_unreachable', lang)} [{tr('nbri_read_link', lang)}]({NBRI_WARNINGS_PAGE})")
        return
    link = f"[{tr('nbri_read_link', lang)} ↗]({n['link']})"
    if n.get("no_warning"):
        st.success(f"{tr('nbri_no_warning', lang)} {link}")
        return
    from core.localize import district_name
    names = ", ".join(district_name(d, lang) for d in n.get("districts") or []) or n.get("title", "")
    lines = [f"🏛️ **{tr('nbri_latest', lang)}**" + (f" · {n['issued']}" if n.get("issued") else ""),
             f"{tr('nbri_districts', lang)}: **{names}**"]
    if district:
        mine = district_name(district, lang)
        lines.append(f"**{tr('nbri_your_district', lang)} ({mine}).**"
                     if district in (n.get("districts") or []) else f"{tr('nbri_not_your_district', lang)} ({mine}).")
    if b and district:
        lvl = nbro_level(district, ds, b) if ds else 0
        key = {3: "level_red", 2: "level_amber", 1: "level_yellow"}.get(lvl)
        if ds:
            from core.localize import place_name
            lines.append(f"📍 {place_name(ds, lang)}: **{tr(key, lang) if key else tr('nbro_none', lang)}**")
        icons = {3: "🔴", 2: "🟠", 1: "🟡"}
        for row in sorted(b.get("levels", []), key=lambda r: -int(r.get("level", 0))):
            if row.get("district", "").lower() == district.lower() and row.get("ds"):
                lines.append(f"{icons.get(int(row['level']), '')} {tr({3: 'level_red', 2: 'level_amber', 1: 'level_yellow'}[int(row['level'])], lang)}: "
                             + ", ".join(row["ds"]))
    elif state == "reading":
        lines.append(f"_⏳ {tr('nbri_reading', lang)}_")
    lines.append(link)
    st.warning("  \n".join(lines))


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
        f"<div style='position:relative;height:22px;background:#E3EBE6;border-radius:11px'>"
        f"<div style='width:{pct:.1f}%;height:100%;background:{colour};border-radius:11px'></div>{marks}</div>"
        f"<div style='font-size:.75rem;color:#5B6B63;margin:.35rem 0 .8rem'>NBRI: L1 75 mm · L2 100 mm · L3 150 mm</div>",
        unsafe_allow_html=True)


def emergency_card(lat: float | None, lng: float | None, lang: str) -> None:
    from core.emergency import EMERGENCY_NUMBERS, hospitals_link
    calls = " ".join(
        f"<a href='tel:{n['number']}' style='display:inline-block;margin:.2rem .4rem .2rem 0;padding:.45rem .8rem;"
        f"border-radius:10px;background:#1D4B36;color:#fff;text-decoration:none;font-weight:700'>"
        f"📞 {n['number']} · {html.escape(tr('em_' + n['number'], lang))}</a>" for n in EMERGENCY_NUMBERS)
    hosp = (f"<div style='margin-top:.4rem'><a href='{hospitals_link(lat, lng)}' target='_blank'>"
            f"{html.escape(tr('nearest_hospital', lang))}</a></div>") if lat is not None and lng is not None else ""
    st.markdown(f"<div style='background:#fff;border:1px solid #D7E0DA;border-radius:12px;padding:.8rem 1rem'>"
                f"<div style='font-weight:700;margin-bottom:.3rem'>🆘 {html.escape(tr('emergency', lang))}</div>"
                f"{calls}{hosp}</div>", unsafe_allow_html=True)


HAZARD_COLOURS = {"completely_blocked": "#D32F2F", "one_lane_blocked": "#E68A00",
                  "passable_with_caution": "#C9A200"}


def hazard_card(h: dict, lang: str) -> None:
    from core.hazards import maps_link
    from core.localize import place_of, translate_text
    cleared = h.get("status") == "cleared"
    colour = "#2E7D32" if cleared else HAZARD_COLOURS.get(h.get("blockage"), "#777")
    kind = tr(f"ht_{h.get('hazard_type') or 'other'}", lang)
    road = translate_text(h.get("road"), lang)["text"] if h.get("road") else ""
    road = f" · {html.escape(road)}" if road else ""
    dist = f" · {h['distance_km']} {html.escape(tr('km_away', lang))}" if h.get("distance_km") is not None else ""
    state = tr("hz_cleared", lang) if cleared else (
        f"{tr('blk_' + str(h.get('blockage')), lang)} · {tr('hz_' + h.get('status', 'verified'), lang)}")
    note = ""
    if h.get("gn_note"):
        t = translate_text(h["gn_note"], lang)
        extra = f" <span style='font-size:.75rem'>({html.escape(tr('machine_translated_short', lang))})</span>" if t["translated"] else ""
        note = f"<div style='color:#6B6257'>💬 {html.escape(t['text'])}{extra}</div>"
    st.markdown(
        f"<div style='border-left:6px solid {colour};background:#fff;border-radius:10px;padding:.6rem .9rem;margin:.4rem 0'>"
        f"<div style='font-weight:700'>{'✅' if cleared else '🚧'} {html.escape(kind)}{road}</div>"
        f"<div style='color:{colour};font-weight:600'>{html.escape(state)}{dist}</div>"
        f"<div style='color:#6B6257;font-size:.85rem'>{html.escape(place_of(h, lang))} · "
        f"{ui.nice_time(h.get('updated_at'))}</div>{note}"
        f"<a href='{maps_link(h)}' target='_blank'>🗺️ {html.escape(tr('open_maps', lang))}</a></div>",
        unsafe_allow_html=True)


# ---------- step-by-step progress box ----------

class ProgressBox:
    """A box that ticks off each step while a report is checked (st.status).

        with ProgressBox(lang, "progress_title") as box:
            box.done("pstep_received")
            analyze_report(..., progress=box.pipeline_step)
    """

    STEP_KEYS = {"1/5": "pstep_1", "2/5": "pstep_2", "3/5": "pstep_3", "4/5": "pstep_4", "5/5": "pstep_5"}

    def __init__(self, lang: str, title_key: str):
        self.lang = lang
        self.title_key = title_key
        self.current = None

    def __enter__(self):
        self.status = st.status(tr(self.title_key, self.lang), expanded=True)
        self.status.__enter__()
        self.slot = None
        return self

    def _finish_current(self):
        if self.current is not None:
            self.slot.markdown(f"{tr(self.current, self.lang)}")
            self.current = None

    def start(self, key: str):
        """Show a step as running (⏳); the previous step turns ✅."""
        self._finish_current()
        self.slot = st.empty()
        self.slot.markdown(f"{tr(key, self.lang)}…")
        self.current = key

    def done(self, key: str):
        self._finish_current()
        st.markdown(f"{tr(key, self.lang)}")

    def pipeline_step(self, message: str):
        key = self.STEP_KEYS.get(message.split(" ", 1)[0])
        if key:
            self.start(key)

    def finish(self, label: str):
        self._finish_current()
        self.status.update(label=f"{tr('pstep_done', self.lang)}: {label}", state="complete", expanded=False)

    def fail(self):
        if self.current is not None:
            self.slot.markdown(f"{tr(self.current, self.lang)}")
            self.current = None
        self.status.update(label=tr("pstep_failed", self.lang), state="error", expanded=True)

    def __exit__(self, *exc):
        return self.status.__exit__(*exc)


# ---------- assistant chat ----------

@st.fragment
def chat_panel(role: str, context: dict, lang: str, key: str, height: int = 300) -> None:
    """The GeoCrack assistant: suggested questions + a box to type in. role = "resident" or "officer"."""
    from core.assistant import OFFICER_QUESTIONS, RESIDENT_QUESTIONS, ask

    ss = st.session_state
    hist_key = f"chat_{key}"
    history = ss.setdefault(hist_key, [])
    questions = OFFICER_QUESTIONS if role == "officer" else RESIDENT_QUESTIONS

    box = st.container(height=height, border=False)
    with box:
        if not history:
            with st.chat_message("assistant", avatar=LOGO_URI):
                st.markdown(tr("chat_welcome_gn" if role == "officer" else "chat_welcome", lang))
                st.caption(tr("assistant_hint", lang))
        for h in history:
            with st.chat_message("user" if h["role"] == "user" else "assistant",
                                 avatar="🙋" if h["role"] == "user" else LOGO_URI):
                st.markdown(h["text"])

    def _picked():
        ss[f"{key}_pending"] = ss.get(f"{key}_pick")
        ss[f"{key}_pick"] = None          # allowed inside a callback: clears the chip

    main = {"officer": ("G1", "G2", "G4"), "resident": ("R1", "R3", "R5")}[role]
    st.pills(tr("assistant_title", lang), [tr(f"q_{k}", lang) for k, q in questions if k in main],
             key=f"{key}_pick", label_visibility="collapsed", on_change=_picked)
    with st.form(f"{key}_form", clear_on_submit=True, border=False):
        c1, c2 = st.columns([5, 1], vertical_alignment="bottom")
        typed = c1.text_input(tr("ask_placeholder", lang), key=f"{key}_input", label_visibility="collapsed",
                              placeholder=tr("ask_placeholder", lang))
        sent = c2.form_submit_button("➤", width="stretch")
    question = (typed.strip() if sent and typed.strip() else None) or ss.pop(f"{key}_pending", None)
    if question:
        with box:
            with st.chat_message("user", avatar="🙋"):
                st.markdown(question)
            with st.chat_message("assistant", avatar=LOGO_URI):
                with st.spinner(tr("thinking", lang)):
                    answer = ask(role, question, lang, context, history)
                st.markdown(answer)
        history += [{"role": "user", "text": question}, {"role": "model", "text": answer}]
    if history and st.button(tr("clear_chat", lang), key=f"{key}_clear"):
        ss[hist_key] = []
        st.rerun()


def _logo_uri() -> str:
    import base64
    return "data:image/svg+xml;base64," + base64.b64encode(ui.LOGO_SVG.encode()).decode()


LOGO_URI = _logo_uri()

FAB_CSS = """
<style>
.st-key-chat_fab {position: fixed; right: 1.5rem; bottom: 1.5rem; z-index: 999990; width: auto !important;}
.st-key-chat_fab button {width: 62px; height: 62px; min-height: 62px; padding: 0 !important;
  background: #1D4B36 url('LOGO') center / 40px 40px no-repeat !important; border: 3px solid #fff !important; border-radius: 50% !important; box-shadow: 0 8px 22px rgba(15,42,30,.28) !important; display: flex; align-items: center; justify-content: center;}
.st-key-chat_fab button > div, .st-key-chat_fab button p, .st-key-chat_fab button [data-testid="stIconMaterial"],
.st-key-chat_fab button svg {display: none !important;}
.st-key-chat_hint {position: fixed; right: 1.5rem; bottom: 6.4rem; z-index: 999989; width: 250px !important;
  background: #fff; border: 1px solid #D7E0DA; border-radius: 12px 12px 2px 12px; padding: .7rem 2rem .7rem .9rem; box-shadow: 0 6px 18px rgba(15,42,30,.12);}
.st-key-chat_hint p {margin: 0; font-size: .92rem; color: #2B2620;}
.st-key-chat_hint [data-testid="stElementContainer"]:has(.stButton) {position: absolute; top: .3rem; right: .3rem;
  width: auto !important; margin: 0;}
.st-key-chat_hint .stButton button {border: none !important; background: transparent !important; min-height: 0;
  padding: .1rem .35rem !important; color: #6B6257;}
div[data-testid="stPopoverBody"]:has(.st-key-chat_body) {width: min(400px, 92vw) !important; padding: 0 !important;
  overflow: hidden !important; max-height: none !important; border-radius: 14px !important;}
.st-key-chat_head {background: #163A2A; padding: .75rem 1rem .95rem; display: flex;
  flex-direction: row !important; align-items: center; gap: .7rem;}
.st-key-chat_head p {color: #fff !important; margin: 0; line-height: 1.25;}
.st-key-chat_head > div {width: auto !important; flex: 0 0 auto !important;}
.st-key-chat_head > div:last-child {flex: 1 1 auto !important;}
.st-key-chat_body .stButton button {font-size: .75rem; padding: .1rem .6rem; min-height: 0;}
.st-key-chat_body {padding: 0 .8rem .7rem; gap: .4rem;}
.st-key-chat_body [data-testid="stPills"] button {font-size: .78rem; padding: .1rem .55rem; min-height: 0;}
.st-key-chat_body [data-testid="stForm"] {padding: 0; border: none;}
.st-key-chat_body [data-testid="stChatMessage"] {padding: .35rem .2rem; gap: .5rem;}
.st-key-chat_body [data-testid="stChatMessage"] p {font-size: .92rem;}
</style>
"""


def chat_fab(role: str, context: dict, lang: str) -> None:
    """A round GeoCrack button fixed at the bottom right. A small greeting bubble shows once
    (close it with ✕); tapping the button opens the chat window. It never opens by itself."""
    ss = st.session_state
    st.markdown(FAB_CSS.replace("LOGO", LOGO_URI), unsafe_allow_html=True)
    title = tr("assistant_gn_title" if role == "officer" else "assistant_title", lang)
    if not ss.get("chat_hint_closed"):
        with st.container(key="chat_hint"):
            st.markdown(f"{tr('chat_hint', lang)}")
            if st.button("✕", key="chat_hint_x"):
                ss["chat_hint_closed"] = True
                st.rerun()
    with st.container(key="chat_fab"):
        with st.popover(" ", help=title):
            with st.container(key="chat_head"):
                st.markdown(f"<img src='{LOGO_URI}' width='34'>", unsafe_allow_html=True)
                st.markdown(f"**{title}**  \n<span style='font-size:.78rem;opacity:.85'>{tr('chat_online', lang)}</span>",
                            unsafe_allow_html=True)
            with st.container(key="chat_body"):
                chat_panel(role, context, lang, key=f"{role}_chat", height=320)


def rain_source(src: str | None, lang: str) -> str:
    src = (src or "").lower()
    if "unavailable" in src or "not reachable" in src:
        return tr("rain_src_unavailable", lang)
    if "ditwah" in src:
        return tr("rain_src_ditwah", lang)
    return tr("rain_src_live", lang)


def signs_text(signs: list, lang: str) -> str:
    return ", ".join(f"{tr('sg_' + s.get('type', ''), lang)} ({tr('sev_' + s.get('severity', ''), lang)})" for s in signs)
