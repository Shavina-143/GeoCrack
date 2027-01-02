import { useEffect, useRef, useState } from 'react'
import { photoUrl, post } from './api'
import { Dot, when } from './common'
import { Ic } from './icons'
import { useT } from './i18n'
import { SecureImg } from './Secure'

const BLOCKED = ['completely_blocked', 'one_lane_blocked', 'passable_with_caution']
const LEVEL = { completely_blocked: 'red', one_lane_blocked: 'amber', passable_with_caution: 'yellow' }
const ICON = { road: 'road', alert: 'warn', growth: 'ruler', manual: 'eye', visit: 'walk', return: 'home', overdue: 'clock', rain: 'rain' }
const fill = (text, v) => text.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '')
const keyOf = i => `${i.kind}-${i.id}`

/* What the officer can weigh before deciding. The AI only describes the photo; nothing here decides anything. */
export function Checks({ c }) {
  const { t } = useT()
  if (!c) return null
  const waiting = c.gemini_state === 'PENDING'
  const opinion = (name, v, empty) => (
    <div className="opinion"><small>{name}</small>
      <b>{v ? v.sees : empty}</b>{v?.confidence != null && !v.none && <span className="conf">{Math.round(v.confidence * 100)}%</span>}
      {v?.evidence && <p>{v.evidence}</p>}</div>)
  const say = c.doubt ? ['warn', 'chk_doubt'] : c.gemini && c.roar && c.agrees
    ? [c.agrees === 'yes' ? 'ok' : 'warn', `chk_agree_${c.agrees}`] : null
  return (
    <section className="checks">
      <h3 aria-level="2">{t('chk_title')}</h3>
      <div className="opinions">
        {opinion(t('chk_gemini'), c.gemini, t(waiting ? 'chk_wait' : 'chk_failed'))}
        {opinion(t('chk_roar'), c.roar, t(!c.roar_on ? 'chk_off' : c.roar_failed ? 'chk_failed' : 'chk_wait'))}
      </div>
      {say && <p className={`notice ${say[0]}`}><Ic n={say[0]} /> {t(say[1])}</p>}
      {c.web_found > 0 ? <p className="notice warn"><Ic n="web" /> {fill(t('ts_web_long'), { n: c.web_found })}</p>
        : c.web_checked && <p className="muted small"><Ic n="web" /> {t('ts_web_clear')}</p>}
      {c.joined_web > 0 && <p className="notice warn"><Ic n="web" /> {fill(t('ts_web_joined'), { n: c.joined_web })}</p>}
      <dl className="facts">
        <div><dt><Ic n="rain" /> {t('chk_rain')}</dt><dd>{c.rain?.known ? fill(t('chk_rain_v'), { a: Math.round(c.rain.past_24h_mm), b: Math.round(c.rain.next_24h_mm) }) : t(c.rain ? 'chk_unknown' : 'chk_wait')}</dd></div>
        <div><dt><Ic n="gov" /> {t('chk_nbri')}</dt><dd>{c.nbri?.known ? (c.nbri.level ? t({ 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }[c.nbri.level]) : t('chk_nbri_0')) : t(c.nbri ? 'chk_unknown' : 'chk_wait')}</dd></div>
        <div><dt><Ic n="pin" /> {t('chk_near')}</dt><dd>{c.nearby ? fill(t('chk_near_v'), { r: c.nearby.road_reports, s: c.nearby.slope_reports }) : t('chk_wait')}</dd></div>
      </dl>
      {c.agent_note && <p className="agent-note"><Ic n="bot" /> <span>{c.agent_note} <small>{t('chk_agent')}</small></span></p>}
      <p className="muted small">{t('chk_ai_note')}</p>
    </section>)
}

/* The reason a case is turned down is always written down; the reporter sees it. */
function Refuse({ label, busy, onSend }) {
  const { t } = useT()
  const [open, setOpen] = useState(false)
  const [why, setWhy] = useState('')
  if (!open) return <button className="btn big" onClick={() => setOpen(true)}><Ic n="close" /> {label}</button>
  return (
    <form className="refuse" onSubmit={e => { e.preventDefault(); if (why.trim()) onSend(why) }}>
      <label className="field"><span>{t('dismiss_reason')}</span><input className="input" autoFocus value={why} onChange={e => setWhy(e.target.value)} /></label>
      <div className="row"><button className="btn" disabled={busy || !why.trim()}>{label}</button>
        <button type="button" className="btn ghost" onClick={() => setOpen(false)}>{t('web_cancel')}</button></div>
    </form>)
}

function CaseTop({ item, icon, level, facts }) {
  const { lang } = useT()
  const ref_ = item.ref || item.hazard?.ref
  return (
    <header className={`case-top lv-${level || item.level}`}>
      <span className="case-ic"><Ic n={icon} size={26} /></span>
      <div><h2>{item.head}</h2>
        {(facts || item.lines).map((x, i) => <p key={i} className="case-fact">{x}</p>)}
        <p className="muted"><Ic n="pin" /> {item.place}{item.hazard?.road ? `, ${item.hazard.place}` : ''}</p>
        <p className="muted">{item.at && <><Ic n="clock" /> {when(item.at, lang)}</>} {ref_ && <b className="case-ref">{ref_}</b>}</p></div>
    </header>)
}

function RoadCase({ item, run, busy, onOpen }) {
  const { t } = useT()
  const h = item.hazard, c = h.checks || {}
  const [blk, setBlk] = useState(h.blockage && LEVEL[h.blockage] ? h.blockage : 'completely_blocked')
  const drive = c.source === 'drive'
  return (
    <article className="case">
      <CaseTop item={item} icon="road" level={LEVEL[blk]} facts={[t(`blk_${blk}`)]} />
      <div className="case-cols">
        <div>
          {h.has_photo && <SecureImg className="case-photo" src={photoUrl('hazard', h.id)} alt={h.type} />}
          <p className="case-from"><span><Ic n={drive ? 'car' : 'person'} /> {t(drive ? 'of_from_drive' : 'of_from_person')}</span>
            <span><Ic n="phone" /> {c.phones > 1 ? fill(t('of_phones'), { n: c.phones }) : t('of_phone_1')}</span>
            {c.test_run && <span className="demo-tag"><Ic n="demo" /> {t('of_test_run')}</span>}</p>
          {(h.said_type || h.said_blockage || item.note) && <p><b>{t('of_said')}:</b> {[h.said_type, h.said_blockage, item.note].filter(Boolean).join(', ')}</p>}
          <div className="row">
            {h.maps && <a className="btn" href={h.maps} target="_blank" rel="noreferrer"><Ic n="map" /> {t('open_maps')}</a>}
            {h.phone && <a className="btn" href={`tel:${h.phone}`}><Ic n="phone" /> {t('of_call')}</a>}
            <button className="btn ghost" onClick={() => onOpen({ kind: 'hazard', id: h.id })}>{t('of_open_case')}</button>
          </div>
        </div>
        <div className="case-decide">
          <fieldset className="blocked"><legend>{t('rp_blocked')}</legend>
            {BLOCKED.map(b => <label key={b} className={blk === b ? 'on' : ''}>
              <input type="radio" name={`blk-${h.id}`} checked={blk === b} onChange={() => setBlk(b)} /><Ic n={blk === b ? 'check' : b === 'completely_blocked' ? 'closed' : b === 'one_lane_blocked' ? 'road' : 'warn'} size={22} /><span>{t(`blk_${b}`)}</span></label>)}
          </fieldset>
          <div className="case-acts">
            <button className="btn primary big giant" disabled={busy} onClick={() => run(() => post(`/api/officer/hazards/${h.id}/verify`, { blockage: blk }), t('of_road_done'))}><Ic n="shieldok" size={24} /> {t('of_confirm_road')}</button>
            <Refuse label={t('of_not_hazard')} busy={busy} onSend={reason => run(() => post(`/api/officer/hazards/${h.id}/dismiss`, { reason }), t('hz_dismissed'))} />
          </div>
          <Checks c={c} />
        </div>
      </div>
    </article>)
}

function AlertCase({ item, run, busy, onOpen }) {
  const { t } = useT()
  const [safe, setSafe] = useState(item.safe_places[0] || '__other__')
  const [other, setOther] = useState('')
  const place = safe === '__other__' ? other : safe
  return (
    <article className="case">
      <CaseTop item={item} icon={item.sos ? 'sos' : 'warn'} />
      <div className="case-safe">
          <label className="field"><span>{t('safe_place')}</span>
            <select className="input" value={safe} onChange={e => setSafe(e.target.value)}>
              {item.safe_places.map(p => <option key={p}>{p}</option>)}<option value="__other__">{t('other_place')}</option></select></label>
          {safe === '__other__' && <label className="field"><span>{t('other_place')}</span><input className="input" value={other} onChange={e => setOther(e.target.value)} /></label>}
          <p className="with-ic"><Ic n="people" /> {item.households} {t('households')}</p>
      </div>
      <div className="case-cols">
        <div>
          {item.report_id && <SecureImg className="case-photo" src={photoUrl('report', item.report_id)} alt="" />}
          <div className="row">{item.phone && <a className="btn" href={`tel:${item.phone}`}><Ic n="phone" /> {t('of_call')}</a>}
            {item.report_id && <button className="btn" onClick={() => onOpen({ kind: 'incident', id: item.report_id })}><Ic n="file" /> {t('of_open_case')}</button>}</div>
        </div>
        <div className="case-decide">
          <div className="case-acts">
            <button className="btn danger big giant" disabled={busy || !place.trim()} onClick={() => run(() => post(`/api/officer/alerts/${item.id}/confirm`, { safe_place: place }), r => `${t('web_sent')}: ${r.sent}`)}><Ic n="notice" size={24} /> {t('confirm_alert')}</button>
            <Refuse label={t('dismiss_alert')} busy={busy} onSend={reason => run(() => post(`/api/officer/alerts/${item.id}/dismiss`, { reason }), t('dismiss_alert'))} />
          </div>
        </div>
      </div>
    </article>)
}

function ReturnCase({ item, run, busy, onOpen }) {
  const { t } = useT()
  const [note, setNote] = useState('')
  const [sure, setSure] = useState(false)
  return (
    <article className="case"><CaseTop item={item} icon="home" />
      <p>{t('allow_return_help')}</p>
      <label className="field"><span>{t('return_note')}</span><textarea className="input" value={note} onChange={e => setNote(e.target.value)} placeholder={t('return_note_eg')} /></label>
      <label className="switch"><input type="checkbox" checked={sure} onChange={e => setSure(e.target.checked)} /><span>{t('return_confirm')}</span></label>
      <div className="case-acts"><button className="btn primary big giant" disabled={busy || !note.trim() || !sure} onClick={() => run(() => post(`/api/officer/reports/${item.id}/allow_return`, { note, sure }), r => `${t('web_sent')}: ${r.sent}`)}><Ic n="home" /> {t('allow_return')}</button>
        <button className="btn big" onClick={() => onOpen({ kind: 'incident', id: item.id })}>{t('of_open_case')}</button></div>
    </article>)
}

function SimpleCase({ item, run, busy, onOpen }) {
  const { t } = useT()
  const act = {
    manual: [t('as_review_open'), () => onOpen({ kind: 'incident', id: item.id })],
    visit: [t('mark_visited'), () => run(() => post(`/api/officer/reports/${item.id}/status`, { status: 'visited' }), t('mark_visited'))],
    overdue: [t('remind_resident'), () => run(() => post(`/api/officer/remind/${encodeURIComponent(item.id)}`), t('reminder_sent'))],
  }[item.kind]
  return (
    <article className="case"><CaseTop item={item} icon={ICON[item.kind]} />
      {['manual', 'visit'].includes(item.kind) && <SecureImg className="case-photo" src={photoUrl('report', item.id)} alt="" />}
      {act && <div className="case-acts"><button className="btn primary big giant" disabled={busy || item.reminded} onClick={act[1]}>{item.reminded ? t('reminder_sent') : act[0]}</button>
        {item.kind === 'visit' && <button className="btn big" onClick={() => onOpen({ kind: 'incident', id: item.id })}>{t('of_open_case')}</button>}</div>}
    </article>)
}

/* Two photos of one spot beside each other: the AI thinks the crack grew while it rained hard. */
function GrowthCase({ item, onOpen }) {
  const { t, lang } = useT()
  const pic = (id, label, at) => <figure><SecureImg className="case-photo" src={photoUrl('report', id)} alt={t(label)} /><figcaption><b>{t(label)}</b> {at && when(at, lang)}</figcaption></figure>
  return (
    <article className="case"><CaseTop item={item} icon="ruler" />
      <div className="two-photos">{item.before_id && pic(item.before_id, 'gr_before', item.before_at)}{pic(item.id, 'gr_now', item.at)}</div>
      <p className="notice info"><Ic n="bot" /> {t('gr_why')}</p>
      <div className="case-acts"><button className="btn primary big giant" onClick={() => onOpen({ kind: 'incident', id: item.id })}><Ic n="level" /> {t('gr_set')}</button>
        {item.phone && <a className="btn big" href={`tel:${item.phone}`}><Ic n="phone" /> {t('of_call')}</a>}</div>
    </article>)
}

const VIEW = { road: RoadCase, alert: AlertCase, growth: GrowthCase, return: ReturnCase }

/* The officer's first screen: one case at a time, its facts, and one main button. The list beside it (below it on a
   phone) is the order of work. A new report joins the list by itself but never takes away the case being read. */
export default function Queue({ todo, live, reload, toast, onOpen }) {
  const { t, lang } = useT()
  const [at, setAt] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const known = useRef(null)
  const [fresh, setFresh] = useState({})
  const top = useRef()
  useEffect(() => {                                    // mark what arrived while the screen was open
    const now = todo.map(keyOf)
    if (known.current) { const added = now.filter(k => !known.current.has(k)); if (added.length) setFresh(f => ({ ...f, ...Object.fromEntries(added.map(k => [k, true])) })) }
    known.current = new Set([...(known.current || []), ...now])
  }, [todo])
  const i = Math.max(0, todo.findIndex(x => keyOf(x) === at))
  const item = todo[i]
  const pick = k => { setAt(k); setErr(''); setFresh(f => ({ ...f, [k]: false })); if (window.innerWidth < 961) top.current?.scrollIntoView({ block: 'start' }) }
  const run = async (fn, done) => {
    setBusy(true); setErr('')
    try { const r = await fn(); toast(typeof done === 'function' ? done(r) : done); const next = todo[i + 1] || todo[i - 1]; setAt(next ? keyOf(next) : null); await reload(); top.current?.scrollIntoView({ block: 'start' }) }
    catch (e) { setErr(e.status ? (t(e.code) !== e.code ? t(e.code) : e.message) : t('web_offline')) }
    setBusy(false)
  }
  const news = todo.find(x => fresh[keyOf(x)] && x !== item)
  const View = item && (VIEW[item.kind] || SimpleCase)
  return (
    <div className="queue-page" ref={top}>
      <div className="queue-bar">
        <h1 aria-live="polite">{fill(t('of_cases'), { n: todo.length })}</h1>
        <span className={`live${live.ok ? ' on' : ''}`}><Ic n={live.ok ? 'refresh' : 'warn'} /> {live.ok ? fill(t('of_live'), { t: live.at }) : t('of_live_off')}</span>
      </div>
      {news && <button className="queue-new" role="status" onClick={() => pick(keyOf(news))}><Ic n="notice" size={24} /> <span>{fill(t('of_new_in'), { x: `${news.head}, ${news.place}` })}</span><Ic n="next" /></button>}
      {!item ? <div className="empty queue-empty"><Ic n="ok" size={34} /><b>{t('of_empty')}</b><span>{t('of_empty_sub')}</span></div> : (
        <div className="queue-cols">
          <div>
            {todo.length > 1 && <div className="case-nav"><button className="btn icon-btn" disabled={!i} onClick={() => pick(keyOf(todo[i - 1]))} aria-label={t('web_back')}><Ic n="back" /></button>
              <span>{fill(t('of_case_n'), { i: i + 1, n: todo.length })}</span>
              <button className="btn icon-btn" disabled={i === todo.length - 1} onClick={() => pick(keyOf(todo[i + 1]))} aria-label={t('rp_next')}><Ic n="next" /></button></div>}
            {err && <p className="notice bad" role="alert"><Ic n="warn" /> {err}</p>}
            <View key={keyOf(item)} item={item} run={run} busy={busy} onOpen={onOpen} />
          </div>
          {todo.length > 1 && <nav className="queue-list" aria-label={t('of_next_cases')}>
            <h2 className="group-h">{t('of_next_cases')}</h2>
            {todo.map(x => { const k = keyOf(x); return (
              <button key={k} className={`q-row lv-${x.kind === 'road' ? LEVEL[x.hazard.blockage] || 'road' : x.level}${fresh[k] ? ' fresh' : ''}`} aria-current={x === item ? 'true' : undefined} onClick={() => pick(k)}>
                <Dot level={x.level} icon={x.sos ? 'sos' : ICON[x.kind]} /><span><b>{x.head}</b><small>{x.place}</small>{x.at && <small>{when(x.at, lang)}</small>}</span></button>) })}
          </nav>}
        </div>)}
    </div>)
}
