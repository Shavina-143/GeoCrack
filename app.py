"""app.py — GeoCrack entry point. Run: py -m streamlit run app.py

1. Returning resident on this browser -> straight to the Report page (stays signed in)
2. Language screen (සිංහල · தமிழ் · English); language buttons stay at the top of every page
3. "Who are you?" — resident or GN officer
4. Residents sign up once (name, NIC, phone, home GN). Officers type a name, pick their GN
   division, and a PIN if OFFICER_PIN is in .env.
5. Residents see Report + Map + Road alerts. Officers see the dashboard + Map + Road alerts.
"""

import streamlit as st
from dotenv import load_dotenv

load_dotenv()
st.set_page_config(page_title="GeoCrack", page_icon="⛰️", layout="wide",
                   initial_sidebar_state="auto")

from core.ui import apply_style, language_screen, role_screen, sidebar_account, tr  # noqa: E402
from core.ui_extra import (  # noqa: E402
    check_saved_login, forget_login, save_login, signup_screen, top_bar,
)

apply_style()
ss = st.session_state

# --- stay signed in: look for a login saved in this browser (once per visit) ---
if ss.pop("_save_token", None) and ss.get("user"):
    save_login(ss["user"]["token"])
if ss.pop("_forget_login", False):
    forget_login()
    ss["_login_checked"] = True
if not ss.get("_login_checked") and not ss.get("user"):
    token = check_saved_login()          # None = browser hasn't answered yet
    if token is not None:
        ss["_login_checked"] = True
        if token:
            from core.users import user_by_token
            user = user_by_token(token)
            if user:
                ss.update(user=user, role="resident")
                ss.setdefault("lang", user.get("language", "si"))

if "lang" not in ss:
    pg = st.navigation([st.Page(language_screen, title="GeoCrack", url_path="start")], position="hidden")
elif "role" not in ss:
    top_bar()
    pg = st.navigation([st.Page(role_screen, title="GeoCrack", url_path="who")], position="hidden")
elif ss["role"] == "resident" and not ss.get("user"):
    top_bar()
    pg = st.navigation([st.Page(signup_screen, title="GeoCrack", url_path="signup")], position="hidden")
else:
    lang = ss["lang"]
    report = st.Page("pages/1_Report.py", title=tr("go_report", lang), icon="📷",
                     url_path="report", default=ss["role"] == "resident")
    roads = st.Page("pages/3_Roads.py", title=tr("road_alerts", lang), icon="🚧", url_path="roads")
    landslide_map = st.Page("pages/4_Map.py", title=tr("map_page", lang), icon="🗺️", url_path="map")
    if ss["role"] == "officer":
        officer = st.Page("pages/2_Officer.py", title=tr("go_officer", lang), icon="🛡️",
                          url_path="officer", default=True)
        pg = st.navigation([officer, landslide_map, roads], position="top")  # officers don't report from here
    else:
        pg = st.navigation([report, landslide_map, roads], position="top")  # residents never see the officer page
    top_bar()
    sidebar_account()

pg.run()
