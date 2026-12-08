"""pages/2_Officer.py — the GN officer dashboard. Opened through app.py, officers only.

Layout (redesigned Tue 8 Dec):
    NBRI bulletin strip · 5 counts
    LEFT  "To do now": every item that waits for the GN, most urgent first, each with its own buttons
          (Level 3 alerts → Confirm and warn / Dismiss · road hazards → Verify / Dismiss ·
           overdue photos → Remind resident · heavy-rain forecast)
    RIGHT GN assistant (G1-G10)
    Tabs: All reports (short rows, open one to see photos and details) · Roads · Rain watch · Map
"""

import html

import streamlit as st

from core.alerts import allow_return, confirm_alert, dismiss_alert, list_alerts, residents_in
from core.emergency import safe_places
from core.followups import spots_needing_update, spots_needing_visit
from core import hazards as hz
from core.map_view import severity_map
from core.spots import SPOTS
from core.storage import load_reports, read_photo, update_report
from core.ui import LEVEL_ORDER, STATUSES, brand_header, level_dot, nice_time, pill, tr
from core.ui_extra import rain_source, signs_text, ALL, chat_fab, rain_bar
from core.views import LANG_NAMES, officer_view
from core.localize import place_of, translate_text

ss = st.session_state
lang = ss["lang"]
officer = ss.get("officer_name", "")
officer_gn = ss.get("officer_gn", ALL)
ss.setdefault("sent_messages", {})          # alert_id -> {"place", "messages"}
ss.setdefault("reminded", set())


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
by_id = {r.get("id"): r for r in all_reports}
open_alerts = [a for a in list_alerts("awaiting_gn") if in_my_gn(a)]
hazards = [h for h in hz.list_hazards() if in_my_gn(h)]
road_todo = [h for h in hazards if h["status"] == "reported"]
road_open = [h for h in hazards if h["status"] in ("verified", "clearing")]
overdue = spots_needing_update(reports) or []
alerted_reports = {rid for a in open_alerts for rid in (a.get("report_ids") or [])}
visits = [v for v in spots_needing_visit(reports) if v["report_id"] not in alerted_reports]
# Level 3 places people left: waiting for the GN to decide whether they may return
returns = [r for r in reports if r.get("level") == "red" and r.get("status", "new") != "new"
           and not r.get("return_allowed") and r.get("id") not in alerted_reports]


def allow_return_box(r: dict, where) -> None:
    """Popover: the GN writes the official decision; residents get it in their language."""
    with where.popover(f"{tr('allow_return', lang)}", width="stretch"):
        st.caption(tr("allow_return_help", lang))
        note = st.text_area(tr("return_note", lang), key=f"retnote_{r['id']}",
                            placeholder=tr("return_note_eg", lang))
        sure = st.checkbox(tr("return_confirm", lang), key=f"retok_{r['id']}")
        if st.button(f"{tr('allow_return', lang)}", key=f"retgo_{r['id']}", type="primary", width="stretch"):
            if not (note.strip() and sure):
                st.error(tr("return_need", lang))
            else:
                sent = allow_return(r, officer, note.strip())
                if sent:
                    ss["sent_messages"][f"return_{r['id']}"] = {"place": r.get("place", ""), "messages": sent}
                st.rerun()
active = [r for r in reports if r.get("status", "new") not in ("closed", "fixed")]


def latest_of(spot_id: str) -> dict:
    rs = [r for r in reports if r.get("spot_id") == spot_id]
    return max(rs, key=lambda r: r.get("taken_at", "")) if rs else {}


def report_for_alert(a: dict) -> dict:
    ids = a.get("report_ids") or [a.get("report_id")]
    return by_id.get(ids[-1], {}) if ids else {}


def message_line(m: dict) -> str:
    who = m.get("resident", "")
    lang_name = LANG_NAMES.get(m.get("language"), m.get("language", ""))
    return f"**{who}** ({lang_name}, {m.get('channel', 'SMS')}) — {m.get('message', '')}"


# ---------- header + NBRI strip ----------

gn_title = "" if officer_gn in (None, "", ALL) else f" · {officer_gn}"
brand_header(f"{tr('officer_title', lang)} · {officer}{gn_title}")


def nbri_strip() -> None:
    from core.nbro_feed import bulletin_status, fetch_pdf, read_bulletin, read_latest_automatically, save_bulletin
    from core.ui_extra import nbri_notice_banner
    nbri_notice_banner(lang)
    b = bulletin_status()
    left, right = st.columns([5, 1], vertical_alignment="center")
    if b.get("available") and b.get("valid"):
        counts = {lvl: sum(1 for r in b.get("levels", []) if int(r.get("level", 0)) == lvl) for lvl in (3, 2, 1)}
        left.warning(f"🏛️ **{tr('nbri_bulletin', lang)}** · {b.get('message_id', '')} · "
                     f"🔴 {counts[3]} · 🟠 {counts[2]} · 🟡 {counts[1]} · {tr('valid_until', lang)} "
                     f"{nice_time(b.get('valid_to'))}")
    elif b.get("available"):
        left.info(f"{tr('bulletin_expired', lang)} ({b.get('message_id', '')})")
    else:
        left.info(f"{tr('bulletin_none', lang)}")
    with right.popover("📄 PDF", width="stretch"):
        if st.button(f"{tr('read_auto', lang)}", key="nbri_auto", width="stretch"):
            with st.spinner(tr("checking", lang)):
                try:
                    if read_latest_automatically():
                        st.rerun()
                    st.error(tr("bulletin_failed", lang))
                except Exception as e:
                    st.error(f"{tr('bulletin_failed', lang)} ({e})")
        pdf = st.file_uploader(tr("upload_bulletin", lang), type=["pdf"], key="nbri_pdf")
        link = st.text_input(tr("bulletin_link", lang), key="nbri_link")
        if st.button(f"{tr('read_bulletin', lang)}", key="nbri_read", type="primary"):
            data = pdf.getvalue() if pdf else (fetch_pdf(link.strip()) if link.strip() else None)
            if not data:
                st.error(tr("bulletin_failed", lang))
            else:
                with st.spinner(tr("checking", lang)):
                    try:
                        save_bulletin(read_bulletin(data, link.strip()))
                        st.rerun()
                    except Exception as e:
                        st.error(f"{tr('error_check', lang)} ({e})")


nbri_strip()

# ---------- counts ----------

needs_action = len(open_alerts) + len(road_todo) + len(overdue) + len(visits) + len(returns)
c = st.columns(5)
c[0].metric(f"{tr('needs_action', lang)}", needs_action)
c[1].metric(f"{tr('count_red', lang)}", sum(r.get("level") == "red" for r in active))
c[2].metric(f"{tr('count_amber', lang)}", sum(r.get("level") == "amber" for r in active))
c[3].metric(f"{tr('count_yellow', lang)}", sum(r.get("level") == "yellow" for r in active))
c[4].metric(f"{tr('road_queue', lang)}", len(road_todo) + len(road_open))


# ---------- to do now + assistant ----------

def todo_row(colour: str, title: str, sub: str):
    """One bordered row: the text, then a row for its buttons (returned)."""
    box = st.container(border=True)
    box.markdown(
        f"<div style='display:flex;gap:.6rem;align-items:flex-start'>"
        f"<span style='margin-top:.35rem;min-width:.75rem;height:.75rem;border-radius:50%;background:{colour}'></span>"
        f"<div><div style='font-weight:700'>{html.escape(title)}</div>"
        f"<div style='color:#6B6257;font-size:.88rem'>{html.escape(sub)}</div></div></div>",
        unsafe_allow_html=True)
    return box


chat_fab("officer", {"officer_name": officer, "officer_gn": officer_gn}, lang)
left = st.container()
with left:
    st.markdown(f"### {tr('todo_now', lang)}")
    if not (open_alerts or road_todo or overdue or visits or returns or ss.get("rain_watch")):
        st.success(tr("nothing_todo", lang))

    for a in open_alerts:
        aid = a["id"]
        rep = report_for_alert(a)
        rain = (rep.get("rain") or {}).get("rain_24h", 0)
        people = residents_in(a.get("gn_division", ""))
        reason = (a.get("reasons") or [""])[0]
        btns = todo_row("#D32F2F", f"{tr('level_red', lang)} · {place_of(rep or a, lang)}",
                        f"{reason} · {rain:.0f} mm · {len(people)} {tr('households', lang)} · "
                        f"{nice_time(a.get('created_at'))}")
        b1, b2 = btns.columns(2)
        with b1.popover(f"{tr('confirm_alert', lang)}", width="stretch"):
            options = safe_places(a.get("gn_division", "")) + ["__other__"]
            pick = st.selectbox(tr("safe_place", lang), options, key=f"safe_{aid}",
                                format_func=lambda o: tr("other_place", lang) if o == "__other__" else o)
            safe = st.text_input(tr("other_place", lang), key=f"safe_other_{aid}") if pick == "__other__" else pick
            if st.button(f"{tr('confirm_alert', lang)}", key=f"confirm_{aid}", type="primary", width="stretch"):
                sent = confirm_alert(aid, officer, safe_place=safe or "") or []
                ss["sent_messages"][aid] = {"place": a.get("place", ""), "messages": sent}
                st.rerun()
        with b2.popover(f"{tr('dismiss_alert', lang)}", width="stretch"):
            why = st.text_input(tr("dismiss_reason", lang), key=f"why_{aid}")
            if st.button(f"{tr('dismiss_alert', lang)}", key=f"dismiss_{aid}", width="stretch"):
                if why.strip():
                    dismiss_alert(aid, officer, why.strip())
                    st.rerun()
                else:
                    st.error(tr("dismiss_reason", lang))

    for h in road_todo:
        hid = h["id"]
        kind = tr(f"ht_{h.get('hazard_type') or 'other'}", lang)
        btns = todo_row("#163A2A", f"🚧 {kind} · {translate_text(h.get('road'), lang)['text'] or place_of(h, lang)}",
                        f"{tr('blk_' + str(h.get('blockage')), lang)} · {tr('hz_reported', lang)} · "
                        f"{nice_time(h.get('created_at'))}")
        b1, b2 = btns.columns(2)
        with b1.popover(f"{tr('verify_hazard', lang)}", width="stretch"):
            photo = read_photo(h.get("photo_path"))
            if photo:
                st.image(photo)
            if h.get("note"):
                st.markdown(f"💬 {translate_text(h['note'], lang)['text']}")
            if (h.get("ai") or {}).get("evidence"):
                st.caption(f"🤖 {translate_text(h['ai']['evidence'], lang)['text']}")
            st.markdown(f"[🗺️ {tr('open_maps', lang)}]({hz.maps_link(h)})")
            kinds = ["completely_blocked", "one_lane_blocked", "passable_with_caution"]
            blk = st.selectbox("🚧", kinds, index=kinds.index(h["blockage"]) if h.get("blockage") in kinds else 0,
                               format_func=lambda b: tr("blk_" + b, lang), key=f"blk_{hid}")
            if st.button(f"{tr('verify_hazard', lang)}", key=f"ver_{hid}", type="primary", width="stretch"):
                hz.verify_hazard(hid, officer, blk)
                st.rerun()
        with b2.popover(f"{tr('dismiss_alert', lang)}", width="stretch"):
            why = st.text_input(tr("dismiss_reason", lang), key=f"hzwhy_{hid}")
            if st.button(f"{tr('dismiss_alert', lang)}", key=f"hzdis_{hid}", width="stretch"):
                if why.strip():
                    hz.dismiss_hazard(hid, officer, why.strip())
                    st.rerun()

    for v in visits:
        btns = todo_row("#D32F2F", f"{tr('visit_needed', lang)} · {place_of(by_id.get(v['report_id'], v), lang)}",
                        f"{v.get('gn') or ''} · {nice_time(v.get('taken_at'))}")
        if btns.button(f"{tr('mark_visited', lang)}", key=f"visit_{v['report_id']}", width="stretch"):
            update_report(v["report_id"], status="visited")
            st.rerun()

    for r in returns:
        btns = todo_row("#2E7D32", f"{tr('waiting_return', lang)} · {place_of(r, lang)}",
                        f"{tr('rs_' + r.get('status', 'new'), lang)} · {nice_time(r.get('taken_at'))}")
        allow_return_box(r, btns)

    for o in overdue:
        level = o.get("last_level", "")
        btns = todo_row("#E68A00" if level == "amber" else "#D32F2F",
                        f"⏰ {place_of(latest_of(o.get('spot_id')) or o, lang)}",
                        f"{tr('level_' + str(level), lang)} · {tr('overdue_by', lang)} "
                        f"{o.get('hours_overdue', 0):.0f} {tr('hours_short', lang)}")
        key = f"remind_{o.get('spot_id')}"
        if btns.button(f"{tr('remind_resident', lang)}", key=key, width="stretch",
                       disabled=key in ss["reminded"]):
            ss["reminded"].add(key)
            st.toast(tr("reminder_sent", lang), icon="📩")

    for p in ss.get("rain_watch") or []:
        todo_row("#1565C0", f"🌧️ {p['place']}", f"{tr('forecast_24h', lang)}: {p['forecast_24h']:.0f} mm")

    if ss["sent_messages"]:
        with st.expander(f"{tr('messages_sent', lang)} ({len(ss['sent_messages'])})"):
            for block in ss["sent_messages"].values():
                st.markdown(f"**{block['place']}**")
                for m in block["messages"]:
                    st.markdown(f"- {message_line(m)}")

st.write("")

# ---------- tabs ----------

tab_reports, tab_roads, tab_rain, tab_map = st.tabs([
    f"{tr('all_reports', lang)} ({len(active)})",
    f"{tr('road_queue', lang)} ({len(hazards)})",
    f"{tr('rain_watch', lang)}",
    f"{tr('map_title', lang)}",
])


def _save_status(rid: str) -> None:
    update_report(rid, status=ss[f"status_{rid}"])


def previous_report(r: dict) -> dict | None:
    earlier = [x for x in reports if x.get("spot_id") == r.get("spot_id")
               and x.get("taken_at", "") < r.get("taken_at", "") and x.get("photo_path")]
    return max(earlier, key=lambda x: x.get("taken_at", "")) if earlier else None


def report_details(r: dict) -> None:
    view = {}
    try:
        with st.spinner(tr("checking", lang)):
            view = officer_view(r, lang) or {}
    except Exception as e:
        st.caption(f"officer_view: {e}")
    p1, p2 = st.columns(2)
    photo = read_photo(r.get("photo_path"))
    if photo:
        p1.image(photo, caption=f"{tr('latest_photo', lang)} · {nice_time(r.get('taken_at'))}")
    prev = previous_report(r)
    prev_photo = read_photo(prev.get("photo_path")) if prev else None
    if prev_photo:
        p2.image(prev_photo, caption=f"{tr('previous_photo', lang)} · {nice_time(prev.get('taken_at'))}")
    summary = view.get("summary") or {}
    if summary.get("text"):
        badge = pill(tr("ai_written", lang), "green") if summary.get("machine_written") else ""
        st.markdown(f"**{html.escape(tr('summary', lang))}:** {html.escape(summary['text'])} {badge}",
                    unsafe_allow_html=True)
    note = view.get("note")
    if note and note.get("text"):
        label = pill(tr("machine_translated", lang), "amber") if note.get("translated") else ""
        st.markdown(f"💬 {html.escape(note['text'])} {label}", unsafe_allow_html=True)
        if note.get("translated") and note.get("original"):
            with st.expander(tr("show_original", lang)):
                st.write(note["original"])
    a, b = st.columns([3, 2])
    with a:
        st.markdown(f"**{tr('reasons', lang)}**")
        for reason in view.get("reasons") or r.get("reasons") or []:
            st.markdown(f"- {reason}")
        crack = r.get("crack") or {}
        if crack.get("change"):
            st.caption(f"📐 {crack['change'].replace('_', ' ')} · {crack.get('evidence', '')}")
        if r.get("reporter_home_gn") and r.get("reporter_home_gn") != r.get("gn"):
            st.caption(f"{tr('reported_by_visitor', lang)}: {r['reporter_home_gn']}")
    with b:
        rain = r.get("rain") or {}
        rain_bar(rain.get("rain_24h", 0), lang)
        st.caption(f"72 h: {rain.get('rain_72h', 0):.0f} mm · {rain_source(rain.get('source'), lang)}")


with tab_reports:
    f1, f2 = st.columns([3, 1], vertical_alignment="bottom")
    levels = f1.pills(tr("filter_level", lang), ["red", "amber", "yellow", "green"], selection_mode="multi",
                      default=["red", "amber", "yellow", "green"], format_func=lambda l: tr("level_" + l, lang),
                      key="lvl_filter")
    show_closed = f2.toggle(tr("show_closed", lang), key="show_closed")
    shown = [r for r in reports if r.get("level") in (levels or [])
             and (show_closed or r.get("status", "new") not in ("closed", "fixed"))]
    shown = sorted(sorted(shown, key=lambda r: r.get("taken_at", ""), reverse=True),
                   key=lambda r: LEVEL_ORDER.get(r.get("level", ""), 4))
    if not shown:
        st.info(tr("no_reports", lang))
    closed_n = sum(r.get("status") in ("closed", "fixed") for r in reports)
    if closed_n and not show_closed:
        st.caption(f"🗂️ {closed_n} {tr('closed_hidden', lang)}")
    for r in shown:
        rid = r.get("id")
        with st.container(border=True):
            head, status_col, open_col = st.columns([5, 2, 2], vertical_alignment="center")
            from core.localize import district_name
            gn_line = district_name(r.get("district", ""), lang, r)
            head.markdown(
                f"<div style='font-weight:700'>{level_dot(r.get('level', ''))} {html.escape(place_of(r, lang))}</div>"
                f"<div style='color:#6B6257;font-size:.85rem'>{tr('level_' + str(r.get('level')), lang)} · "
                f"{nice_time(r.get('taken_at'))} · {html.escape(gn_line)} · "
                f"{(r.get('rain') or {}).get('rain_24h', 0):.0f} mm</div>", unsafe_allow_html=True)
            status = r.get("status", "new")
            status_col.selectbox(tr("status", lang), STATUSES,
                                 index=STATUSES.index(status) if status in STATUSES else 0,
                                 format_func=lambda s: tr(f"status_{s}", lang), key=f"status_{rid}",
                                 on_change=_save_status, args=(rid,), label_visibility="collapsed")
            if open_col.toggle(tr("details_open", lang), key=f"open_{rid}"):
                report_details(r)

with tab_roads:
    if not hazards:
        st.success(tr("no_hazards", lang))
    for h in sorted(hazards, key=lambda h: h.get("updated_at", ""), reverse=True):
        hid = h["id"]
        kind = tr(f"ht_{h.get('hazard_type') or 'other'}", lang)
        with st.container(border=True):
            text, act = st.columns([3, 2], vertical_alignment="center")
            text.markdown(f"**{kind}** · {translate_text(h.get('road'), lang)['text']} · {tr('blk_' + str(h.get('blockage')), lang)}  \n"
                          f"{tr('hz_' + h['status'], lang)} · {place_of(h, lang)} · {nice_time(h.get('updated_at'))} · "
                          f"[🗺️ {tr('open_maps', lang)}]({hz.maps_link(h)})")
            if h["status"] == "verified":
                if act.button(f"{tr('start_clearing', lang)}", key=f"clr_{hid}", width="stretch"):
                    hz.start_clearing(hid, officer)
                    st.rerun()
            if h["status"] in ("verified", "clearing"):
                with act.popover(f"{tr('mark_cleared', lang)}", width="stretch"):
                    note = st.text_input(tr("clear_note", lang), key=f"clrnote_{hid}")
                    if st.button(f"{tr('mark_cleared', lang)}", key=f"done_{hid}", type="primary"):
                        hz.mark_cleared(hid, officer, note.strip())
                        st.rerun()

with tab_rain:
    if st.button(f"{tr('check_forecast', lang)}", key="rain_watch_btn"):
        from core.rainfall import rain_watch
        latest = {}
        for r in sorted(active, key=lambda r: r.get("taken_at", "")):
            if r.get("lat") is not None:
                latest[r.get("spot_id")] = r
        places = [{"spot_id": sid, "place": r.get("place", sid), "lat": r["lat"], "lng": r["lng"],
                   "level": r.get("level")} for sid, r in latest.items()]
        with st.spinner(tr("checking", lang)):
            ss["rain_watch"] = rain_watch(places)
        st.rerun()
    watch = ss.get("rain_watch")
    if watch is not None:
        if not watch:
            st.success(tr("no_heavy_rain", lang))
        for p in watch:
            st.markdown(f"{level_dot(p.get('level', ''))} **{p['place']}** · "
                        f"{tr('forecast_24h', lang)}: **{p['forecast_24h']:.0f} mm**")

with tab_map:
    severity_map(lang, reports, hazards, show_reports=True, key="officer_map")
