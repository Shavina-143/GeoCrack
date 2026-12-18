import { useCallback, useEffect, useState } from 'react'
import { get, photoUrl, post, postForm } from './api'
import { openSecure, SecureImg } from './Secure'
import { Dot, NbriBanner, RainBar, Toast, Topo } from './common'
import MapView from './MapView'
import { useT } from './i18n'
import { Analytics, Board, IncidentPanel, NoticesTab, SheltersTab } from './Board'
import { GotoId, HazardPanel, RoadBoard, useHashOpen } from './Roads'
import { SituationCard } from './Citizen2'

/* One "to do" row; `open` shows its action drawer below the text. */
function TodoRow({ item, children, actions, cls = '' }) {
  return (
    <div className={`item lv-${item.level} ${cls}`}>
      <Dot level={item.level} />
      <div className="grow">
        <h4>{item.title}</h4>
        <div className="sub">{item.sub}</div>
      </div>
      {actions && <div className="acts">{actions}</div>}
      {children}
    </div>
  )
}

function AlertTodo({ a, reload, toast }) {
  const { t } = useT()
  const [open, setOpen] = useState(null)
  const [safe, setSafe] = useState(a.safe_places[0] || '__other__')
  const [other, setOther] = useState('')
  const [why, setWhy] = useState('')
  const [busy, setBusy] = useState(false)
  const confirm = async () => {
    setBusy(true)
    const r = await post(`/api/officer/alerts/${a.id}/confirm`, { safe_place: safe === '__other__' ? other : safe })
    toast(`${t('web_sent')}: ${r.sent}`); setBusy(false); reload()
  }
  const dismiss = async () => {
    if (!why.trim()) return
    setBusy(true); await post(`/api/officer/alerts/${a.id}/dismiss`, { reason: why }); setBusy(false); reload()
  }
  return (
    <TodoRow item={a} actions={<>
      <button className="btn danger" aria-expanded={open === 'c'} onClick={() => setOpen(open === 'c' ? null : 'c')}>{t('confirm_alert')}</button>
      <button className="btn" aria-expanded={open === 'd'} onClick={() => setOpen(open === 'd' ? null : 'd')}>{t('dismiss_alert')}</button>
      {a.report_id && <button className="btn ghost" onClick={() => openSecure(photoUrl('report', a.report_id))} aria-label="📷">📷</button>}
    </>}>
      {open === 'c' && (
        <div className="drawer">
          <label className="field"><span>{t('safe_place')}</span>
            <select className="input" value={safe} onChange={e => setSafe(e.target.value)}>
              {a.safe_places.map(p => <option key={p}>{p}</option>)}
              <option value="__other__">{t('other_place')}</option>
            </select></label>
          {safe === '__other__' && <label className="field"><span>{t('other_place')}</span><input className="input" value={other} onChange={e => setOther(e.target.value)} /></label>}
          <p className="small muted">{a.households} {t('households')}</p>
          <button className="btn danger" disabled={busy} onClick={confirm}>{t('confirm_alert')}</button>
        </div>
      )}
      {open === 'd' && (
        <div className="drawer">
          <label className="field"><span>{t('dismiss_reason')}</span><input className="input" value={why} onChange={e => setWhy(e.target.value)} /></label>
          <button className="btn" disabled={busy || !why.trim()} onClick={dismiss}>{t('dismiss_alert')}</button>
        </div>
      )}
    </TodoRow>
  )
}

function RoadTodo({ item, reload }) {
  const { t } = useT()
  const h = item.hazard
  const [open, setOpen] = useState(null)
  const [blk, setBlk] = useState(h.blockage || 'completely_blocked')
  const [why, setWhy] = useState('')
  const act = async (action, body) => { await post(`/api/officer/hazards/${h.id}/${action}`, body); reload() }
  return (
    <TodoRow item={item} cls={item.manual_needed ? 'todo-manual' : ''} actions={<>
      <button className="btn primary" onClick={() => setOpen(open === 'v' ? null : 'v')}>{t('verify_hazard')}</button>
      <button className="btn" onClick={() => setOpen(open === 'd' ? null : 'd')}>{t('dismiss_alert')}</button>
    </>}>
      {open === 'v' && (
        <div className="drawer">
          {h.has_photo && <SecureImg src={photoUrl('hazard', h.id)} alt="" />}
          {(h.said_blockage || h.said_type) && <p>🧑 <b>{t('web_resident_said')}:</b> {[h.said_type, h.said_blockage].filter(Boolean).join(' · ')}</p>}
          <p>🤖 <b>{t('web_ai_saw')}:</b> {h.type} · {h.blockage_text}</p>
          {item.note && <p>💬 {item.note}</p>}
          {item.evidence && <p className="small muted">🤖 {item.evidence}</p>}
          <p><a href={h.maps} target="_blank" rel="noreferrer">🗺️ {t('open_maps')} ↗</a></p>
          <label className="field"><span>🚧</span>
            <select className="input" value={blk} onChange={e => setBlk(e.target.value)}>
              {['completely_blocked', 'one_lane_blocked', 'passable_with_caution'].map(b => <option key={b} value={b}>{t(`blk_${b}`)}</option>)}
            </select></label>
          <button className="btn primary" onClick={() => act('verify', { blockage: blk })}>{t('verify_hazard')}</button>
        </div>
      )}
      {open === 'd' && (
        <div className="drawer">
          <label className="field"><span>{t('dismiss_reason')}</span><input className="input" value={why} onChange={e => setWhy(e.target.value)} /></label>
          <button className="btn" disabled={!why.trim()} onClick={() => act('dismiss', { reason: why })}>{t('dismiss_alert')}</button>
        </div>
      )}
    </TodoRow>
  )
}

function ReturnTodo({ item, reload, toast }) {
  const { t } = useT()
  const [open, setOpen] = useState(false)
  const [note, setNote] = useState('')
  const [sure, setSure] = useState(false)
  const [err, setErr] = useState('')
  const go = async () => {
    if (!(note.trim() && sure)) return setErr(t('return_need'))
    const r = await post(`/api/officer/reports/${item.id}/allow_return`, { note, sure })
    toast(`${t('web_sent')}: ${r.sent}`); reload()
  }
  return (
    <TodoRow item={item} actions={<button className="btn primary" onClick={() => setOpen(!open)}>🏠 {t('allow_return')}</button>}>
      {open && (
        <div className="drawer">
          <p className="small muted">{t('allow_return_help')}</p>
          <label className="field"><span>{t('return_note')}</span>
            <textarea className="input" value={note} onChange={e => setNote(e.target.value)} placeholder={t('return_note_eg')} /></label>
          <label className="switch" style={{ marginBottom: '.7rem' }}><input type="checkbox" checked={sure} onChange={e => setSure(e.target.checked)} />{t('return_confirm')}</label>
          {err && <p className="small" style={{ color: 'var(--red)' }}>{err}</p>}
          <button className="btn primary" onClick={go}>{t('allow_return')}</button>
        </div>
      )}
    </TodoRow>
  )
}

function Bulletin({ b, reload }) {
  const { t } = useT()
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [link, setLink] = useState('')
  const [pdf, setPdf] = useState(null)
  const auto = async () => { setBusy(true); setErr(''); try { await post('/api/officer/bulletin/auto'); reload() } catch { setErr(t('bulletin_failed')) } setBusy(false) }
  const read = async () => {
    setBusy(true); setErr('')
    const f = new FormData(); if (pdf) f.append('pdf', pdf); f.append('link', link)
    try { await postForm('/api/officer/bulletin', f); reload(); setOpen(false) } catch { setErr(t('bulletin_failed')) }
    setBusy(false)
  }
  return (
    <div className="panel" style={{ marginTop: '.8rem' }}>
      <div className="row">
        <div className="grow">
          {b.available && b.valid ? <>🏛️ <b>{t('nbri_bulletin')}</b> · {b.message_id} · <Dot level="red" /> {b.counts['3']} <Dot level="amber" /> {b.counts['2']} <Dot level="yellow" /> {b.counts['1']} · {t('valid_until')} {b.valid_to}</>
            : b.available ? `${t('bulletin_expired')} (${b.message_id})` : t('bulletin_none')}
        </div>
        <button className="btn" onClick={() => setOpen(!open)}>📄 PDF</button>
      </div>
      {open && (
        <div className="drawer" style={{ marginLeft: 0 }}>
          <button className="btn primary" disabled={busy} onClick={auto}>{busy ? t('web_checking') : t('read_auto')}</button>
          <label className="field" style={{ marginTop: '.8rem' }}><span>{t('upload_bulletin')}</span><input type="file" accept="application/pdf" onChange={e => setPdf(e.target.files?.[0] || null)} /></label>
          <label className="field"><span>{t('bulletin_link')}</span><input className="input" value={link} onChange={e => setLink(e.target.value)} /></label>
          <button className="btn" disabled={busy || !(pdf || link.trim())} onClick={read}>{t('read_bulletin')}</button>
          {err && <p className="small" style={{ color: 'var(--red)' }}>{err}</p>}
        </div>
      )}
    </div>
  )
}

function Metrics({ m }) {
  const { t } = useT()
  return (
    <div className="metrics">
      <div className="m hot"><div className="v">{m.needs_action}</div><div className="k">{t('needs_action')}</div></div>
      <div className="m lv-red"><div className="v">{m.red}</div><div className="k"><Dot level="red" /> {t('count_red')}</div></div>
      <div className="m lv-amber"><div className="v">{m.amber}</div><div className="k"><Dot level="amber" /> {t('count_amber')}</div></div>
      <div className="m lv-yellow"><div className="v">{m.yellow}</div><div className="k"><Dot level="yellow" /> {t('count_yellow')}</div></div>
      <div className="m lv-road"><div className="v">{m.roads}</div><div className="k">🚧 {t('road_queue')}</div></div>
    </div>
  )
}

const LV_TEXT = { red: 'level_red', amber: 'level_amber', yellow: 'level_yellow', green: 'level_green' }

/* Every report in one list: crack reports, SOS, help requests and road reports. Each row is the
   original record, so opening it shows the same panel (and the same GN changes) as the boards. */
function AllReports({ onOpen, stamp }) {
  const { t, lang } = useT()
  const [rows, setRows] = useState(null)
  const [f, setF] = useState({ cat: '', level: '', gn: '', ver: '' })
  useEffect(() => { get('/api/officer/all_reports', { lang }).then(d => setRows(d.rows)).catch(() => setRows([])) }, [lang, stamp])
  if (!rows) return <p className="muted">{t('web_loading')}</p>
  const gns = [...new Set(rows.map(r => r.gn).filter(Boolean))].sort()
  const shown = rows.filter(r => (!f.cat || r.category === f.cat) && (!f.level || r.level === f.level)
    && (!f.gn || r.gn === f.gn) && (!f.ver || r.verification_status === f.ver))
  const sel = (k, all, opts) => (
    <select className="input" value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} aria-label={t(all)}>
      <option value="">{t(all)}</option>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>)
  return (
    <section className="all-reports">
      <h2 style={{ margin: '1.8rem 0 .7rem' }}>{t('all_reports')}</h2>
      <div className="board-tools">
        {sel('cat', 'f_all_cat', [['report', t('cat_crack')], ['sos', t('cat_sos')], ['assist', t('cat_assist')], ['road', t('cat_road')]])}
        {sel('level', 'board_all_levels', Object.entries(LV_TEXT).map(([v, k]) => [v, t(k)]))}
        {gns.length > 1 && sel('gn', 'f_all_gn', gns.map(g => [g, g]))}
        {sel('ver', 'f_all_ver', ['PENDING_MANUAL_REVIEW', 'PENDING_REVIEW', 'VERIFIED'].map(v => [v, t(`as_ver_${v}`)]))}
        <span className="small muted" style={{ alignSelf: 'center' }}>{t('f_count').replace('{n}', shown.length)}</span>
      </div>
      <div className="ar-list">
        {!shown.length && <div className="kempty">{t('board_empty')}</div>}
        {shown.slice(0, 200).map(r => (
          <button key={`${r.open}${r.id}`} className={`ar-row lv-${r.level || 'road'}${r.manual_needed ? ' manual' : ''}`} onClick={() => onOpen?.({ kind: r.open, id: r.id })}>
            <span className="ar-ref">{r.ref}</span>
            <span className="ar-cat">{r.category === 'road' ? '🚧' : r.category === 'sos' ? '🆘' : r.category === 'assist' ? '🙋' : '⛰️'} {r.category_text}</span>
            <span className="ar-title">{r.title}<span className="small muted"> · 📍 {r.place}</span></span>
            <span className={`kc-lv lv-${r.level || 'road'}`}>{r.level ? t(LV_TEXT[r.level]).split(' — ')[0] : (r.severity_text || '—')}{r.manual_needed ? ` · ${t('as_temp')}` : ''}</span>
            <span className="ar-ver">{r.manual_needed ? <b className="ar-manual">⚠ {t('as_ver_PENDING_MANUAL_REVIEW')}</b>
              : r.assessment_status === 'LEGACY_UNCLASSIFIED' ? t('as_st_LEGACY_UNCLASSIFIED') : r.verification_status ? t(`as_ver_${r.verification_status}`) : ''}</span>
            <span className="ar-at small muted">{r.at}</span>
          </button>))}
      </div>
    </section>)
}

function Today({ d, reload, toast, onOpen }) {
  const { t } = useT()
  const remind = async id => { await post(`/api/officer/remind/${encodeURIComponent(id)}`); toast(t('reminder_sent')); reload() }
  const visited = async id => { await post(`/api/officer/reports/${id}/status`, { status: 'visited' }); reload() }
  return (
    <>
      <h2 style={{ margin: '1.6rem 0 .8rem' }}>{t('todo_now')}</h2>
      {!d.todo.length && <div className="notice ok"><span className="ico">✅</span><div>{t('nothing_todo')}</div></div>}
      <div className="todo">
        {d.todo.map(item => {
          if (item.kind === 'manual') return <TodoRow key={`m${item.id}`} item={{ ...item, title: `⚠ ${item.title}` }} cls="todo-manual"
            actions={<button className="btn primary" onClick={() => onOpen?.({ kind: 'incident', id: item.id })}>{t('as_review_open')}</button>} />
          if (item.kind === 'alert') return <AlertTodo key={item.id} a={item} reload={reload} toast={toast} />
          if (item.kind === 'road') return <RoadTodo key={item.id} item={item} reload={reload} />
          if (item.kind === 'return') return <ReturnTodo key={item.id} item={item} reload={reload} toast={toast} />
          if (item.kind === 'visit') return <TodoRow key={item.id} item={item} actions={<button className="btn primary" onClick={() => visited(item.id)}>{t('mark_visited')}</button>} />
          if (item.kind === 'overdue') return <TodoRow key={item.id} item={{ ...item, title: `⏰ ${item.title}` }} actions={<button className="btn" disabled={item.reminded} onClick={() => remind(item.id)}>{t('remind_resident')}</button>} />
          return <TodoRow key={`${item.kind}${item.id}`} item={{ ...item, title: `🌧️ ${item.title}` }} />
        })}
      </div>
      <AllReports onOpen={onOpen} stamp={d} />
      {d.sent.length > 0 && (
        <details className="panel" style={{ marginTop: '1.2rem' }}>
          <summary style={{ cursor: 'pointer', fontWeight: 600 }}>{t('messages_sent')} ({d.sent.length})</summary>
          {d.sent.map((b, i) => <div key={i} style={{ marginTop: '.7rem' }}><b>{b.place}</b>
            <ul className="small">{b.messages.map((m, j) => <li key={j}><b>{m.resident}</b> ({m.language}, {m.channel}) — {m.message}</li>)}</ul></div>)}
        </details>
      )}
    </>
  )
}

function ReportDetails({ id }) {
  const { t, lang } = useT()
  const [r, setR] = useState(null)
  useEffect(() => { get(`/api/officer/reports/${id}`, { lang }).then(setR).catch(() => setR({})) }, [id, lang])
  if (!r) return <div className="details muted">{t('web_checking')}…</div>
  return (
    <div className="details">
      <div className="photos">
        {r.has_photo && <figure><SecureImg src={photoUrl('report', id)} alt="" /><figcaption>{t('latest_photo')} · {r.at}</figcaption></figure>}
        {r.previous && <figure><SecureImg src={photoUrl('report', r.previous.id)} alt="" /><figcaption>{t('previous_photo')} · {r.previous.at}</figcaption></figure>}
      </div>
      {r.summary?.text && <p><b>{t('summary')}:</b> {r.summary.text} {r.summary.machine_written && <span className="badge">{t('ai_written')}</span>}</p>}
      {r.note?.text && <p>💬 {r.note.text} {r.note.translated && <span className="badge mt" title={r.note.original}>{t('machine_translated')}</span>}</p>}
      <div className="two-col">
        <div>
          <b>{t('reasons')}</b>
          <ul>{(r.reasons || []).map((x, i) => <li key={i}>{x}</li>)}</ul>
          {r.crack && <p className="small muted">📐 {r.crack}</p>}
          {r.visitor_from && <p className="small muted">{t('reported_by_visitor')}: {r.visitor_from}</p>}
        </div>
        <div><RainBar mm={r.rain_24h} /><p className="small muted">72 h: {Math.round(r.rain_72h)} mm · {r.rain_source}</p></div>
      </div>
    </div>
  )
}

function Reports({ d, statuses, reload }) {
  const { t } = useT()
  const [levels, setLevels] = useState(['red', 'amber', 'yellow', 'green'])
  const [closed, setClosed] = useState(false)
  const [open, setOpen] = useState(null)
  const shown = d.reports.filter(r => levels.includes(r.level) && (closed || !['closed', 'fixed'].includes(r.status)))
  const hidden = d.reports.filter(r => ['closed', 'fixed'].includes(r.status)).length
  const setStatus = async (id, status) => { await post(`/api/officer/reports/${id}/status`, { status }); reload() }
  return (
    <>
      <div className="row" style={{ marginBottom: '.6rem' }}>
        <span className="small muted">{t('filter_level')}</span>
        {['red', 'amber', 'yellow', 'green'].map(l => (
          <button key={l} className="chip" aria-pressed={levels.includes(l)}
            onClick={() => setLevels(v => v.includes(l) ? v.filter(x => x !== l) : [...v, l])}><Dot level={l} />{t(`level_${l}`)}</button>))}
        <span className="grow" />
        <label className="switch"><input type="checkbox" checked={closed} onChange={e => setClosed(e.target.checked)} />{t('show_closed')}</label>
      </div>
      {!closed && hidden > 0 && <p className="small muted">🗂️ {hidden} {t('closed_hidden')}</p>}
      {!shown.length && <div className="empty">{t('no_reports')}</div>}
      <table className="table"><tbody>
        {shown.map(r => (<FragmentRow key={r.id} r={r} open={open === r.id} onOpen={() => setOpen(open === r.id ? null : r.id)} statuses={statuses} setStatus={setStatus} />))}
      </tbody></table>
    </>
  )
}

function FragmentRow({ r, open, onOpen, statuses, setStatus }) {
  const { t } = useT()
  return (
    <>
      <tr className={`lv-${r.level}`}>
        <td><b>{r.place}</b><div className="small muted">{t(`level_${r.level}`)} · {r.at} · {r.district} · {Math.round(r.mm)} mm</div></td>
        <td style={{ width: 190 }}>
          <select className="input" value={r.status} aria-label={t('status')} onChange={e => setStatus(r.id, e.target.value)}>
            {statuses.map(s => <option key={s} value={s}>{t(`status_${s}`)}</option>)}
          </select>
        </td>
        <td style={{ width: 120 }}><button className="btn" aria-expanded={open} onClick={onOpen}>{open ? t('web_close') : t('details_open')}</button></td>
      </tr>
      {open && <tr><td colSpan={3} style={{ border: 0, background: 'none', padding: 0 }}><ReportDetails id={r.id} /></td></tr>}
    </>
  )
}

const fill = (text, v) => text.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '')

/* Rain watch list for every DS division (NBRO's 75 / 100 / 150 mm lines). Loads by itself and every 30 min. */
function DivisionWatch({ demo }) {
  const { t, lang } = useT()
  const [d, setD] = useState(null)
  useEffect(() => {
    let live = true
    const load = () => get('/api/officer/rain_divisions', { demo, lang }).then(x => live && setD(x)).catch(() => live && setD({ available: false, rows: [] }))
    load(); const id = setInterval(load, 30 * 60 * 1000)
    return () => { live = false; clearInterval(id) }
  }, [demo, lang])
  const col = { 3: 'red', 2: 'amber', 1: 'yellow' }
  const name = { 3: 'rw_urgent', 2: 'rw_act', 1: 'rw_watch' }
  if (!d) return <p className="muted">{t('web_loading')}</p>
  return (
    <section className="panel" style={{ marginBottom: '1.2rem' }}>
      <h3>🌧️ {t('rw_title')}</h3>
      <p className="small muted" style={{ marginTop: 0 }}>{t(d.mode === 'ditwah' ? 'rw_sub_ditwah' : 'rw_sub')}{d.checked ? ` · ${fill(t('warn_checked'), { t: d.checked })}` : ''}</p>
      {!d.available ? <div className="notice warn"><span className="ico">⚠️</span><div>{t('rw_unavailable')}</div></div> : <>
        {d.mine && <div className={`item lv-${col[d.mine.level] || 'green'}`} style={{ borderWidth: 2 }}>
          <Dot level={col[d.mine.level] || 'green'} /><div className="grow"><h4>📍 {d.mine.ds} · {d.mine.district}</h4>
            <div className="sub">{fill(t(d.mode === 'ditwah' ? 'rw_mm_fell' : 'rw_mm_next'), { mm: d.mine.mm })}{d.mine.level ? ` · ${t(name[d.mine.level])}` : ` · ${t('rw_below')}`}</div></div></div>}
        {!d.rows.length ? <div className="notice info"><span className="ico">☁️</span><div>{fill(t('rw_none'), { n: d.divisions })}</div></div>
          : d.rows.map(x => (
            <div key={`${x.district_en}|${x.ds_en}`} className={`item lv-${col[x.level]}`}>
              <Dot level={col[x.level]} />
              <div className="grow"><h4>{x.ds} <span className="muted small">· {x.district}</span></h4>
                <div className="sub"><b>{t(name[x.level])}</b> · {fill(t(d.mode === 'ditwah' ? 'rw_mm_fell' : 'rw_mm_next'), { mm: x.mm })}
                  {x.open_reports > 0 && <> · ⛰️ {fill(t('rw_open'), { n: x.open_reports })}</>}</div></div>
            </div>))}
      </>}
      <p className="small muted">{t('rw_not_official')}</p>
    </section>
  )
}

function RainTab({ reload, demo }) {
  const { t } = useT()
  const [rows, setRows] = useState(null)
  const [busy, setBusy] = useState(false)
  const check = async () => { setBusy(true); try { setRows(await post('/api/officer/rain_watch')); reload() } catch { setRows([]) } setBusy(false) }
  return (
    <>
      <DivisionWatch demo={demo} />
      <h3>⛰️ {t('rw_spots')}</h3>
      <button className="btn" disabled={busy} onClick={check}>{busy ? t('web_checking') : t('check_forecast')}</button>
      <div style={{ marginTop: '1rem' }}>
        {rows && !rows.length && <div className="notice ok"><span className="ico">☀️</span><div>{t('no_heavy_rain')}</div></div>}
        {rows?.map(p => <div key={p.spot_id} className={`item lv-${p.level}`}><Dot level={p.level} /><div><h4>{p.place}</h4><div className="sub">{t('forecast_24h')}: <b>{Math.round(p.forecast_24h)} mm</b></div></div></div>)}
      </div>
    </>
  )
}

export default function Officer({ officer, demo, meta, tab, setTab }) {
  const { t, lang } = useT()
  const [d, setD] = useState(null)
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [goto, setGoto] = useState(null)        // {kind: 'incident'|'hazard', id}
  const [menu, setMenu] = useState(false)        // phone: side menu open
  useEffect(() => { const k = e => e.key === 'Escape' && setMenu(false); window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [])
  useHashOpen(setGoto)
  const reload = useCallback(() => get('/api/officer/dashboard', { lang }).then(x => { setD(x); setErr('') }).catch(e => setErr(e.status === 401 ? 'login' : t('web_offline'))), [lang])
  useEffect(() => { reload(); const id = setInterval(reload, 30000); return () => clearInterval(id) }, [reload])
  const tabs = [['today', '📋', t('gn_tab_overview')], ['board', '▦', t('gn_tab_board')],
    ['roads', '🚧', `${t('road_queue')}${d ? ` (${d.hazards.length})` : ''}`], ['notices', '📢', t('gn_tab_notices')],
    ['shelters', '🏫', t('gn_tab_shelters')], ['analytics', '📊', t('gn_tab_analytics')],
    ['rain', '🌧️', t('rain_watch')], ['map', '🗺️', t('map_title')]]
  return (
    <div className="dash">
      <nav id="gn-menu" className={`rail${menu ? ' open' : ''}`} aria-label={t('officer_title')}>
        <div className="who"><b>{officer.name}</b>{d?.gn_label}</div>
        {tabs.map(([k, i, label]) => <button key={k} aria-current={tab === k ? 'page' : undefined} onClick={() => { setTab(k); setMenu(false); window.scrollTo(0, 0) }}><span>{i}</span>{label}</button>)}
      </nav>
      {menu && <div className="rail-backdrop" onClick={() => setMenu(false)} />}
      <main>
        <button className="rail-toggle" aria-expanded={menu} aria-controls="gn-menu" onClick={() => setMenu(m => !m)}>
          <span className="burger" aria-hidden="true"><i /><i /><i /></span>
          <span>{t('web_menu')}</span><span className="rt-now">· {(tabs.find(x => x[0] === tab) || tabs[0])[2]}</span>
        </button>
        <section className="dash-hero">
          <Topo />
          <div className="dash-hero-in">
            <div className="row" style={{ alignItems: 'flex-start' }}>
              <div className="grow">
                <p className="kicker">{t('officer_title')} · {d?.gn_label}</p>
                <h1>{t('hello')}, {officer.name}</h1>
                <p className="lede">{t('web_hero_officer')}</p>
              </div>
              <div className="hero-actions"><GotoId onOpen={setGoto} />
                <button className="btn glass" onClick={reload}>↻ {t('web_refresh')}</button></div>
            </div>
            {d && <Metrics m={d.metrics} />}
          </div>
        </section>
        {err && <div className="notice bad">{err === 'login' ? t('sign_out') : err}</div>}
        {!d ? <p className="muted">{t('web_loading')}</p> : <>
          {tab === 'today' && <>
            <NbriBanner />
            <Bulletin b={d.bulletin} reload={reload} />
            <div style={{ marginTop: '.8rem' }}><SituationCard demo={demo} /></div>
            <Today d={d} reload={reload} toast={setMsg} onOpen={setGoto} />
          </>}
          {tab === 'board' && <Board toast={setMsg} onNotice={() => { setTab('notices'); window.scrollTo(0, 0) }} />}
          {tab === 'notices' && <NoticesTab toast={setMsg} />}
          {tab === 'shelters' && <SheltersTab toast={setMsg} />}
          {tab === 'analytics' && <Analytics onOpen={setGoto} />}
          {tab === 'roads' && <RoadBoard toast={setMsg} />}
          {tab === 'rain' && <RainTab reload={reload} demo={demo} />}
          {tab === 'map' && <MapView demo={demo} officer />}
        </>}
      </main>
      {goto?.kind === 'hazard' && <HazardPanel id={goto.id} onClose={() => { setGoto(null); clearHash() }} onChanged={reload} toast={setMsg} />}
      {goto?.kind === 'incident' && <IncidentPanel id={goto.id} onClose={() => { setGoto(null); clearHash() }} onChanged={reload} onMoved={() => {}} toast={setMsg} />}
      <Toast text={msg} onDone={() => setMsg('')} />
    </div>
  )
}

const clearHash = () => { if (location.hash) history.replaceState(null, '', location.pathname + location.search) }

