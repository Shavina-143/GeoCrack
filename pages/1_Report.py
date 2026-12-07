"""pages/1_Report.py — resident reports a crack (owner: Imara). Opened through app.py."""

import inspect
import traceback
from datetime import datetime
from pathlib import Path

import streamlit as st

from core.ui import tr, tr_or, level_box, message_box, brand_header, step, nice_time
from core.spots import SPOTS
from core.pipeline import analyze_report
from core.storage import save_photo, save_report, load_reports, last_photo_for_spot, update_report

try:
    from core.views import resident_view
except ImportError:
    resident_view = None
try:
    from core.followups import follow_up_prompt
except ImportError:
    follow_up_prompt = None
try:
    from core.news import get_landslide_news
except ImportError:
    get_landslide_news = None

lang = st.session_state["lang"]


def place_label(spot_id: str) -> str:
    """Spot name in the reader's language if i18n.py has place_<spot_id>, else the name in spots.py."""
    return tr_or(f"place_{spot_id}", lang, SPOTS.get(spot_id, {}).get("place", spot_id))


# ---------- news banner (only if Haritha's news.py exists) ----------

@st.cache_data(ttl=3600, show_spinner=False)
def _news(district: str):
    try:
        return get_landslide_news(district) or []
    except Exception:
        return []


def news_banner(district: str) -> None:
    if not get_landslide_news:
        return
    items = _news(district)
    if not items:
        return
    item = items[int(datetime.now().timestamp() // 20) % len(items)]
    link = f" — [source]({item['source_url']})" if item.get("source_url") else ""
    st.info(f"📰 **{item.get('title', '')}** · {item.get('date', '')}\n\n{item.get('summary', '')}{link}")


# ---------- pipeline + saving ----------

def run_pipeline(image_bytes, spot_id, spot, note, demo_mode) -> dict:
    kwargs = dict(language=lang, demo_mode=demo_mode, note=note or None, place=spot.get("place"))
    params = inspect.signature(analyze_report).parameters
    if not any(p.kind == p.VAR_KEYWORD for p in params.values()):
        kwargs = {k: v for k, v in kwargs.items() if k in params}  # only pass what it accepts
    return analyze_report(image_bytes, spot_id, spot["lat"], spot["lng"], **kwargs)


def store(report: dict, image_bytes: bytes, spot_id: str, spot: dict, note: str) -> dict:
    """Save the photo and report unless the pipeline already did.
    The photo is saved AFTER analyze_report so compare_crack sees the older photo."""
    for k, v in {"spot_id": spot_id, "place": spot.get("place"), "lat": spot["lat"], "lng": spot["lng"],
                 "language": lang, "taken_at": datetime.now().isoformat(timespec="seconds"),
                 "status": "new"}.items():
        report.setdefault(k, v)
    if note:  # views.py expects {"text", "language"}
        report.setdefault("note", {"text": note, "language": lang})

    saved_ids = {r.get("id") for r in load_reports()}
    added_photo = False
    if not report.get("photo_path") or not Path(report["photo_path"]).exists():
        report["photo_path"] = save_photo(image_bytes, spot_id)
        added_photo = True
    if report.get("id") in saved_ids:
        if added_photo:
            update_report(report["id"], photo_path=report["photo_path"])
    else:
        save_report(report)
    return report


# ---------- page ----------

_, page, _ = st.columns([1, 6, 1])
with page:
    brand_header(tr("app_subtitle", lang))

    step(tr("step_place", lang))
    spot_id = st.selectbox(tr("choose_spot", lang), list(SPOTS.keys()),
                           format_func=place_label, label_visibility="collapsed")
    spot = SPOTS[spot_id]
    news_banner(spot.get("place", "").split("–")[0].strip() or "Badulla")

    # Feature 1: ask for an updated photo
    if follow_up_prompt:
        try:
            fp = follow_up_prompt(spot_id, load_reports())
        except Exception:
            fp = None
        if fp:
            key = fp.get("message_key", "followup_needed")
            msg = tr(key, lang)
            st.warning(f"⏰ {fp.get('text_en') if msg == key else msg}")

    step(tr("step_photo", lang))
    prev = last_photo_for_spot(spot_id)
    if prev:
        c1, c2 = st.columns([1, 2])
        c1.image(prev[0], caption=f"{tr('previous_photo', lang)} · {nice_time(prev[1])}")
        c2.info(f"📐 {tr('same_angle_hint', lang)}")

    cam_tab, up_tab = st.tabs([f"📷 {tr('take_photo', lang)}", f"🖼️ {tr('upload_photo', lang)}"])
    with cam_tab:
        camera = st.camera_input(tr("take_photo", lang), label_visibility="collapsed")
    with up_tab:
        upload = st.file_uploader(tr("upload_photo", lang), type=["jpg", "jpeg", "png", "webp"],
                                  label_visibility="collapsed")
        if upload:
            st.image(upload, width=320)

    step(tr("step_note", lang))
    note = st.text_area(tr("describe_note", lang), height=90).strip()

    demo_mode = st.sidebar.toggle(tr("demo_mode", lang), key="demo_mode")

    if st.button(f"🔍 {tr('check_button', lang)}", type="primary", width="stretch"):
        photo = camera or upload
        if not photo:
            st.error(tr("need_photo", lang))
        else:
            image_bytes = photo.getvalue()
            with st.spinner(tr("checking", lang)):
                try:
                    report = run_pipeline(image_bytes, spot_id, spot, note, demo_mode)
                    st.session_state["result"] = store(report, image_bytes, spot_id, spot, note)
                except Exception:
                    st.session_state.pop("result", None)
                    st.error(tr("error_check", lang))
                    with st.expander(tr("details", lang)):
                        st.code(traceback.format_exc())

    # ---------- result ----------
    report = st.session_state.get("result")
    if report and report.get("spot_id") == spot_id:
        st.divider()
        level = (report.get("level") or "amber").lower()
        level_box(level, lang, place_label(spot_id))

        rv = {}
        if resident_view:  # Haritha's views.py: fixed message + reasons in the resident's language
            try:
                rv = resident_view(report, lang) or {}
            except Exception:
                rv = {}
        message = rv.get("message") or report.get("resident_message")
        reasons = rv.get("reasons") or report.get("reasons") or []
        if message:
            st.markdown(f"#### {tr('your_message', lang)}")
            message_box(message, level)

        left, right = st.columns([3, 2])
        with left:
            if reasons:
                st.markdown(f"#### {tr('reasons', lang)}")
                for reason in reasons:
                    st.markdown(f"- {reason}")
        with right:
            rain = report.get("rain") or {}
            if rain:
                st.metric(f"🌧️ {tr('rain_24h', lang)}", f"{rain.get('rain_24h', 0):.0f} mm")
                st.metric(f"🌧️ {tr('rain_72h', lang)}", f"{rain.get('rain_72h', 0):.0f} mm")
                if rain.get("source"):
                    st.caption(rain["source"])
