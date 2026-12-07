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

from core.ui_extra import ALL, hazard_card, rain_bar

lang = st.session_state["lang"]
officer = st.session_state.get("officer_name", "")
officer_gn = st.session_state.get("officer_gn", ALL)
st.session_state.setdefault("sent_messages", {})  # alert_id -> {"place", "messages"}


def in_my_gn(item: dict) -> bool:
    """Officers see their own GN division only ("All divisions" for the demo)."""
    if officer_gn in (None, "", ALL):
        return True
    gn = item.get("gn") or item.get("gn_division")
    if not gn and item.get("spot_id") in SPOTS:
        gn = SPOTS[item["spot_id"]]["gn_division"]
    return gn == officer_gn


all_reports = load_reports()
reports = [r for r in all_reports if in_my_gn(r)]
reports_by_id = {r.get("id"): r for r in all_reports}


# ---------- helpers ----------

def alert_id(a: dict) -> str:
    return a.get("id") or a.get("alert_id")


def message_line(m) -> str:
    if isinstance(m, dict):
        who = m.get("resident") or m.get("to") or m.get("recipient") or m.get("name") or ""
        if m.get("language"):
            who = f"{who} ({LANG_NAMES.get(m['language'], m['language'])}, {m.get('channel', 'SMS')})"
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

gn_title = "" if officer_gn in (None, "", ALL) else f" · {officer_gn}"
brand_header(f"🛡️ {tr('officer_title', lang)} · {officer}{gn_title}")


# ---------- NBRI bulletin banner ----------

def nbri_banner() -> None:
    try:
        from core.nbro_feed import bulletin_status, fetch_pdf, read_bulletin, save_bulletin
    except ImportError:
        return
    b = bulletin_status()
    if b.get("available") and b.get("valid"):
        by_level = {3: [], 2: [], 1: []}
        for row in b.get("levels", []):
            by_level.get(int(row.get("level", 0)), []).append(f"{row['district']}: {', '.join(row.get('ds', []))}")
        st.warning(f"🏛️ **{tr('nbri_bulletin', lang)}** · {b.get('message_id', '')} · "
                   f"{tr('valid_until', lang)} {nice_time(b.get('valid_to'))}")
        with st.expander("🔴 " + tr("level_red", lang) + f" ({len(by_level[3])}) · 🟠 " + tr("level_amber", lang)
                         + f" ({len(by_level[2])}) · 🟡 " + tr("level_yellow", lang) + f" ({len(by_level[1])})"):
            for lvl, icon in [(3, "🔴"), (2, "🟠"), (1, "🟡")]:
                for line in by_level[lvl]:
                    st.markdown(f"{icon} {line}")
    elif b.get("available"):
        st.info(f"🏛️ {tr('bulletin_expired', lang)} ({b.get('message_id', '')})")
    else:
        st.info(f"🏛️ {tr('bulletin_none', lang)}")
    with st.expander(f"📄 {tr('upload_bulletin', lang)}"):
        pdf = st.file_uploader(tr("upload_bulletin", lang), type=["pdf"], label_visibility="collapsed",
                               key="nbri_pdf")
        link = st.text_input(tr("bulletin_link", lang), key="nbri_link")
        if st.button(f"🤖 {tr('read_bulletin', lang)}", key="nbri_read", disabled=not (pdf or link.strip())):
            data = pdf.getvalue() if pdf else fetch_pdf(link.strip())
            if not data:
                st.error(tr("bulletin_failed", lang))
            else:
                with st.spinner(tr("checking", lang)):
                    try:
                        save_bulletin(read_bulletin(data, link.strip()))
                        st.rerun()
                    except Exception as e:
                        st.error(f"{tr('error_check', lang)} ({e})")


nbri_banner()

open_alerts = []
if list_alerts:
    try:
        open_alerts = [a for a in list_alerts(status="awaiting_gn") if in_my_gn(a)]
    except Exception as e:
        st.error(f"alerts: {e}")

active = [r for r in reports if r.get("status", "new") != "closed"]
try:
    from core.hazards import list_hazards
    road_queue = [h for h in list_hazards() if h["status"] in ("reported", "verified", "clearing") and in_my_gn(h)]
except Exception:
    road_queue = []
c = st.columns(5)
c[0].metric(f"🚨 {tr('count_alerts', lang)}", len(open_alerts))
c[1].metric(f"🔴 {tr('count_red', lang)}", sum(r.get("level") == "red" for r in active))
c[2].metric(f"🟠 {tr('count_amber', lang)}", sum(r.get("level") == "amber" for r in active))
c[3].metric(f"🟡 {tr('count_yellow', lang)}", sum(r.get("level") == "yellow" for r in active))
c[4].metric(f"🚧 {tr('road_queue', lang)}", len(road_queue))


# ---------- 1. urgent GN alerts ----------

if list_alerts:
    st.markdown(f"### 🚨 {tr('urgent_alerts', lang)}")
    if not open_alerts:
        st.success(tr("no_alerts", lang))

    for a in open_alerts:
        aid = alert_id(a)
        rep = reports_by_id.get(a.get("report_id") or (a.get("report_ids") or [None])[-1], {})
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

            if rep:
                rain_bar((rep.get("rain") or {}).get("rain_24h", 0), lang)
            b1, b2 = st.columns([1, 2])
            from core.emergency import safe_places
            options = safe_places(a.get("gn_division", "")) + ["__other__"]
            pick = b1.selectbox(tr("safe_place", lang), options, key=f"safe_{aid}",
                                format_func=lambda o: tr("other_place", lang) if o == "__other__" else o)
            safe = b1.text_input(tr("other_place", lang), key=f"safe_other_{aid}") if pick == "__other__" else pick
            if b1.button(f"✅ {tr('confirm_alert', lang)}", key=f"confirm_{aid}", type="primary",
                         width="stretch"):
                sent = confirm_alert(aid, officer, safe_place=safe or "") or []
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
            msgs = a.get("notifications") or a.get("messages") or a.get("resident_messages")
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

tab_reports, tab_roads, tab_wait, tab_rain, tab_map = st.tabs([
    f"📋 {tr('all_reports', lang)} ({len(reports)})",
    f"🚧 {tr('road_queue', lang)} ({len(road_queue)})",
    f"⏰ {tr('waiting_for_photo', lang)} ({len(overdue)})",
    f"🌧️ {tr('rain_watch', lang)}",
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
            st.markdown(f"{level_dot(item.get('last_level') or item.get('level', ''))} **{place_of(sid, item.get('place', ''))}**{extra}")
        else:
            st.markdown(f"- {place_of(str(item))}")

# --- road hazards: GN checks before anything is public ---
with tab_roads:
    from core import hazards as hz
    if not road_queue:
        st.success(tr("no_hazards", lang))
    for h in road_queue:
        hid = h["id"]
        with st.container(border=True):
            left, right = st.columns([2, 3])
            photo = read_photo(h.get("photo_path"))
            if photo:
                left.image(photo)
            with right:
                kind = (h.get("hazard_type") or "").replace("_", " ").capitalize()
                st.markdown(f"**🚧 {kind}** · {h.get('road') or ''}")
                st.markdown(f"{tr('blk_' + str(h.get('blockage')), lang)} · **{tr('hz_' + h['status'], lang)}**")
                st.caption(f"{h.get('gn', '')} · {h.get('ds', '')} · {nice_time(h.get('created_at'))}")
                if h.get("note"):
                    st.markdown(f"💬 {h['note']}")
                if (h.get("ai") or {}).get("evidence"):
                    st.caption(f"🤖 {h['ai']['evidence']}")
                st.markdown(f"[🗺️ {tr('open_maps', lang)}]({hz.maps_link(h)})")
                if h["status"] == "reported":
                    blk = st.selectbox("Blockage", ["completely_blocked", "one_lane_blocked", "passable_with_caution"],
                                       index=["completely_blocked", "one_lane_blocked", "passable_with_caution"].index(
                                           h.get("blockage")) if h.get("blockage") in (
                                           "completely_blocked", "one_lane_blocked", "passable_with_caution") else 0,
                                       format_func=lambda b: tr("blk_" + b, lang), key=f"blk_{hid}")
                    a1, a2 = st.columns(2)
                    if a1.button(f"✅ {tr('verify_hazard', lang)}", key=f"ver_{hid}", type="primary", width="stretch"):
                        hz.verify_hazard(hid, officer, blk)
                        st.rerun()
                    why = a2.text_input(tr("dismiss_reason", lang), key=f"hzwhy_{hid}")
                    if a2.button(f"✖ {tr('dismiss_alert', lang)}", key=f"hzdis_{hid}", disabled=not why.strip(),
                                 width="stretch"):
                        hz.dismiss_hazard(hid, officer, why.strip())
                        st.rerun()
                elif h["status"] == "verified":
                    if st.button(f"🛠️ {tr('start_clearing', lang)}", key=f"clr_{hid}", width="stretch"):
                        hz.start_clearing(hid, officer)
                        st.rerun()
                if h["status"] in ("verified", "clearing"):
                    note = st.text_input(tr("clear_note", lang), key=f"clrnote_{hid}")
                    if st.button(f"✅ {tr('mark_cleared', lang)}", key=f"done_{hid}", width="stretch"):
                        hz.mark_cleared(hid, officer, note.strip())
                        st.rerun()

# --- rain watch: open spots that expect heavy rain in the next 24 h ---
with tab_rain:
    if st.button(f"🌧️ {tr('check_forecast', lang)}", key="rain_watch_btn"):
        from core.rainfall import rain_watch
        latest = {}
        for r in sorted(reports, key=lambda r: r.get("taken_at", "")):
            if r.get("status", "new") not in ("closed", "fixed") and r.get("lat") is not None:
                latest[r.get("spot_id")] = r
        places = [{"spot_id": sid, "place": r.get("place", sid), "lat": r["lat"], "lng": r["lng"],
                   "level": r.get("level")} for sid, r in latest.items()]
        with st.spinner(tr("checking", lang)):
            st.session_state["rain_watch"] = rain_watch(places)
    watch = st.session_state.get("rain_watch")
    if watch is not None:
        if not watch:
            st.success(tr("no_heavy_rain", lang))
        for p in watch:
            st.markdown(f"{level_dot(p.get('level', ''))} **{p['place']}** · "
                        f"{tr('forecast_24h', lang)}: **{p['forecast_24h']:.0f} mm**")

# --- map: every report (coloured by level) + checked road hazards ---
with tab_map:
    hex_rgba = {"red": "#C62828ee", "amber": "#E08E0Bee", "yellow": "#D4B000ee", "green": "#2E7D4Fee"}
    latest = {}
    for r in sorted(reports, key=lambda r: r.get("taken_at", "")):
        if r.get("lat") is not None:
            latest[r.get("spot_id")] = r
    rows = [{"lat": r["lat"], "lon": r["lng"], "size": 400,
             "color": hex_rgba.get((r.get("level") or "").lower(), "#888888aa")} for r in latest.values()]
    rows += [{"lat": h["lat"], "lon": h["lng"], "size": 250, "color": "#5A0E24ee"} for h in road_queue]
    if not rows:
        rows = [{"lat": s["lat"], "lon": s["lng"], "size": 300, "color": "#888888aa"} for s in SPOTS.values()]
    st.map(pd.DataFrame(rows), latitude="lat", longitude="lon", color="color", size="size", zoom=8)
