"""pages/1_Report.py — a resident reports a warning sign or a blocked road. Opened through app.py.

Where: the phone's location (GN division found from Survey Department boundaries), or a demo place.
Two kinds of report:
    ⛰️ warning sign near a home -> analyze_report -> level, message, rain bar, NBRI level, emergency card
    🚧 road blocked/damaged     -> hazards.report_hazard -> GN queue (public only after the GN checks it)
"""

import traceback
from datetime import datetime
from pathlib import Path

import streamlit as st

from core.ui import tr, tr_or, level_box, level_dot, message_box, brand_header, step, nice_time
from core.ui_extra import rain_source, signs_text, ProgressBox, chat_fab, emergency_card, get_location, hazard_card, nbri_notice_banner, rain_bar
from core.spots import SPOTS
from core.pipeline import analyze_report
from core.storage import save_photo, save_report, load_reports, last_photo_for_spot, update_report
from core.views import resident_view
from core.followups import follow_up_prompt

import os

# Gemini web-news search uses a lot of the free quota, and the official NBRI box already
# names the warned areas. Turn it on with BIMSANNA_NEWS=1 in .env if you have quota to spare.
get_landslide_news = None
if os.getenv("BIMSANNA_NEWS") == "1":
    try:
        from core.news import get_landslide_news
    except ImportError:
        get_landslide_news = None

ss = st.session_state
lang = ss["lang"]
user = ss.get("user") or {}
demo_mode = ss.get("demo_mode", False)


def place_label(spot_id: str) -> str:
    """A demo spot's name in the reader's language (official Sinhala/Tamil names where known)."""
    s = SPOTS.get(spot_id, {})
    return place_of({"gn": s.get("gn_division"), "ds": s.get("ds"), "spot_id": spot_id,
                     "lat": s.get("lat"), "lng": s.get("lng")}, lang)


# ---------- news (Gemini + Google Search, cached 3 h in news.py) ----------

@st.cache_data(ttl=3600, show_spinner=False)
def _news(district: str, language: str):
    try:
        return get_landslide_news(district, language) or []
    except Exception:
        return []


def news_banner(district: str, ds: str = "") -> None:
    """Official first: the newest NBRI warning (districts + link). Then web news, if Gemini found any."""
    nbri_notice_banner(lang, district, ds)
    if not get_landslide_news:
        return
    items = [i for i in _news(district, lang) if i.get("ai_written")]   # skip the fixed fallback text
    if items:
        with st.expander(f"{tr('more_news', lang)}"):
            for item in items:
                link = f" — [source ↗]({item['source_url']})" if item.get("source_url") else ""
                st.markdown(f"**{item.get('title', '')}** · {item.get('date', '')}  \n{item.get('summary', '')}{link}")


# ---------- other people's words and place names, in the reader's language ----------

from core.localize import district_name, place_name, place_of, translate_text  # noqa: E402


def said(text: str) -> str:
    """A note someone else wrote, translated if needed (marked, with the original)."""
    t = translate_text(text, lang)
    if not t["translated"]:
        return t["text"]
    return f"{t['text']} _({tr('machine_translated_short', lang)} · {tr('original_text', lang)}: {t['original']})_"


# ---------- where ----------

def where_is_it() -> dict:
    """Returns {"lat", "lng", "spot_id", "place", "gn": find_gn(...)}."""
    from core.geo import find_gn, spot_id_for

    c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
    if c1.button(f"{tr('use_location', lang)}", width="stretch"):
        ss["_want_loc"] = True
        ss.pop("loc", None)
        ss.pop("_loc_failed", None)
    loc = get_location()
    if ss.get("_want_loc") and not loc:
        c2.caption(f"{tr('location_wait', lang)}")
    if ss.get("_loc_failed"):
        c2.caption(f"{tr('location_failed', lang)}")

    options = (["__my_location__"] if loc else []) + list(SPOTS.keys())
    choice = st.selectbox(tr("or_pick_place", lang), options,
                          format_func=lambda k: f"{tr('my_location', lang)}" if k == "__my_location__"
                          else place_label(k))
    if choice == "__my_location__":
        lat, lng = loc
        gn = find_gn(lat, lng)
        spot_id = spot_id_for(lat, lng, load_reports(), gn.get("gn_code", ""))
        place = f"{gn.get('gn', '')}, {gn.get('ds', '')}".strip(", ")
    else:
        spot = SPOTS[choice]
        lat, lng, spot_id, place = spot["lat"], spot["lng"], choice, spot["place"]   # stored in English
        gn = find_gn(lat, lng)
    gn_line = " · ".join(x for x in [place_name(gn.get("gn"), lang, gn.get(f"gn_{lang}")),
                                     place_name(gn.get("ds"), lang, gn.get(f"ds_{lang}")),
                                     district_name(gn.get("district", ""), lang, gn)] if x)
    st.caption(f"{tr('sent_to_gn', lang)}: **{gn_line}**")
    return {"lat": lat, "lng": lng, "spot_id": spot_id, "place": place, "gn": gn}


def nbro_badge(gn: dict) -> None:
    try:
        from core.nbro_feed import load_bulletin, nbro_level
        b = load_bulletin()
        level = nbro_level(gn.get("district", ""), gn.get("ds", ""), b)
    except Exception:
        return
    if not b:
        return
    if level:
        key = {3: "level_red", 2: "level_amber", 1: "level_yellow"}[level]
        st.warning(f"{tr('nbro_level_here', lang)}: **{tr(key, lang)}** · {b.get('message_id', '')}")
    else:
        st.caption(f"{tr('nbro_none', lang)}")


# ---------- photo + note ----------

def photo_input(key: str):
    cam_tab, up_tab = st.tabs([f"{tr('take_photo', lang)}", f"{tr('upload_photo', lang)}"])
    with cam_tab:
        camera = st.camera_input(tr("take_photo", lang), label_visibility="collapsed", key=f"cam_{key}")
    with up_tab:
        upload = st.file_uploader(tr("upload_photo", lang), type=["jpg", "jpeg", "png", "webp"],
                                  label_visibility="collapsed", key=f"up_{key}")
        if upload:
            st.image(upload, width=320)
    photo = camera or upload
    if not photo:
        return None, None
    mime = getattr(photo, "type", None) or "image/jpeg"
    return photo.getvalue(), mime


def note_input(key: str) -> tuple[str, bytes | None]:
    note = st.text_area(tr("describe_note", lang), height=80, key=f"note_{key}").strip()
    audio = None
    if hasattr(st, "audio_input"):
        rec = st.audio_input(f"{tr('voice_note', lang)}", key=f"voice_{key}")
        audio = rec.getvalue() if rec else None
    return note, audio


def voice_to_text(audio: bytes | None, box=None) -> str:
    if not audio:
        return ""
    if box:
        box.start("pstep_voice")
    try:
        from core.ai import transcribe_note
        heard = transcribe_note(audio, "audio/wav")
        text = (heard.get("text") or "").strip()
        if text:
            st.caption(f"{tr('voice_heard', lang)}: “{text}”")
        return text
    except Exception:
        return ""


# ---------- saving ----------

def store(report: dict, image_bytes: bytes, where: dict) -> dict:
    """Photo saved AFTER analyze_report, so compare_crack saw the older photo, not this one."""
    report.setdefault("taken_at", datetime.now().isoformat(timespec="seconds"))
    if not report.get("photo_path") or not Path(report["photo_path"]).exists():
        report["photo_path"] = save_photo(image_bytes, where["spot_id"])
    if report.get("id") in {r.get("id") for r in load_reports()}:
        update_report(report["id"], photo_path=report["photo_path"])
    else:
        save_report(report)
    return report


# ---------- result ----------

def show_result(report: dict) -> None:
    st.divider()
    level = (report.get("level") or "amber").lower()
    level_box(level, lang, place_of(report, lang))
    rv = {}
    try:
        rv = resident_view(report, lang) or {}
    except Exception:
        pass
    message = rv.get("message") or report.get("resident_message")
    if message:
        st.markdown(f"#### {tr('your_message', lang)}")
        message_box(message, level)

    left, right = st.columns([3, 2])
    with left:
        reasons = rv.get("reasons") or report.get("reasons") or []
        if reasons:
            st.markdown(f"#### {tr('reasons', lang)}")
            for reason in reasons:
                st.markdown(f"- {reason}")
        signs = (report.get("signs") or {}).get("signs") or []
        if signs:
            st.caption(f"{tr('ai_saw', lang)}: " + signs_text(signs, lang))
    with right:
        rain = report.get("rain") or {}
        rain_bar(rain.get("rain_24h", 0), lang)
        st.caption(f"72 h: {rain.get('rain_72h', 0):.0f} mm · {rain_source(rain.get('source'), lang)}")
        nb = (report.get("nbro") or {}).get("level") or 0
        if nb:
            key = {3: "level_red", 2: "level_amber", 1: "level_yellow"}[nb]
            st.caption(f"{tr('nbro_level_here', lang)}: {tr(key, lang)}")

    if report.get("gn_alert_id"):
        st.error(f"{tr('gn_alerted', lang)}")
    if level == "red":
        st.error(f"{tr('red_no_photo', lang)}")
    elif report.get("follow_up_due_at"):
        st.info(f"{tr('next_photo_safe', lang)}: **{nice_time(report['follow_up_due_at'])}**")
    if level in ("red", "amber"):
        emergency_card(report.get("lat"), report.get("lng"), lang)


# ---------- page ----------

_, page, _ = st.columns([1, 6, 1])
with page:
    greeting = f"{tr('hello', lang)}, {user['name']}" if user.get("name") else tr("app_subtitle", lang)
    brand_header(greeting)

    step(tr("step_where", lang))
    where = where_is_it()
    news_banner(where["gn"].get("district") or "Badulla", where["gn"].get("ds", ""))

    sign_tab, road_tab = st.tabs([f"{tr('mode_sign', lang)}", f"{tr('mode_road', lang)}"])

    # ===== warning sign near a home =====
    with sign_tab:
        fp = None
        try:
            fp = follow_up_prompt(where["spot_id"], load_reports())
        except Exception:
            pass
        step(tr("step_photo2", lang))
        if fp:  # only when a follow-up photo is actually due (never for Level 3)
            st.warning(f"{tr('followup_needed', lang)}")
            prev = last_photo_for_spot(where["spot_id"])
            if prev:
                c1, c2 = st.columns([1, 2])
                c1.image(prev[0], caption=f"{tr('previous_photo', lang)} · {nice_time(prev[1])}")
                c2.info(f"{tr('same_angle_hint', lang)}")
        image_bytes, mime = photo_input("sign")

        step(tr("step_note", lang))
        note, audio = note_input("sign")

        if st.button(f"{tr('check_button', lang)}", type="primary", width="stretch", key="check_sign"):
            if not image_bytes:
                st.error(tr("need_photo", lang))
            else:
                with ProgressBox(lang, "progress_title") as box:
                    try:
                        box.done("pstep_received")
                        spoken = voice_to_text(audio, box)
                        full_note = " ".join(x for x in [note, spoken] if x)
                        report = analyze_report(
                            image_bytes, where["spot_id"], where["lat"], where["lng"], lang, demo_mode,
                            place=where["place"], mime_type=mime, note=full_note or None,
                            user=user or None, gn=where["gn"], progress=box.pipeline_step)
                        ss["result"] = store(report, image_bytes, where)
                        box.done("pstep_saved")
                        box.finish(tr("level_" + str(report.get("level")), lang))
                    except Exception:
                        box.fail()
                        ss.pop("result", None)
                        st.error(tr("error_check", lang))
                        with st.expander(tr("details", lang)):
                            st.code(traceback.format_exc())

        with st.expander(f"{tr('no_data_title', lang)}"):
            from urllib.parse import quote
            body = (f"BimSanna: {tr('sms_body', lang)} {where['place']} "
                    f"({where['lat']:.5f}, {where['lng']:.5f}). {note}").strip()
            st.markdown(f"{tr('no_data_help', lang)}\n\n"
                        f"<a href='sms:?body={quote(body)}' style='display:inline-block;margin:.2rem .4rem .2rem 0;padding:.45rem .8rem;"
                        f"border-radius:10px;background:#1D4B36;color:#fff;text-decoration:none;font-weight:700'>✉️ {tr('send_sms', lang)}</a>"
                        f"<a href='tel:117' style='display:inline-block;margin:.2rem 0;padding:.45rem .8rem;border-radius:10px;"
                        f"background:#1D4B36;color:#fff;text-decoration:none;font-weight:700'>📞 117</a>",
                        unsafe_allow_html=True)

        result = ss.get("result")
        if result and result.get("spot_id") == where["spot_id"]:
            show_result(result)

    # ===== road blocked or damaged =====
    with road_tab:
        road_photo, road_mime = photo_input("road")
        road_name = st.text_input(tr("road_name", lang), key="road_name")
        road_note, road_audio = note_input("road")
        if st.button(f"{tr('send_road', lang)}", type="primary", width="stretch", key="send_road"):
            if not road_photo:
                st.error(tr("need_photo", lang))
            else:
                with ProgressBox(lang, "progress_road") as box:
                    try:
                        from core.hazards import report_hazard
                        box.done("pstep_received")
                        spoken = voice_to_text(road_audio, box)
                        path = save_photo(road_photo, "road")
                        box.start("pstep_road")
                        h = report_hazard(road_photo, where["lat"], where["lng"], user=user or None,
                                          note=" ".join(x for x in [road_note, spoken] if x) or None,
                                          mime_type=road_mime, photo_path=path, road=road_name.strip())
                        box.done("pstep_saved")
                        box.finish(tr("blk_" + str(h.get("blockage")), lang))
                        ss["road_result"] = h
                    except Exception:
                        box.fail()
                        st.error(tr("error_check", lang))
                        with st.expander(tr("details", lang)):
                            st.code(traceback.format_exc())
        h = ss.get("road_result")
        if h:
            st.success(f"{tr('road_sent', lang)}")
            st.caption(f"{tr('ai_saw', lang)}: {tr('ht_' + str(h.get('hazard_type') or 'other'), lang)} · "
                       f"{tr('blk_' + str(h.get('blockage')), lang)} · 🏛️ {h.get('gn', '')}")

    # ===== my reports: what the GN officer did =====
    if user.get("id"):
        from core.alerts import list_alerts
        mine = sorted([r for r in load_reports() if r.get("reported_by") == user["id"]],
                      key=lambda r: r.get("taken_at", ""), reverse=True)
        alerts = {a["id"]: a for a in list_alerts()}
        st.markdown(f"### {tr('my_reports', lang)}")
        if not mine:
            st.caption(tr("no_my_reports", lang))
        for r in mine[:5]:
            status = r.get("status", "new")
            lines = [f"{tr('rs_' + status, lang)}"]
            a = alerts.get(r.get("gn_alert_id"))
            if a and a.get("status") == "confirmed":
                lines.append(f"{tr('rs_alert_confirmed', lang)}")
                if a.get("safe_place"):
                    lines.append(f"{tr('rs_safe_place', lang)}: **{a['safe_place']}**")
            elif a and a.get("status") == "dismissed":
                lines.append(f"{tr('rs_alert_dismissed', lang)}" +
                             (f": {said(a['dismiss_reason'])}" if a.get("dismiss_reason") else ""))
            ret = r.get("return_allowed")
            if ret:
                lines.append(f"🏠 **{tr('rs_return_allowed', lang)}** ({ret.get('by', '')}, {nice_time(ret.get('at'))})")
                lines.append(f"💬 “{said(ret.get('note', ''))}”")
                lines.append(f"{tr('rs_return_watch', lang)}")
                try:
                    from core.nbro_feed import load_bulletin, is_valid, nbro_level
                    b = load_bulletin()
                    lvl = nbro_level(r.get("district", ""), r.get("ds", ""), b) if b and is_valid(b) else 0
                    if lvl >= 2:
                        lines.append(f"{tr('rs_nbri_still', lang)}: **{tr({3: 'level_red', 2: 'level_amber'}[lvl], lang)}** ({r.get('ds', '')})")
                except Exception:
                    pass
            elif r.get("level") == "red" and status in ("fixed", "closed", "visited", "monitoring"):
                lines.append(f"{tr('rs_no_return_yet', lang)}")
            with st.container(border=True):
                st.markdown(f"{level_dot(r.get('level', ''))} **{place_of(r, lang)}** · "
                            f"{tr('level_' + str(r.get('level')), lang)} · {nice_time(r.get('taken_at'))}  \n"
                            + "  \n".join(lines))

    # ===== checked road alerts near this place =====
    st.markdown(f"### {tr('traffic_ahead', lang)}")
    try:
        from core.hazards import hazards_near
        near = hazards_near(where["lat"], where["lng"], km=30)
    except Exception:
        near = []
    if not near:
        st.caption(tr("no_road_alerts", lang))
    for item in near[:5]:
        hazard_card(item, lang)

    # ===== the assistant (R1-R10): round chat button, bottom right =====
    chat_fab("resident", {"user": user or None, "lat": where["lat"], "lng": where["lng"], "gn": where["gn"]}, lang)
