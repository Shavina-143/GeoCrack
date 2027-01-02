import { Ic } from './icons'
import { useEffect, useRef, useState } from 'react'
import { captcha, get, linkArea, postForm, store } from './api'
import MapView from './MapView'
import { CallBack, Dot, EmergencyCard, HazardItem, HelpStrip, NbriAlert, PageHead, RainBar, ShareWhatsApp, shrinkPhoto } from './common'
import Drive from './Drive'
import Report from './Report'
import { TrackCard, useMyTrack } from './Tracker'
import { Pill, useNet } from './ui'
import { useT } from './i18n'
import { AssistForm, Notices, Shelters, SituationCard, TripCheck } from './Citizen2'
import { MyReports, Waiting, WherePicker } from './Resident'
import { StayAlerted } from './Stay'

/* {x} placeholders in labels */
export const fill = (text, v) => text.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '')

/* Live numbers for the tiles: rain, wind, river, cyclone, closed roads, NBRI. */
function useConditions(where, demo) {
  const { lang } = useT()
  const { back } = useNet()
  const [c, setC] = useState(null)
  useEffect(() => {
    if (!where) return
    let live = true
    get('/api/conditions', { lat: where.lat, lng: where.lng, lang, demo }).then(x => live && setC(x)).catch(() => live && setC({}))
    return () => { live = false }
  }, [where?.lat, where?.lng, demo, back])
  return c
}

function useNbri(where) {
  const { lang } = useT()
  const { back } = useNet()
  const [n, setN] = useState(null)
  useEffect(() => {
    if (!where?.gn?.district) return
    get('/api/nbri', { lang, district: where.gn.district, ds: where.gn.ds }).then(setN).catch(() => setN({ reachable: false }))
  }, [where?.gn?.district, lang, back])
  return n
}

/* Warnings in effect: official ones that name this place first, then GeoCrack's own forecast alerts. */
export function useWarnings(where, demo) {
  const { lang } = useT()
  const { back } = useNet()
  const [w, setW] = useState(null)
  useEffect(() => {
    if (!where) return
    let live = true, tries = 0, timer = null
    const load = () => get('/api/warnings', { lat: where.lat, lng: where.lng, lang, demo }).then(x => {
      if (!live) return
      setW(x)
      if (x.pending && tries++ < 6) timer = setTimeout(load, 5000)
      else if (x.pending) setW({ ...x, pending: false })       // still not read after 30 s: say so, never "no warnings"
    }).catch(() => live && setW({ here: [], forecast: [], all: [], ok: false }))
    load()
    return () => { live = false; clearTimeout(timer) }
  }, [where?.lat, where?.lng, lang, demo, back])
  return w
}

const ISSUER_KEY = { 'Department of Meteorology': 'src_met', 'Irrigation Department': 'src_irrigation',
  'Disaster Management Centre': 'src_dmc' }
const issuerName = (issuer, t) => (ISSUER_KEY[issuer] ? t(ISSUER_KEY[issuer]) : issuer)
const HAZ_ICON = { heavy_rain: <Ic n="rain" />, flood: <Ic n="flood" />, cyclone: <Ic n="cyclone" />, strong_wind: <Ic n="wind" />, lightning: <Ic n="lightning" />, landslide: <Ic n="slope" />, marine: <Ic n="sea" /> }

export function WarningCard({ w }) {
  const { t } = useT()
  return (
    <article className={`warn-card lvl-${w.level}${w.official ? '' : ' forecast'}`}>
      <div className="warn-ico" aria-hidden="true">{HAZ_ICON[w.hazard] || <Ic n="warn" />}</div>
      <div className="grow">
        <div className="warn-tags">
          <span className="warn-level">{t(`lvl_${w.level}`)}</span>
          <span className="warn-kind">{w.official ? (w.demo ? t('warn_demo_tag') : <><Ic n="ok" /> {t('warn_official_tag')}</>) : w.source === 'GDACS' ? t('warn_gdacs_tag') : t('warn_forecast_tag')}</span>
        </div>
        <h3 aria-level="2">{w.title}</h3>
        <p className="warn-summary">{w.summary}</p>
        {w.advice?.length > 0 && <details className="warn-advice"><summary>{t('warn_advice')}</summary>
          <ul>{w.advice.map((a, i) => <li key={i}>{a}</li>)}</ul></details>}
        <div className="warn-meta small">
          {w.issuer && <span><Ic n="gov" /> {issuerName(w.issuer, t)}</span>}
          {w.areas_text && <span><Ic n="pin" /> {w.areas_text}</span>}
          {w.valid_until && <span><Ic n="clock" /> {t('warn_valid_until')} {w.valid_until}</span>}
          {w.source_url && <a href={w.source_url} target="_blank" rel="noreferrer">{t('roads_source')}: {w.source || 'link'} <Ic n="out" /></a>}
        </div>
      </div>
    </article>
  )
}

function useWarningNotifications(w) {
  const { t } = useT()
  useEffect(() => {
    if (!w?.here?.length || !window.Notification || Notification.permission !== 'granted') return
    w.here.forEach(x => {
      const key = `geocrack_warn_${x.id}`
      if (store.get(key)) return
      store.set(key, true)
      try { new Notification(`GeoCrack: ${t(`lvl_${x.level}`)}`, { body: x.title, icon: '/icon-192.png?v=3', tag: key }) } catch {}
    })
  }, [w])
}

function OfficialStatus({ w }) {
  const { t } = useT()
  if (w.ok) return null
  if (w.pending) return <p className="small muted"><Ic n="wait" /> {t('warn_checking')}</p>
  return <p className="small muted">{t('warn_search_off')}{' '}
    <a href="https://meteo.gov.lk" target="_blank" rel="noreferrer">meteo.gov.lk <Ic n="out" /></a></p>
}

export function WarningsHere({ where, demo, go, filter, limit, skipForecast, quietWhenEmpty }) {
  const { t } = useT()
  const w = useWarnings(where, demo)
  const [more, setMore] = useState(false)
  useWarningNotifications(w)
  if (!w) return null
  const keep = x => !filter || filter.includes(x.hazard)
  const here = w.here.filter(keep), fc = skipForecast ? [] : w.forecast.filter(keep)
  if (quietWhenEmpty && w.ok && !here.length && !fc.length) return null      // the status card already says "no warning"
  return (
    <section className="warnings" aria-label={t('warn_title_here')}>
      <div className="row"><h2 className="grow"><Ic n="warn" /> {t('warn_title_here')}</h2>
        {go && <button className="btn ghost small" onClick={() => go('warnings')}>{t('warn_all')} ›</button>}</div>
      <OfficialStatus w={w} />
      {!here.length && !quietWhenEmpty && <div className="notice info"><span className="ico"><Ic n="gov" /></span><div>{t('warn_none_here')}</div></div>}
      {[...here, ...fc].slice(0, more || !limit ? 99 : limit).map(x => <WarningCard key={x.id} w={x} />)}
      {limit && !more && here.length + fc.length > limit &&
        <button className="btn" onClick={() => setMore(true)}>+ {fill(t('warn_more'), { n: here.length + fc.length - limit })}</button>}
    </section>
  )
}

function AllWarnings({ w: where, demo, onBack }) {
  const { t } = useT()
  const w = useWarnings(where, demo)
  return (
    <Shell title={t('warn_all')} sub={w?.checked ? fill(t('warn_checked'), { t: w.checked }) : ''} onBack={onBack}>
      {!w ? <p className="muted">{t('web_loading')}</p> : <>
        {!w.ok && <div className="notice warn"><span className="ico"><Ic n="gov" /></span><div><OfficialStatus w={w} /></div></div>}
        {w.ok && !w.all.length && <div className="empty">{t('warn_none_all')}</div>}
        {w.all.map(x => <WarningCard key={x.id} w={x} />)}
      </>}
      <OfficialNote which={['met', 'irrigation', 'dmc']} />
    </Shell>
  )
}

function useTileStatus(where, demo) {
  const { lang } = useT()
  const [s, setS] = useState(null)
  useEffect(() => {
    if (!where) return
    get('/api/tile_status', { lat: where.lat, lng: where.lng, lang, demo }).then(setS).catch(() => {})
  }, [where?.lat, where?.lng, lang, demo])
  return s
}

/* The home page answers two questions in order: is there danger here, and what do I do now.
   Never says "safe": the lowest message is "no warnings, keep watching". If nothing could be checked, it says so. */
function HomeWarning({ w, demo, go, c, n }) {
  const { t } = useT()
  const wr = useWarnings(w.where, demo)
  const [change, setChange] = useState(false)
  const gave = useRef(w.where?.key)
  useEffect(() => { if (w.where && w.where.key !== gave.current) { gave.current = w.where.key; setChange(false) } }, [w.where?.key])
  if (!w.where && !w.pending && w.locState !== 'wait') return (
    <section className="now lv-none"><p className="now-do"><Ic n="pin" /> {t('hm_no_place')}</p><WherePicker w={w} compact quiet /></section>)
  const r = c?.rain
  const here = wr?.here || []
  const rainLv = !r ? 0 : r.rain_past_24h >= 150 ? 3 : r.rain_past_24h >= 100 ? 2 : r.rain_past_24h >= 75 ? 1 : 0
  const nbriLv = n?.your_district_warned ? Math.min(3, n.ds_level || 1) : 0
  const offLv = Math.max(0, ...here.map(x => LV_RANK[x.level] || 0))
  const lvl = Math.max(rainLv, nbriLv, offLv)
  const place = (w.where?.gn_line || w.lastWhere?.gn_line || '').split(' · ')[0]
  const loading = !w.where || !wr || c === null || (n === null && !!w.where.gn?.district) || (!lvl && !!wr.pending)      // still being fetched
  const unknown = !loading && !lvl && (!wr.ok || n?.reachable === false)      // never "no warnings" when one source could not be read
  const first = here.find(x => (LV_RANK[x.level] || 0) === lvl)
  const title = loading ? t('web_loading') : unknown ? t('home_unknown') : lvl ? t(`hub_lv_${lvl}`) : fill(t('home_none'), { p: place })
  const why = lvl ? (nbriLv === lvl ? fill(t('hub_r_nbri'), { d: n.your_district }) : first ? first.title : fill(t('hub_r_rain'), { mm: Math.round(r?.rain_past_24h || 0), n: rainLv, line: [null, 75, 100, 150][rainLv] })) : ''
  const isDemo = lvl && nbriLv !== lvl && (first ? first.demo : r?.rain_mode === 'ditwah')
  const tone = loading || unknown || !lvl ? 'none' : LV_NAME[lvl]
  return (
    <section className={`now lv-${tone}`} aria-live="polite">
      <p className="now-top">{lvl && !loading ? <b><Ic n={lvl === 3 ? 'sos' : 'warn'} size={24} /> {t(`lvl_${LV_NAME[lvl]}`)}</b> : <b><Ic n={loading ? 'wait' : unknown ? 'ask' : 'eye'} size={24} /> {t('tile_hazard')}</b>}
        {!!isDemo && <em>{first ? t('warn_demo_tag') : t('demo_ditwah_short')}</em>}</p>
      <h1>{title}</h1>
      {why && <p className="now-why">{why}</p>}
      {!loading && <p className="now-do"><Ic n={lvl === 3 ? 'walk' : 'ok'} /> <span><b>{t('hm_do')}: </b>{t(unknown ? 'hm_do_unknown' : `hm_do_${lvl}`)}</span></p>}
      <div className="now-foot">
        <button className="btn" onClick={() => go('hazard')}><Ic n="rain" /> {t('hm_details')}</button>
        {lvl === 3 && <a className="btn" href="tel:117"><Ic n="phone" /> 117</a>}
      </div>
      <button className="now-place" aria-expanded={change} onClick={() => setChange(x => !x)}><Ic n="pin" /> <span>{place}</span> <u>{t('hm_change_place')}</u></button>
      {change && <WherePicker w={w} compact />}
    </section>)
}

export function ResidentHome({ user, w, demo, go }) {
  const { t } = useT()
  const c = useConditions(w.where, demo)
  const n = useNbri(w.where)
  const st = useTileStatus(w.where, demo)
  const mine = useMyTrack(0)
  const latest = mine?.[0]
  const row = (k, icon, label, sub) => (
    <button key={k} className="go-row" onClick={() => go(k)}><Ic n={icon} size={24} /><span><b>{t(label)}</b>{sub && <small>{sub}</small>}</span><Ic n="chevron" /></button>)
  return (
    <div className="page home">
      <div className="home-main">
        <HomeWarning w={w} demo={demo} go={go} c={c} n={n} />
        <button className="report-cta" onClick={() => go('report')}>
          <span className="cta-ic"><Ic n="camera" size={34} /></span><span><strong>{t('hm_report')}</strong><span>{t('hm_report_sub')}</span></span></button>
        <Waiting />
        {latest && <section><div className="group-row"><h2 className="group-h">{t('hm_latest')}</h2>
          {mine.length > 1 && <button className="linkish" onClick={() => go('reports')}>{t('hm_all_mine')}</button>}</div>
          <TrackCard r={latest} /></section>}
      </div>
      <div className="home-side">
        <div className="go-list">
          {row('drive', 'car', 'hm_drive', t('hm_drive_sub'))}
          {row('map', 'map', 'hm_map', t('hm_map_sub'))}
          {row('closed', 'closed', 'tile_closed', st ? fill(t('tile_closed_n'), { n: st.roads }) : '')}
        </div>
        <h2 className="group-h">{t('hm_more')}</h2>
        <div className="go-list">
          {row('assist', 'assist', 'tile_assist')}
          {row('help', 'hospital', 'tile_help')}
          {row('notices', 'notice', 'tile_notices', st?.notices ? String(st.notices) : '')}
          {row('trip', 'trip', 'tile_trip')}
        </div>
        <ShareWhatsApp code={w.where?.gn?.gn_code} label={t('po_tell')} className="btn big share-btn" />
        <StayAlerted where={w.where} />
      </div>
    </div>
  )
}

function Shell({ title, sub, onBack, children, tone }) {
  const { t } = useT()
  return (
    <div className={`page screen${tone ? ` screen-${tone}` : ''}`}>
      <PageHead title={title} sub={sub} onBack={onBack} back={t('web_back')} />
      <div className="page-body">{children}</div>
    </div>
  )
}

function OfficialNote({ which = [], gov }) {
  const { t } = useT()
  const links = { met: ['src_met', 'https://meteo.gov.lk'], irrigation: ['src_irrigation', 'https://www.irrigation.gov.lk'],
    dmc: ['src_dmc', 'https://www.dmc.gov.lk'], gdacs: ['GDACS', 'https://www.gdacs.org'] }
  return (
    <p className="small muted official">{t(gov ? 'gov_check_here' : 'cond_not_official')}{' '}
      {which.map((k, i) => <span key={k}>{i ? ' · ' : ''}<a href={links[k][1]} target="_blank" rel="noreferrer">{t(links[k][0])} <Ic n="out" /></a></span>)}
    </p>
  )
}

/* ---------- Emergency ---------- */
function SosScreen({ w, onBack }) {
  const { t, lang } = useT()
  const [photo, setPhoto] = useState(null)
  const [state, setState] = useState('ask')         // ask -> sending -> sent | offline
  const [res, setRes] = useState(null)
  const [phone, setPhone] = useState('')
  const where = w.where
  useEffect(() => { if (!w.where && !w.pending) w.locate() }, [])       // the phone looks for the place by itself; one tap then sends
  const send = async () => {
    setState('sending')
    const f = new FormData()
    if (photo) f.append('photo', photo)
    f.append('lang', lang)
    if (where?.src === 'demo') f.append('spot_id', where.spot_id)
    f.append('lat', where.lat); f.append('lng', where.lng); f.append('address', where.address || '')
    f.append('contact_phone', phone); f.append('recaptcha', await captcha('sos'))
    try { setRes(await postForm('/api/sos', f)); setState('sent') } catch { setState('offline') }
  }
  const smsBody = `GeoCrack EMERGENCY: ground moving at ${where?.gn_line || ''} (${where?.lat?.toFixed(5)}, ${where?.lng?.toFixed(5)}).`
  return (
    <Shell title={t(state === 'sent' || state === 'offline' ? 'tile_sos' : 'sos_title')} sub={state === 'sent' || state === 'offline' ? '' : t('sos_sub')} onBack={onBack} tone="sos">
      {state === 'ask' || state === 'sending' ? (
        <div className="panel sos-panel">
          {!w.lastWhere && <WherePicker w={w} compact quiet />}
          <button className="emergency" disabled={!where || state === 'sending'} onClick={send}>
            <Ic n="sos" size={34} /><span><strong>{state === 'sending' ? t('web_sending') : t('sos_send')}</strong></span>
          </button>
          {where && <p className="sos-to"><Ic n="pin" /> <span>{t('sent_to_gn')}: <b>{(where.gn_line || '').split(' · ')[0]}</b></span></p>}
          <p className="sos-warn"><Ic n="warn" /> {t('sos_no_photo')}</p>
          <CallBack value={phone} onChange={setPhone} />
          <a className="btn call big-call" href="tel:117"><Ic n="phone" /> {t('sos_call')}</a>
          <label className="btn gallery-btn">
            <Ic n="image" /> {photo ? `✓ ${photo.name.slice(0, 24)}` : t('sos_add_photo')}
            <input type="file" accept="image/*" hidden onChange={async e => { const f = e.target.files?.[0]; setPhoto(f ? await shrinkPhoto(f) : null) }} />
          </label>
          {w.lastWhere && <WherePicker w={w} compact />}
        </div>
      ) : (
        <div className="stack">
          {state === 'sent'
            ? <div className="notice ok big"><span className="ico"><Ic n="ok" /></span><div><b>{t('sos_sent')}</b>
              <div>{fill(t('sos_sent_sub'), { gn: res?.gn_line || '' })}</div></div></div>
            : <div className="notice bad big"><span className="ico"><Ic n="signal" /></span><div><b>{t('sos_offline')}</b></div></div>}
          <div className="panel sos-do">
            <h3 aria-level="2">{t('sos_do_title')}</h3>
            <ol>{['sos_do_1', 'sos_do_2', 'sos_do_3'].map(k => <li key={k}>{t(k)}</li>)}</ol>
            <div className="calls">
              <a className="btn call big-call" href="tel:117"><Ic n="phone" /> {t('sos_call')}</a>
              {state === 'offline' && <a className="btn" href={`sms:?body=${encodeURIComponent(smsBody)}`}><Ic n="send" /> {t('send_sms')}</a>}
            </div>
          </div>
          {res?.safe_places?.length > 0 && <div className="panel"><h3 aria-level="2"><Ic n="school" /> {t('sos_safe')}</h3><ul>{res.safe_places.map(p => <li key={p}>{p}</li>)}</ul></div>}
          <EmergencyCard hospitals={res?.hospitals} />
        </div>
      )}
    </Shell>
  )
}

/* ---------- Hazard Hub: landslide & rain, flood, storm & cyclone on one screen ----------
   The highest active level is shown first. Levels come only from official warnings, NBRI and NBRI's
   rain lines (75 / 100 / 150 mm); the hub never raises a level on its own. */
const LV_RANK = { advisory: 0, yellow: 1, amber: 2, red: 3 }
const LV_NAME = ['green', 'yellow', 'amber', 'red']
const HUB_TABS = [
  ['landslide', <Ic n="slope" />, 'hub_tab_landslide', ['landslide', 'heavy_rain']],
  ['flood', <Ic n="flood" />, 'hub_tab_flood', ['flood']],
  ['storm', <Ic n="cyclone" />, 'hub_tab_storm', ['cyclone', 'strong_wind', 'lightning']],
]

function HourlyChart({ rain = [], gust = [] }) {
  const { t } = useT()
  if (!rain.length) return null
  const W = 480, H = 140, pad = 22, n = rain.length, bw = (W - pad * 2) / n
  const rMax = Math.max(10, ...rain), gMax = Math.max(80, ...gust)
  const y = (v, m) => H - pad - (v / m) * (H - pad * 2)
  const line = gust.map((g, i) => `${i ? 'L' : 'M'}${pad + bw * i + bw / 2},${y(g, gMax)}`).join(' ')
  return (
    <div className="panel">
      <h3 aria-level="2">{t('hub_hourly')}</h3>
      <svg viewBox={`0 0 ${W} ${H}`} className="hourly" role="img" aria-label={t('hub_hourly')}>
        <line x1={pad} x2={W - pad} y1={H - pad} y2={H - pad} className="axis" />
        {rain.map((mm, i) => <rect key={i} x={pad + bw * i + 1} y={y(mm, rMax)} width={bw - 2} height={H - pad - y(mm, rMax)}
          className="rain-bar"><title>{`+${i + 1} h: ${mm} mm`}</title></rect>)}
        {gust.length > 0 && <path d={line} className="gust-line" />}
        <text x={pad} y={H - 6} className="tick">{t('now')}</text>
        <text x={W / 2} y={H - 6} className="tick" textAnchor="middle">+12 h</text>
        <text x={W - pad} y={H - 6} className="tick" textAnchor="end">+24 h</text>
        <text x={pad} y={14} className="tick">{Math.round(rMax)} mm</text>
        {gust.length > 0 && <text x={W - pad} y={14} className="tick gust" textAnchor="end">{Math.round(gMax)} km/h</text>}
      </svg>
      <div className="legend small muted"><span><i className="sw rain" /> {t('hub_legend_rain')}</span>
        {gust.length > 0 && <span><i className="sw gust" /> {t('hub_legend_wind')}</span>}</div>
    </div>
  )
}

function WindBar({ kmh = 0 }) {
  const { t } = useT()
  const top = 120
  const colour = kmh >= 80 ? 'var(--red)' : kmh >= 60 ? 'var(--amber)' : 'var(--rain)'
  return (
    <div>
      <div className="small muted">{t('wind_scale')}</div>
      <div className="rain-mm" style={{ color: colour }}>{Math.round(kmh)} km/h</div>
      <div className="rainbar" role="img" aria-label={`${Math.round(kmh)} km/h`}>
        <div className="fill" style={{ width: `${Math.min(kmh, top) / top * 100}%`, background: colour }} />
        {[[60, 'var(--amber)'], [80, 'var(--red)']].map(([v, c]) =>
          <span key={v} className="mark" style={{ left: `${v / top * 100}%`, color: c }}>{v}</span>)}
      </div>
      <div className="small muted">{t('wind_lines')}</div>
    </div>
  )
}

function HazardHub({ w, demo, onBack, go, initial = 'landslide' }) {
  const { t } = useT()
  const c = useConditions(w.where, demo)
  const n = useNbri(w.where)
  const wr = useWarnings(w.where, demo)
  const { off } = useNet()
  const st = useTileStatus(w.where, demo)
  const [tab, setTab] = useState(initial === 'auto' ? 'landslide' : initial)
  const [picked, setPicked] = useState(initial !== 'auto')
  const r = c?.rain
  const here = wr?.here || []
  const rainLv = !r ? 0 : r.rain_past_24h >= 150 ? 3 : r.rain_past_24h >= 100 ? 2 : r.rain_past_24h >= 75 ? 1 : 0
  const nbriLv = n?.your_district_warned ? Math.min(3, n.ds_level || 1) : 0
  const officialLv = kinds => Math.max(0, ...here.filter(x => kinds.includes(x.hazard)).map(x => LV_RANK[x.level] || 0))
  const lv = {
    landslide: Math.max(nbriLv, rainLv, officialLv(HUB_TABS[0][3])),
    flood: officialLv(HUB_TABS[1][3]),
    storm: officialLv(HUB_TABS[2][3]),
  }
  const overall = Math.max(lv.landslide, lv.flood, lv.storm)
  // "No warning" is only said when the warnings really were read for a chosen place.
  const head = overall ? `hub_lv_${overall}` : !w.where ? (off ? 'home_unknown' : 'hm_no_place') : !wr || wr.pending ? 'web_loading' : !wr.ok || n?.reachable === false ? 'home_unknown' : 'hub_lv_0'
  const top = overall ? HUB_TABS.find(([k]) => lv[k] === overall)[0] : null
  // Opened from the home tile: show the most serious hazard first, until the person picks a tab.
  useEffect(() => { if (!picked && top && top !== tab) setTab(top) }, [top, picked])
  const line = [null, 75, 100, 150][rainLv]
  const reasons = [
    ...here.map(x => `${t(`haz_${x.hazard}`)}: ${x.title}${x.issuer ? ` – ${issuerName(x.issuer, t)}` : ''}${x.valid_until ? ` (${t('warn_valid_until')} ${x.valid_until})` : ''}${x.demo ? ` · ${t('warn_demo_tag')}` : ''}`),
    nbriLv ? fill(t('hub_r_nbri'), { d: n.your_district }) : null,
    rainLv ? `${fill(t('hub_r_rain'), { mm: Math.round(r.rain_past_24h), n: rainLv, line })}${r.rain_mode === 'ditwah' ? ` · ${t('demo_ditwah_short')}` : ''}` : null,
  ].filter(Boolean)
  const compound = overall > 0 && (rainLv || nbriLv || here.some(x => ['heavy_rain', 'cyclone', 'flood', 'strong_wind', 'lightning'].includes(x.hazard)))
  const sea = (wr?.all || []).filter(x => x.hazard === 'marine')
  const [, , , kinds] = HUB_TABS.find(([k]) => k === tab)
  const sub = [w.where?.gn_line, wr?.checked ? fill(t('warn_checked'), { t: wr.checked }) : ''].filter(Boolean).join(' · ')
  return (
    <Shell title={t('hub_title')} sub={sub} onBack={onBack}>
      <section className={`hub-status lv-${overall ? LV_NAME[overall] : 'none'}`} role="status" aria-live="polite">
        <div className="hub-status-head"><span className="hub-num">{overall || <Ic n="gov" />}</span>
          <h2>{t(head)}</h2></div>
        {reasons.length > 0 && <ul className="hub-reasons">{reasons.map((x, i) => <li key={i}>{x}</li>)}</ul>}
        {wr && !wr.ok && <OfficialStatus w={wr} />}
        {compound && <p className="hub-compound">{t('hub_compound')}{' '}
          <button className="btn small" onClick={() => go('report')}><Ic n="slope" /> {t('tile_crack')}</button></p>}
      </section>

      <div className="hub-grid">
        <div className="hub-tile"><div className="k"><Ic n="rain" /> {t('hub_t_rain24')}</div>
          <div className="v">{r ? <>{Math.round(r.rain_past_24h)} <small>mm</small>{r.rain_mode === 'ditwah' && <small> <Ic n="demo" /></small>}</> : '–'}</div>
          <div className="s">{r ? (r.rain_mode === 'ditwah' ? t('demo_ditwah_short') : fill(t('hub_rain_next'), { mm: Math.round(r.rain_next_24h) })) : ''}</div></div>
        <div className="hub-tile"><div className="k"><Ic n="wind" /> {t('wind_gust')}</div>
          <div className="v">{r ? <>{Math.round(r.gust_max_24h)} <small>km/h</small></> : '–'}</div>
          <div className="s">{t('rain_next')}</div></div>
        <div className="hub-tile"><div className="k"><Ic n="gov" /> {t('hub_t_official')}</div>
          <div className="v">{wr ? here.length + (nbriLv ? 1 : 0) : '–'}</div>
          <div className="s">{(w.where?.gn_line || '').split(' · ').pop()}</div></div>
        <button className="hub-tile link" onClick={() => go('closed')}><div className="k"><Ic n="slope" /> {t('hub_t_cracks')}</div>
          <div className="v">{st ? st.cracks_here ?? 0 : '–'}</div>
          <div className="s">{st ? fill(t('hub_roads_n'), { n: st.roads ?? 0 }) : ''}</div></button>
      </div>

      <SituationCard where={w.where} demo={demo} />

      <div className="hub-tabs" role="tablist">
        {HUB_TABS.map(([k, icon, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} className={`hub-tab lv-${lv[k] ? LV_NAME[lv[k]] : 'none'}${tab === k ? ' on' : ''}`}
            onClick={() => { setTab(k); setPicked(true) }}>
            {tab === k && <Pill id="hub" />}{icon} <span>{t(label)}</span>{lv[k] > 0 && <i className="hub-pip">{lv[k]}</i>}
            {top === k && <span className="hub-top">{t('hub_highest')}</span>}
          </button>))}
      </div>

      <h3 aria-level="2" className="hub-sec">{t('hub_here_now')}</h3>
      {tab === 'landslide' && (r ? <div className="panel"><RainBar mm={r.rain_past_24h} />
          <div className={`small ${r.rain_mode === 'ditwah' ? 'demo-note' : 'muted'}`}>{r.rain_mode === 'ditwah' ? <><Ic n="demo" /> {t('rain_demo_ditwah')}</> : t('rain_past')}</div></div>
        : c && <div className="empty">{t('map_rain_unavailable')}</div>)}
      {tab === 'flood' && <div className="notice info"><span className="ico"><Ic n="flood" /></span><div>{t('hub_rivers')}{' '}
        <a href="https://www.irrigation.gov.lk" target="_blank" rel="noreferrer">{t('src_irrigation')} <Ic n="out" /></a></div></div>}
      {tab === 'storm' && (r ? <div className="panel"><WindBar kmh={r.gust_max_24h} /></div>
        : c && <div className="empty">{t('map_rain_unavailable')}</div>)}

      <h3 aria-level="2" className="hub-sec">{t('hub_official_box')}</h3>
      {tab === 'landslide' && <NbriAlert district={w.where?.gn?.district} ds={w.where?.gn?.ds || ''} />}
      <WarningsHere where={w.where} demo={demo} filter={kinds} go={onBack} skipForecast quietWhenEmpty />
      {tab === 'storm' && sea.length > 0 && <section className="warnings"><h2><Ic n="sea" /> {t('hub_sea')}</h2>{sea.map(x => <WarningCard key={x.id} w={x} />)}</section>}
      {wr && tab !== 'landslide' && !here.some(x => kinds.includes(x.hazard)) && !(tab === 'storm' && sea.length) &&
        <p className="none-line">{t(tab === 'flood' ? 'none_flood' : 'none_storm')}</p>}

      {r && (Math.max(0, ...(r.hourly_next || [])) >= 0.5 || Math.max(0, ...(r.gust_hourly_next || [])) >= 40) &&
        <HourlyChart rain={r.hourly_next || []} gust={r.gust_hourly_next || []} />}
      <button className="btn tremor-btn" onClick={() => go('tremor')}><Ic n="tremor" /> {t('tr_hub_btn')}</button>
      <OfficialNote which={tab === 'flood' ? ['irrigation', 'dmc', 'met'] : tab === 'storm' ? ['met', 'dmc'] : ['met', 'dmc']} gov />
    </Shell>
  )
}

/* ---------- Rain ---------- */
function RainScreen({ w, demo, onBack }) {
  const { t } = useT()
  const c = useConditions(w.where, demo)
  const r = c?.rain
  return (
    <Shell title={t('rain_title')} sub={w.where?.gn_line} onBack={onBack}>
      <WarningsHere where={w.where} demo={demo} filter={['heavy_rain', 'strong_wind', 'lightning']} go={onBack} />
      {!c ? <div className="panel muted">{t('web_loading')}</div> : !r ? <div className="empty">{t('map_rain_unavailable')}</div> : <>
        <div className="panel"><RainBar mm={r.rain_past_24h} /><div className="small muted">{t('rain_past')}</div></div>
        <div className="stat-row">
          <div className="stat"><div className="v">{Math.round(r.rain_next_24h)} <small>mm</small></div><div className="k">{t('rain_next')}</div></div>
          <div className="stat"><div className="v">{Math.round(r.rain_next_48h)} <small>mm</small></div><div className="k">{t('rain_next48')}</div></div>
          <div className="stat"><div className="v">{Math.round(r.gust_max_24h)} <small>km/h</small></div><div className="k">{t('wind_gust')}</div></div>
        </div>
        <div className="panel">
          <h3 aria-level="2">{t('rain_hourly')}</h3>
          <div className="bars" role="img" aria-label={t('rain_hourly')}>
            {r.hourly_next.map((mm, i) => <span key={i} style={{ height: `${Math.min(100, mm * 6 + 2)}%` }} title={`${mm} mm`} />)}
          </div>
          <div className="bars-axis small muted"><span>{t('now')}</span><span>+12 h</span><span>+24 h</span></div>
        </div>
        {r.gust_max_24h >= 50 && <div className="notice warn"><span className="ico"><Ic n="wind" /></span><div>{t('wind_strong')}</div></div>}
        <OfficialNote which={['met']} />
      </>}
    </Shell>
  )
}

/* ---------- Flood ---------- */
function FloodScreen({ w, demo, onBack }) {
  const { t } = useT()
  const c = useConditions(w.where, demo)
  const f = c?.flood
  const tone = { high: 'bad', raised: 'warn', normal: 'info' }
  return (
    <Shell title={t('flood_title')} sub={t('flood_sub')} onBack={onBack}>
      <WarningsHere where={w.where} demo={demo} filter={['flood']} go={onBack} skipForecast />
      <SituationCard where={w.where} demo={demo} />
      <button className="btn" style={{ marginTop: '1rem' }} onClick={() => onBack('report')}><Ic n="road" /> {t('roads_report')}</button>
      <OfficialNote which={['irrigation', 'dmc', 'met']} gov />
    </Shell>
  )
}

/* ---------- Cyclone ---------- */
function CycloneScreen({ w, demo, onBack }) {
  const { t } = useT()
  const c = useConditions(w.where, demo)
  const tc = c?.cyclone
  const tone = { Red: 'bad', Orange: 'warn', Green: 'info' }
  return (
    <Shell title={t('cyc_title')} sub={t('cyc_sub')} onBack={onBack}>
      <WarningsHere where={w.where} demo={demo} filter={['cyclone', 'strong_wind']} go={onBack} skipForecast />
      <SituationCard where={w.where} demo={demo} />
      <OfficialNote which={['met', 'dmc']} gov />
    </Shell>
  )
}

/* ---------- Closed roads ---------- */
function ClosedRoadsScreen({ w, onBack }) {
  const { t, lang } = useT()
  const { back } = useNet()
  const [d, setD] = useState(null)
  const district = w.where?.gn?.district || ''
  useEffect(() => {
    get('/api/closed_roads', { lang, district, lat: w.where?.lat, lng: w.where?.lng }).then(setD).catch(() => setD({ failed: true, verified: [], news: [], news_ok: false }))
  }, [lang, district, back])
  return (
    <Shell title={t('roads_title')} sub={w.where?.gn_line} onBack={onBack}>
      <button className="btn primary" onClick={() => onBack('report')}><Ic n="road" /> {t('roads_report')}</button>
      <p className="small muted" style={{ marginTop: '.8rem' }}><Ic n="pin" /> {t('roads_all')}</p>
      <h3 aria-level="2" className="sub-h"><Ic n="ok" /> {t('roads_verified')}</h3>
      {!d ? <p className="muted">{t('web_loading')}</p> : !d.verified.length ? <div className="empty">{t(d.failed ? 'list_unknown' : 'no_road_alerts')}</div>
        : d.verified.map(h => <HazardItem key={h.id} h={h} />)}
      <h3 aria-level="2" className="sub-h"><Ic n="news" /> {t('roads_news')}</h3>
      {d && !d.news_ok && <div className="notice warn small"><span className="ico"><Ic n="news" /></span><div>{t('roads_news_off')}</div></div>}
      {d && d.news_ok && !d.news.length && <div className="empty">{t('roads_news_none_all')}</div>}
      {d?.news.map(n => (
        <div key={n.id} className="item lv-amber">
          <Dot level="amber" icon="road" />
          <div className="grow">
            <h4 aria-level="3">{n.road} {n.here && <span className="badge"><Ic n="pin" /> {t('roads_your_district')}</span>}</h4>
            <div className="sub">{n.cause_text} · {n.status_text} · {n.place}{n.date ? ` · ${n.date}` : ''}</div>
            <div className="lines">{n.title}</div>
            <a className="small" href={n.source_url} target="_blank" rel="noreferrer">{t('roads_source')}: {n.source || 'link'} <Ic n="out" /></a>
          </div>
          <span className="badge mt">{t('roads_unverified')}</span>
        </div>
      ))}
    </Shell>
  )
}

/* ---------- screens router ---------- */
export function ResidentScreen({ screen, user, w, demo, meta, go, onSignUp }) {
  const { t } = useT()
  const back = to => go(typeof to === 'string' ? to : 'home')
  const [sent, setSent] = useState(0)
  switch (screen) {
    case 'sos': return <SosScreen w={w} onBack={back} />
    case 'report': case 'report2': case 'report3':
      return <Report step={Number(screen.slice(6)) || 1} go={go} w={w} demo={demo} onSent={() => setSent(s => s + 1)} />
    case 'drive': return <Drive meta={meta} onBack={back} />
    case 'warnings': return <AllWarnings w={w.where} demo={demo} onBack={back} />
    case 'closed': return <ClosedRoadsScreen w={w} onBack={back} />
    case 'hazard': return <HazardHub w={w} demo={demo} onBack={back} go={go} initial="auto" />
    case 'rain': return <HazardHub w={w} demo={demo} onBack={back} go={go} initial="landslide" />
    case 'flood': return <HazardHub w={w} demo={demo} onBack={back} go={go} initial="flood" />
    case 'cyclone': return <HazardHub w={w} demo={demo} onBack={back} go={go} initial="storm" />
    case 'nbri': return (
      <Shell title={t('tile_nbri')} sub={w.where?.gn_line} onBack={back}>
        <NbriAlert district={w.where?.gn?.district} ds={w.where?.gn?.ds || ''} />
      </Shell>)
    case 'help': return (
      <Shell title={t('tile_help')} sub={w.where?.gn_line} onBack={back}>
        {linkArea.at || linkArea.at_ds ? <><Shelters where={w.where} /><HelpStrip where={w.where} /></>       /* opened from an SMS about safety centres */
          : <><HelpStrip where={w.where} /><Shelters where={w.where} /></>}
        <button className="btn primary" style={{ marginTop: '.6rem' }} onClick={() => go('assist')}><Ic n="assist" /> {t('tile_assist')}</button>
        <div style={{ marginTop: '.8rem' }}><EmergencyCard hospitals={w.where ? `https://www.google.com/maps/search/hospital/@${w.where.lat},${w.where.lng},13z` : null} /></div>
      </Shell>)
    case 'trip': return (
      <Shell title={t('trip_title')} sub={t('trip_sub')} onBack={back}><TripCheck where={w.where} demo={demo} /></Shell>)
    case 'assist': case 'tremor': return (
      <Shell title={t('assist_title')} sub={t('assist_sub')} onBack={back}>
        <div className="panel" style={{ marginBottom: '.8rem' }}><WherePicker w={w} compact /></div>
        <AssistForm key={screen} where={w.where} initial={screen === 'tremor' ? 'tremor' : ''} go={go} />
        <Shelters where={w.where} />
      </Shell>)
    case 'notices': return (
      <Shell title={t('notices_title')} sub={t('notices_sub')} onBack={back}><div className="stack"><Notices where={w.where} /></div></Shell>)
    case 'map': return (
      <div className="page screen screen-map"><PageHead title={t('mp_title')} sub={t('hm_map_sub')} /><div className="page-body"><MapView demo={demo} where={w.where} /></div></div>)
    case 'reports': return (
      <div className="page screen"><PageHead title={t('nav_mine')} />
        <div className="page-body"><MyReports user={user} refresh={sent} onSignUp={onSignUp} onUpdate={r => { if (r.lat != null) w.setPoint(r.lat, r.lng); go('report') }} /></div></div>)
    default: return <ResidentHome user={user} w={w} demo={demo} go={go} />
  }
}
