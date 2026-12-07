"""app.py — BimSanna entry point (owner: Imara). Run: py -m streamlit run app.py

1. Language screen (සිංහල · தமிழ் · English)
2. "Who are you?" — resident or GN officer (officer types a name, and a PIN if OFFICER_PIN is in .env)
3. Residents see only the Report page. Officers see Alerts and reports + Report a crack.
"""

import streamlit as st
from dotenv import load_dotenv

load_dotenv()
st.set_page_config(page_title="BimSanna", page_icon="⛰️", layout="wide",
                   initial_sidebar_state="auto")

from core.ui import apply_style, language_screen, role_screen, sidebar_account, tr  # noqa: E402

apply_style()
ss = st.session_state

if "lang" not in ss:
    pg = st.navigation([st.Page(language_screen, title="BimSanna", url_path="start")], position="hidden")
elif "role" not in ss:
    pg = st.navigation([st.Page(role_screen, title="BimSanna", url_path="who")], position="hidden")
else:
    lang = ss["lang"]
    report = st.Page("pages/1_Report.py", title=tr("go_report", lang), icon="📷",
                     url_path="report", default=ss["role"] == "resident")
    if ss["role"] == "officer":
        officer = st.Page("pages/2_Officer.py", title=tr("go_officer", lang), icon="🛡️",
                          url_path="officer", default=True)
        pg = st.navigation([officer, report], position="top")
    else:
        pg = st.navigation([report], position="hidden")  # residents never see the officer page
    sidebar_account()

pg.run()
