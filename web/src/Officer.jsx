import { useCallback, useEffect, useState } from 'react'
import { get, photoUrl, post, postForm } from './api'
import { Dot, NbriBanner, RainBar, Toast, Topo } from './common'
import MapView from './MapView'
import { useT } from './i18n'

/* One "to do" row; `open` shows its action drawer below the text. */
function TodoRow({ item, children, actions }) {
  return (
    <div className={`item lv-${item.level}`}>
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
  const [safe, setSafe] = useState(a.safe_places[0] || '')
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
      {a.report_id && <a className="btn ghost" href={photoUrl('report', a.report_id)} target="_blank" rel="noreferrer">📷</a>}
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
    <TodoRow item={item} actions={<>
      <button className="btn primary" onClick={() => setOpen(open === 'v' ? null : 'v')}>{t('verify_hazard')}</button>
      <button className="btn" onClick={() => setOpen(open === 'd' ? null : 'd')}>{t('dismiss_alert')}</button>
    </>}>
      {open === 'v' && (
        <div className="drawer">
          {h.has_photo && <img src={photoUrl('hazard', h.id)} alt="" />}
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
          <button className="btn primary" disabled={busy} onClick={auto}>{busy ? t('checking') : t('read_auto')}</button>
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

function Today({ d, reload, toast }) {
  const { t } = useT()
  const remind = async id => { await post(`/api/officer/remind/${encodeURIComponent(id)}`); toast(t('reminder_sent')); reload() }
  const visited = async id => { await post(`/api/officer/reports/${id}/status`, { status: 'visited' }); reload() }
  return (
    <>
      <h2 style={{ margin: '1.6rem 0 .8rem' }}>{t('todo_now')}</h2>
      {!d.todo.length && <div className="notice ok"><span className="ico">✅</span><div>{t('nothing_todo')}</div></div>}
      <div className="todo">
        {d.todo.map(item => {
          if (item.kind === 'alert') return <AlertTodo key={item.id} a={item} reload={reload} toast={toast} />
          if (item.kind === 'road') return <RoadTodo key={item.id} item={item} reload={reload} />
          if (item.kind === 'return') return <ReturnTodo key={item.id} item={item} reload={reload} toast={toast} />
          if (item.kind === 'visit') return <TodoRow key={item.id} item={item} actions={<button className="btn primary" onClick={() => visited(item.id)}>{t('mark_visited')}</button>} />
          if (item.kind === 'overdue') return <TodoRow key={item.id} item={{ ...item, title: `⏰ ${item.title}` }} actions={<button className="btn" disabled={item.reminded} onClick={() => remind(item.id)}>{t('remind_resident')}</button>} />
          return <TodoRow key={`${item.kind}${item.id}`} item={{ ...item, title: `🌧️ ${item.title}` }} />
        })}
      </div>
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
  if (!r) return <div className="details muted">{t('checking')}…</div>
  return (
    <div className="details">
      <div className="photos">
        {r.has_photo && <figure><img src={photoUrl('report', id)} alt="" /><figcaption>{t('latest_photo')} · {r.at}</figcaption></figure>}
        {r.previous && <figure><img src={photoUrl('report', r.previous.id)} alt="" /><figcaption>{t('previous_photo')} · {r.previous.at}</figcaption></figure>}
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

function RoadsTab({ d, reload }) {
  const { t } = useT()
  const [noteFor, setNoteFor] = useState(null)
  const [note, setNote] = useState('')
  const act = async (id, action, body = {}) => { await post(`/api/officer/hazards/${id}/${action}`, body); setNoteFor(null); setNote(''); reload() }
  if (!d.hazards.length) return <div className="notice ok"><span className="ico">✅</span><div>{t('no_hazards')}</div></div>
  return d.hazards.map(h => (
    <div key={h.id} className={`item lv-${h.status === 'cleared' ? 'green' : h.status === 'dismissed' ? 'none' : 'road'}`} style={{ flexWrap: 'wrap' }}>
      <Dot level={h.status === 'cleared' ? 'green' : 'road'} />
      <div className="grow">
        <h4>{h.type}{h.road ? ` · ${h.road}` : ''} · {h.blockage_text}</h4>
        <div className="sub">{h.status_text} · {h.place} · {h.updated} · <a href={h.maps} target="_blank" rel="noreferrer">{t('open_maps')} ↗</a></div>
      </div>
      <div className="row">
        {h.status === 'verified' && <button className="btn" onClick={() => act(h.id, 'clearing')}>{t('start_clearing')}</button>}
        {['verified', 'clearing'].includes(h.status) && <button className="btn primary" onClick={() => setNoteFor(noteFor === h.id ? null : h.id)}>{t('mark_cleared')}</button>}
      </div>
      {noteFor === h.id && (
        <div className="drawer">
          <label className="field"><span>{t('clear_note')}</span><input className="input" value={note} onChange={e => setNote(e.target.value)} /></label>
          <button className="btn primary" onClick={() => act(h.id, 'cleared', { note })}>{t('mark_cleared')}</button>
        </div>
      )}
    </div>
  ))
}

function RainTab({ reload }) {
  const { t } = useT()
  const [rows, setRows] = useState(null)
  const [busy, setBusy] = useState(false)
  const check = async () => { setBusy(true); try { setRows(await post('/api/officer/rain_watch')); reload() } catch { setRows([]) } setBusy(false) }
  return (
    <>
      <button className="btn primary" disabled={busy} onClick={check}>{busy ? t('checking') : t('check_forecast')}</button>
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
  const reload = useCallback(() => get('/api/officer/dashboard', { lang }).then(x => { setD(x); setErr('') }).catch(e => setErr(e.status === 401 ? 'login' : t('web_offline'))), [lang])
  useEffect(() => { reload(); const id = setInterval(reload, 30000); return () => clearInterval(id) }, [reload])
  const tabs = [['today', '📋', t('todo_now')], ['reports', '📍', `${t('all_reports')}${d ? ` (${d.reports.filter(r => !['closed', 'fixed'].includes(r.status)).length})` : ''}`],
    ['roads', '🚧', `${t('road_queue')}${d ? ` (${d.hazards.length})` : ''}`], ['rain', '🌧️', t('rain_watch')], ['map', '🗺️', t('map_title')]]
  return (
    <div className="dash">
      <nav className="rail" aria-label={t('officer_title')}>
        <div className="who"><b>{officer.name}</b>{d?.gn_label}</div>
        {tabs.map(([k, i, label]) => <button key={k} aria-current={tab === k ? 'page' : undefined} onClick={() => setTab(k)}><span>{i}</span>{label}</button>)}
      </nav>
      <main>
        <section className="dash-hero">
          <Topo />
          <div className="dash-hero-in">
            <div className="row" style={{ alignItems: 'flex-start' }}>
              <div className="grow">
                <p className="kicker">{t('officer_title')} · {d?.gn_label}</p>
                <h1>{t('hello')}, {officer.name}</h1>
                <p className="lede">{t('web_hero_officer')}</p>
              </div>
              <button className="btn glass" onClick={reload}>↻ {t('web_refresh')}</button>
            </div>
            {d && <Metrics m={d.metrics} />}
          </div>
        </section>
        {err && <div className="notice bad">{err === 'login' ? t('sign_out') : err}</div>}
        {!d ? <p className="muted">{t('web_loading')}</p> : <>
          {tab === 'today' && <>
            <NbriBanner />
            <Bulletin b={d.bulletin} reload={reload} />
            <Today d={d} reload={reload} toast={setMsg} />
          </>}
          {tab === 'reports' && <Reports d={d} statuses={meta?.statuses || ['new', 'visited', 'monitoring', 'fixed', 'closed']} reload={reload} />}
          {tab === 'roads' && <RoadsTab d={d} reload={reload} />}
          {tab === 'rain' && <RainTab reload={reload} />}
          {tab === 'map' && <MapView demo={demo} officer />}
        </>}
      </main>
      <Toast text={msg} onDone={() => setMsg('')} />
    </div>
  )
}

