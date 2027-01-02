import { Ic } from './icons'
import { useCallback, useEffect, useRef, useState } from 'react'
import { get, post, postForm, store } from './api'
import { Dot, NbriBanner, Toast } from './common'
import { Pill } from './ui'
import MapView from './MapView'
import { useT } from './i18n'
import { Analytics, Board, IncidentPanel, NoticesTab, SheltersTab } from './Board'
import { GotoId, HazardPanel, RoadBoard, useHashOpen } from './Roads'
import { SituationCard } from './Citizen2'
import Queue from './Queue'
import SignIns from './SignIns'
import SmsPreview from './SmsPreview'
import Posters from './Posters'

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
    <div className="panel bulletin">
      <div className="row">
        <div className="grow">
          {b.available && b.valid ? <><Ic n="gov" /> <b>{t('nbri_bulletin')}</b> · {b.message_id} · <Dot level="red" /> {b.counts['3']} <Dot level="amber" /> {b.counts['2']} <Dot level="yellow" /> {b.counts['1']} · {t('valid_until')} {b.valid_to}</>
            : b.available ? `${t('bulletin_expired')} (${b.message_id})` : t('bulletin_none')}
        </div>
        <button className="btn" onClick={() => setOpen(!open)}><Ic n="file" /> PDF</button>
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

/* The counts on the Results page. A number takes its colour only when something is waiting there. */
function Metrics({ m }) {
  const { t } = useT()
  return (
    <div className="metrics">
      <div className="m hot"><b>{m.needs_action}</b><span>{t('needs_action')}</span></div>
      {[['red', m.red, 'count_red', 3], ['amber', m.amber, 'count_amber', 2], ['yellow', m.yellow, 'count_yellow', 1]].map(([l, v, k, n]) => (
        <div key={l} className={`m lv-${l}${v ? ' on' : ''}`}><b>{v}</b><span><i>{n}</i>{t(k)}</span></div>))}
      <div className={`m${m.roads ? ' on' : ''}`}><b>{m.roads}</b><span><Ic n="road" />{t('road_queue')}</span></div>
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
  useEffect(() => { get('/api/officer/all_reports', { lang }).then(d => setRows(d.rows)).catch(() => setRows(r => r || [])) }, [lang, stamp])
  if (!rows) return <p className="muted">{t('web_loading')}</p>
  const gns = [...new Set(rows.map(r => r.gn).filter(Boolean))].sort()
  const shown = rows.filter(r => (!f.cat || r.category === f.cat) && (!f.level || r.level === f.level)
    && (!f.gn || r.gn === f.gn) && (!f.ver || r.verification_status === f.ver))
  const sel = (k, all, opts) => (
    <select className="input" value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} aria-label={t(all)}>
      <option value="">{t(all)}</option>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>)
  return (
    <section className="all-reports">
      <h2>{t('all_reports')}</h2>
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
            <span className="ar-cat">{r.category === 'road' ? <Ic n="road" /> : r.category === 'sos' ? <Ic n="sos" /> : r.category === 'assist' ? <Ic n="assist" /> : <Ic n="slope" />} {r.category_text}</span>
            <span className="ar-title">{r.title}<span className="small muted"> · <Ic n="pin" /> {r.place}</span></span>
            <span className={`kc-lv lv-${r.level || 'road'}`}>{r.level ? t(LV_TEXT[r.level]).split(' — ')[0] : (r.severity_text || '—')}{r.manual_needed ? ` · ${t('as_temp')}` : ''}</span>
            <span className="ar-ver">{r.manual_needed ? <b className="ar-manual"><Ic n="warn" /> {t('as_ver_PENDING_MANUAL_REVIEW')}</b>
              : r.assessment_status === 'LEGACY_UNCLASSIFIED' ? t('as_st_LEGACY_UNCLASSIFIED') : r.verification_status ? t(`as_ver_${r.verification_status}`) : ''}</span>
            <span className="ar-at small muted">{r.at}</span>
          </button>))}
      </div>
    </section>)
}

function Sent({ d }) {
  const { t } = useT()
  return (
    <>
      {d.sent.length > 0 && (
        <details className="panel">
          <summary style={{ cursor: 'pointer', fontWeight: 600 }}>{t('messages_sent')} ({d.sent.length})</summary>
          {d.sent.map((b, i) => <div key={i} style={{ marginTop: '.7rem' }}><b>{b.place}</b>
            <ul className="small">{b.messages.map((m, j) => <li key={j}><b>{m.resident}</b> ({m.language}, {m.channel}) — {m.message}</li>)}</ul></div>)}
        </details>
      )}
    </>
  )
}

const fill = (text, v) => text.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '')

/* Rain watch list for every DS division (NBRI's 75 / 100 / 150 mm lines). Loads by itself and every 30 min. */
function DivisionWatch({ demo }) {
  const { t, lang } = useT()
  const [d, setD] = useState(null)
  const [all, setAll] = useState(false)          // worst 12 first; the full list can be 300 rows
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
      <h3 aria-level="2"><Ic n="rain" /> {t('rw_title')}</h3>
      <p className="small muted" style={{ marginTop: 0 }}>{t(d.mode === 'ditwah' ? 'rw_sub_ditwah' : 'rw_sub')}{d.checked ? ` · ${fill(t('warn_checked'), { t: d.checked })}` : ''}</p>
      {!d.available ? <div className="notice warn"><span className="ico"><Ic n="warn" /></span><div>{t('rw_unavailable')}</div></div> : <>
        {d.mine && <div className={`item lv-${col[d.mine.level] || 'green'}`} style={{ borderWidth: 2 }}>
          <Dot level={col[d.mine.level] || 'green'} /><div className="grow"><h4 aria-level="3"><Ic n="pin" /> {d.mine.ds} · {d.mine.district}</h4>
            <div className="sub">{fill(t(d.mode === 'ditwah' ? 'rw_mm_fell' : 'rw_mm_next'), { mm: d.mine.mm })}{d.mine.level ? ` · ${t(name[d.mine.level])}` : ` · ${t('rw_below')}`}</div></div></div>}
        {!d.rows.length ? <div className="notice info"><span className="ico"><Ic n="cloud" /></span><div>{fill(t('rw_none'), { n: d.divisions })}</div></div>
          : (all ? d.rows : d.rows.slice(0, 12)).map(x => (
            <div key={`${x.district_en}|${x.ds_en}`} className={`item lv-${col[x.level]}`}>
              <Dot level={col[x.level]} />
              <div className="grow"><h4 aria-level="3">{x.ds} <span className="muted small">· {x.district}</span></h4>
                <div className="sub"><b>{t(name[x.level])}</b> · {fill(t(d.mode === 'ditwah' ? 'rw_mm_fell' : 'rw_mm_next'), { mm: x.mm })}
                  {x.open_reports > 0 && <> · <Ic n="slope" /> {fill(t('rw_open'), { n: x.open_reports })}</>}</div></div>
            </div>))}
        {!all && d.rows.length > 12 && <button className="btn block" onClick={() => setAll(true)}>{fill(t('show_all_n'), { n: d.rows.length })}</button>}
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
      <h3 aria-level="2"><Ic n="slope" /> {t('rw_spots')}</h3>
      <button className="btn" disabled={busy} onClick={check}>{busy ? t('web_checking') : t('check_forecast')}</button>
      <div style={{ marginTop: '1rem' }}>
        {rows && !rows.length && <div className="notice ok"><span className="ico"><Ic n="sun" /></span><div>{t('no_heavy_rain')}</div></div>}
        {rows?.map(p => <div key={p.spot_id} className={`item lv-${p.level}`}><Dot level={p.level} /><div><h4 aria-level="3">{p.place}</h4><div className="sub">{t('forecast_24h')}: <b>{Math.round(p.forecast_24h)} mm</b></div></div></div>)}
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
  // Every 3 seconds the screen asks "has anything changed?" (a few bytes) and loads the list only when it has.
  const [live, setLive] = useState({ ok: true, at: '' })
  const print = useRef(null)
  useEffect(() => {
    let stop = false, timer
    print.current = null
    const tick = async () => {
      if (!document.hidden) try {
        const { v } = await get('/api/officer/pulse')
        if (stop) return
        if (v !== print.current) { print.current = v; await reload() }
        setLive({ ok: true, at: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) })
      } catch (e) { if (!stop) { setLive(l => ({ ...l, ok: false })); if (e.status === 401) setErr('login') } }
      if (!stop) timer = setTimeout(tick, 3000)
    }
    tick()
    const slow = setInterval(reload, 60000)          // due times and rain change without a new report
    return () => { stop = true; clearTimeout(timer); clearInterval(slow) }
  }, [reload])
  const waiting = d?.metrics.needs_action || 0
  const tabs = [['today', <Ic n="reports" />, t('of_queue'), waiting], ['roads', <Ic n="road" />, t('road_queue'), d?.metrics.roads_new],
    ['map', <Ic n="map" />, t('map_title')], ['board', <Ic n="board" />, t('gn_tab_board')], ['notices', <Ic n="notice" />, t('gn_tab_notices')], ['sms', <Ic n="note" />, t('sm_tab')], ['posters', <Ic n="qr" />, t('po_tab')],
    ['shelters', <Ic n="school" />, t('gn_tab_shelters')], ['rain', <Ic n="rain" />, t('rain_watch')], ['analytics', <Ic n="chart" />, t('of_results')],
    ...(officer.gn === '__all__' ? [['signins', <Ic n="key" />, t('si_tab')]] : [])]
  const now = tabs.find(x => x[0] === tab) || tabs[0]
  const [slim, setSlim] = useState(() => store.get('geocrack_rail_slim', false))
  const fold = () => setSlim(v => { store.set('geocrack_rail_slim', !v); return !v })
  return (
    <div className={`dash${slim ? ' slim' : ''}`}>
      <nav id="gn-menu" className={`rail${menu ? ' open' : ''}`} aria-label={t('officer_title')}>
        <div className="who"><b>{officer.name}</b><span>{d?.gn_label}</span></div>
        {tabs.map(([k, i, label, n]) => (
          <button key={k} title={slim ? label : undefined} aria-label={label} aria-current={tab === k ? 'page' : undefined} onClick={() => { setTab(k); setMenu(false) }}>
            {tab === k && <Pill id="rail" />}{i}<span className="rl">{label}</span>{n > 0 && <span className="rail-n">{n}</span>}</button>))}
        <button className="rail-fold" onClick={fold} aria-label={t('web_menu')} aria-expanded={!slim}><Ic n="panel" /></button>
      </nav>
      {menu && <div className="rail-backdrop" onClick={() => setMenu(false)} />}
      <main>
        <header className={`dash-head${tab === 'today' ? ' slim-head' : ''}`}>
          <div className="grow">
            {tab !== 'today' && <h1>{now[2]}</h1>}
          </div>
          <div className="hero-actions"><GotoId onOpen={setGoto} />
            <button className="btn" onClick={reload} aria-label={t('web_refresh')}><Ic n="refresh" /><span className="hide-md">{t('web_refresh')}</span></button></div>
        </header>
        {err && <div className="notice bad">{err === 'login' ? t('sign_out') : err}</div>}
        {!d ? <p className="muted">{t('web_loading')}</p> : <>
          {tab === 'today' && d.ai_budget?.pct >= 80 && <p className={`notice ${d.ai_budget.photos ? 'warn' : 'bad'}`} role="status"><Ic n="bot" /> <span>{t(d.ai_budget.photos ? 'ab_80' : 'ab_100').replace('{p}', d.ai_budget.pct)}</span></p>}
          {tab === 'today' && <Queue todo={d.todo} live={live} reload={reload} toast={setMsg} onOpen={setGoto} />}
          {tab === 'board' && <Board toast={setMsg} onNotice={() => { setTab('notices') }} />}
          {tab === 'notices' && <NoticesTab toast={setMsg} />}
          {tab === 'sms' && <SmsPreview officer={officer} toast={setMsg} />}
          {tab === 'posters' && <Posters officer={officer} />}
          {tab === 'shelters' && <SheltersTab toast={setMsg} />}
          {tab === 'analytics' && <><Metrics m={d.metrics} /><Analytics onOpen={setGoto} /><AllReports onOpen={setGoto} stamp={d} /><Sent d={d} /></>}
          {tab === 'signins' && officer.gn === '__all__' && <SignIns toast={setMsg} />}
          {tab === 'roads' && <RoadBoard toast={setMsg} />}
          {tab === 'rain' && <><div className="stack"><NbriBanner /><Bulletin b={d.bulletin} reload={reload} /></div><SituationCard demo={demo} /><RainTab reload={reload} demo={demo} /></>}
          {tab === 'map' && <MapView demo={demo} officer />}
        </>}
      </main>
      <nav className="dock officer-dock" aria-label={t('officer_title')}>
        {tabs.slice(0, 3).map(([k, i, label, n]) => (
          <button key={k} aria-current={tab === k && !menu ? 'page' : undefined} onClick={() => { setTab(k); setMenu(false) }}>
            {tab === k && !menu && <Pill id="odock" />}{i}<span>{label}</span>{n > 0 && <em>{n}</em>}</button>))}
        <button aria-expanded={menu} aria-controls="gn-menu" aria-current={menu || tabs.findIndex(x => x[0] === tab) > 2 ? 'page' : undefined} onClick={() => setMenu(m => !m)}><Ic n="more" /><span>{t('of_more')}</span></button>
      </nav>
      {goto?.kind === 'hazard' && <HazardPanel id={goto.id} onClose={() => { setGoto(null); clearHash() }} onChanged={reload} toast={setMsg} />}
      {goto?.kind === 'incident' && <IncidentPanel id={goto.id} onClose={() => { setGoto(null); clearHash() }} onChanged={reload} onMoved={() => {}} toast={setMsg} />}
      <Toast text={msg} onDone={() => setMsg('')} />
    </div>
  )
}

const clearHash = () => { if (location.hash) history.replaceState(history.state, '', location.pathname + location.search) }

