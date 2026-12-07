"""pages/2_Officer.py — GN officer page (owner: Imara). Opened through app.py, officers only.

Top: counts → urgent Red alerts (Confirm / Dismiss) → messages sent.
Tabs: reports (Red first, newest first within each colour) · waiting for a new photo · map.
"""

import html
import io

import pandas as pd
import streamlit as st
from PIL import Image, ImageDraw

from core.ui import (
    tr, tr_or, level_dot, nice_time, brand_header, pill, LEVEL_COLOURS, LEVEL_ORDER, STATUSES,
)
from core.spots import SPOTS
from core.storage import load_reports, update_report, read_photo

try:
    from core.alerts import list_alerts, confirm_alert, dismiss_alert
except ImportError:
    list_alerts = confirm_alert = dismiss_alert = None
try:
    from core.followups import spots_needing_update
except ImportError:
    spots_needing_update = None
try:
    from core.views import officer_view, LANG_NAMES
except ImportError:
    officer_view, LANG_NAMES = None, {"en": "English", "si": "සිංහල", "ta": "தமிழ்"}
try:
    from core.views import reasons_for
except ImportError:
    reasons_for = None

lang = st.session_state["lang"]
officer = st.session_state.get("officer_name", "")
st.session_state.setdefault("sent_messages", {})  # alert_id -> {"place", "messages"}

reports = load_reports()
reports_by_id = {r.get("id"): r for r in reports}


# ---------- helpers ----------

def alert_id(a: dict) -> str:
    return a.get("id") or a.get("alert_id")


def message_line(m) -> str:
    if isinstance(m, dict):
        who = m.get("to") or m.get("recipient") or m.get("name") or ""
        text = m.get("text") or m.get("message") or m.get("body") or ""
        return f"**{who}** — {text}" if who else text
    return str(m)


def find_boxes(obj, out=None):
    """Every dict with a box_2d anywhere inside check_signs' output."""
    out = [] if out is None else out
    if isinstance(obj, dict):
        if isinstance(obj.get("box_2d"), (list, tuple)) and len(obj["box_2d"]) == 4:
            out.append(obj)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                find_boxes(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_boxes(v, out)
    return out


def photo_with_boxes(image_bytes: bytes, signs) -> bytes:
    """Draw Gemini's boxes. box_2d = [ymin, xmin, ymax, xmax] from 0 to 1000."""
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    w, h = img.size
    draw = ImageDraw.Draw(img)
    width = max(3, w // 200)
    for item in find_boxes(signs):
        ymin, xmin, ymax, xmax = [float(v) for v in item["box_2d"]]
        box = (xmin / 1000 * w, ymin / 1000 * h, xmax / 1000 * w, ymax / 1000 * h)
        draw.rectangle(box, outline="#ff1744", width=width)
        label = str(item.get("type") or item.get("sign_type") or item.get("label") or "")
        if label:
            draw.text((box[0] + width, max(0, box[1] - 14)), label, fill="#ff1744")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def previous_report(r: dict) -> dict | None:
    earlier = [x for x in reports
               if x.get("spot_id") == r.get("spot_id") and x.get("taken_at", "") < r.get("taken_at", "")
               and x.get("photo_path")]
    return max(earlier, key=lambda x: x.get("taken_at", "")) if earlier else None


def sorted_reports(rs: list[dict]) -> list[dict]:
    rs = sorted(rs, key=lambda r: r.get("taken_at", ""), reverse=True)  # newest first...
    return sorted(rs, key=lambda r: LEVEL_ORDER.get((r.get("level") or "").lower(), 3))  # ...within colour


def place_of(spot_id, fallback: str = "") -> str:
    """Spot name in the officer's language if i18n.py has place_<spot_id>, else the name in spots.py."""
    default = SPOTS.get(spot_id, {}).get("place", fallback or spot_id or "")
    return tr_or(f"place_{spot_id}", lang, default) if spot_id else default


def _save_status(rid: str) -> None:
    update_report(rid, status=st.session_state[f"status_{rid}"])


# ---------- header + counts ----------

brand_header(f"🛡️ {tr('officer_title', lang)} · {officer}")

open_alerts = []
if list_alerts:
    try:
        open_alerts = list_alerts(status="awaiting_gn")
    except Exception as e:
        st.error(f"alerts: {e}")

active = [r for r in reports if r.get("status", "new") != "closed"]
c = st.columns(4)
c[0].metric(f"🚨 {tr('count_alerts', lang)}", len(open_alerts))
c[1].metric(f"🔴 {tr('count_red', lang)}", sum(r.get("level") == "red" for r in active))
c[2].metric(f"🟠 {tr('count_amber', lang)}", sum(r.get("level") == "amber" for r in active))
c[3].metric(f"🟢 {tr('count_green', lang)}", sum(r.get("level") == "green" for r in active))


# ---------- 1. urgent GN alerts ----------

if list_alerts:
    st.markdown(f"### 🚨 {tr('urgent_alerts', lang)}")
    if not open_alerts:
        st.success(tr("no_alerts", lang))

    for a in open_alerts:
        aid = alert_id(a)
        rep = reports_by_id.get(a.get("report_id"), {})
        place = place_of(a.get("spot_id") or rep.get("spot_id"), a.get("place") or rep.get("place", ""))
        with st.container(key=f"alertbox_{aid}"):
            st.markdown(f"<div style='font-size:1.3rem;font-weight:700;color:{LEVEL_COLOURS['red']}'>"
                        f"🔴 {html.escape(place)}</div>"
                        f"<div style='color:#6B6257'>{nice_time(a.get('created_at') or rep.get('taken_at'))}"
                        f"</div>", unsafe_allow_html=True)
            alert_reasons = a.get("reasons") or rep.get("reasons") or []
            if rep and reasons_for:  # in the officer's language (translated once, then cached)
                try:
                    alert_reasons = reasons_for(rep, lang) or alert_reasons
                except Exception:
                    pass
            for reason in alert_reasons:
                st.markdown(f"- {reason}")

            b1, b2 = st.columns([1, 2])
            if b1.button(f"✅ {tr('confirm_alert', lang)}", key=f"confirm_{aid}", type="primary",
                         width="stretch"):
                sent = confirm_alert(aid, officer) or []
                st.session_state["sent_messages"][aid] = {"place": place, "messages": sent}
                st.rerun()
            with b2:
                reason = st.text_input(tr("dismiss_reason", lang), key=f"reason_{aid}")
                if st.button(f"✖ {tr('dismiss_alert', lang)}", key=f"dismiss_{aid}",
                             disabled=not reason.strip(), width="stretch"):
                    dismiss_alert(aid, officer, reason.strip())
                    st.toast(tr("alert_dismissed", lang))
                    st.rerun()

    # Messages sent (this session + anything the alerts module kept)
    sent_blocks = dict(st.session_state["sent_messages"])
    try:
        for a in list_alerts(status="confirmed"):
            msgs = a.get("messages") or a.get("resident_messages")
            if msgs and alert_id(a) not in sent_blocks:
                sent_blocks[alert_id(a)] = {"place": a.get("place") or place_of(a.get("spot_id")),
                                            "messages": msgs}
    except Exception:
        pass
    if sent_blocks:
        with st.expander(f"📨 {tr('messages_sent', lang)} ({len(sent_blocks)})"):
            for block in sent_blocks.values():
                st.markdown(f"**{block['place']}**")
                for m in block["messages"]:
                    st.markdown(f"- {message_line(m)}")

st.write("")

# ---------- tabs ----------

overdue = []
if spots_needing_update:
    try:
        overdue = spots_needing_update(reports) or []
    except Exception:
        overdue = []

tab_reports, tab_wait, tab_map = st.tabs([
    f"📋 {tr('all_reports', lang)} ({len(reports)})",
    f"⏰ {tr('waiting_for_photo', lang)} ({len(overdue)})",
    f"🗺️ {tr('map_title', lang)}",
])

# --- reports ---
with tab_reports:
    if not reports:
        st.info(tr("no_reports", lang))

    for r in sorted_reports(reports):
        rid = r.get("id")
        level = (r.get("level") or "").lower()
        with st.container(border=True):
            head, status_col, open_col = st.columns([6, 2, 1], vertical_alignment="center")
            reported_in = LANG_NAMES.get(r.get("language"), r.get("language", ""))
            head.markdown(
                f"<div style='font-size:1.15rem;font-weight:700'>{level_dot(level)} "
                f"{html.escape(place_of(r.get('spot_id'), r.get('place', '')))}</div>"
                f"<div style='color:#6B6257;font-size:.9rem'>{nice_time(r.get('taken_at'))} · "
                f"{html.escape(tr('reported_in', lang))}: {html.escape(reported_in)} · {html.escape(str(rid))}</div>",
                unsafe_allow_html=True,
            )
            status = r.get("status", "new")
            status_col.selectbox(
                tr("status", lang), STATUSES, index=STATUSES.index(status) if status in STATUSES else 0,
                format_func=lambda s: tr(f"status_{s}", lang), key=f"status_{rid}",
                on_change=_save_status, args=(rid,), label_visibility="collapsed",
            )
            is_open = open_col.toggle(tr("open_report", lang), key=f"open_{rid}",
                                      value=(level == "red" and status == "new"))
            if not is_open:
                continue

            # Everything in the GN's language (summary made once, then saved by views.py)
            view = None
            if officer_view:
                with st.spinner(tr("checking", lang)):
                    try:
                        view = officer_view(r, lang)
                    except Exception as e:
                        st.caption(f"officer_view: {e}")

            left, right = st.columns(2)
            photo = read_photo(r.get("photo_path"))
            if photo:
                try:
                    left.image(photo_with_boxes(photo, r.get("signs")),
                               caption=f"{tr('latest_photo', lang)} · {nice_time(r.get('taken_at'))}")
                except Exception:
                    left.image(photo)
            prev = previous_report(r)
            prev_photo = read_photo(prev.get("photo_path")) if prev else None
            if prev_photo:
                right.image(prev_photo,
                            caption=f"{tr('previous_photo', lang)} · {nice_time(prev.get('taken_at'))}")

            summary = (view or {}).get("summary") or {}
            if not isinstance(summary, dict):
                summary = {"text": summary}
            summary_text = summary.get("text") or r.get("officer_summary")
            if summary_text:
                badge = pill(tr("ai_written", lang), "green") if summary.get("machine_written") else ""
                st.markdown(f"**{html.escape(tr('summary', lang))}:** {html.escape(summary_text)} {badge}",
                            unsafe_allow_html=True)

            note = (view or {}).get("note")
            if note and note.get("text"):
                label = pill(tr("machine_translated", lang), "amber") if note.get("translated") else ""
                st.markdown(f"💬 {html.escape(note['text'])} {label}", unsafe_allow_html=True)
                if note.get("translated") and note.get("original"):
                    with st.expander(tr("show_original", lang)):
                        st.write(note["original"])
            elif r.get("note"):
                raw = r["note"]
                st.markdown(f"💬 {raw.get('text', '') if isinstance(raw, dict) else raw}")

            info_l, info_r = st.columns([3, 2])
            with info_l:
                reasons = (view or {}).get("reasons") or r.get("reasons") or []
                if reasons:
                    st.markdown(f"**{tr('reasons', lang)}:**")
                    for reason in reasons:
                        st.markdown(f"- {reason}")
            with info_r:
                rain = r.get("rain") or {}
                if rain:
                    st.metric(f"🌧️ {tr('rain_24h', lang)}", f"{rain.get('rain_24h', 0):.0f} mm")
                    st.metric(f"🌧️ {tr('rain_72h', lang)}", f"{rain.get('rain_72h', 0):.0f} mm")
                    st.caption(rain.get("source", ""))

# --- waiting for a new photo ---
with tab_wait:
    if not overdue:
        st.success("✓")
    for item in overdue:
        if isinstance(item, dict):
            sid = item.get("spot_id")
            since = item.get("last_photo_at") or item.get("taken_at") or item.get("last_report_at")
            hours = item.get("hours_overdue") or item.get("hours_since")
            extra = f" · {nice_time(since)}" if since else ""
            extra += f" · {float(hours):.0f} h" if isinstance(hours, (int, float)) else ""
            st.markdown(f"{level_dot(item.get('level', ''))} **{place_of(sid, item.get('place', ''))}**{extra}")
        else:
            st.markdown(f"- {place_of(str(item))}")

# --- map: one dot per spot, coloured by its latest report ---
with tab_map:
    latest = {}
    for r in sorted(reports, key=lambda r: r.get("taken_at", "")):
        latest[r.get("spot_id")] = r
    hex_rgba = {"red": "#C62828ee", "amber": "#E08E0Bee", "green": "#2E7D4Fee"}
    rows = [{"lat": s["lat"], "lon": s["lng"],
             "color": hex_rgba.get((latest.get(sid, {}).get("level") or "").lower(), "#888888aa")}
            for sid, s in SPOTS.items()]
    st.map(pd.DataFrame(rows), latitude="lat", longitude="lon", color="color", size=400, zoom=8)
