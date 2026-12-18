import { useEffect, useState } from 'react'
import { get, postForm, store } from './api'
import MapView from './MapView'
import { EmergencyCard, HazardItem, HelpStrip, Hero, NbriAlert, RainBar, shrinkPhoto } from './common'
import { useT } from './i18n'
import { AssistForm, Notices, Shelters, SituationCard, TripCheck } from './Citizen2'
import { MyReports, NbriChip, NoSignal, RoadForm, SignForm, WherePicker } from './Resident'

/* {x} placeholders in labels */
export const fill = (text, v) => text.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '')

/* Live numbers for the tiles: rain, wind, river, cyclone, closed roads, NBRI. */
function useConditions(where, demo) {
  const { lang } = useT()
  const [c, setC] = useState(null)
  useEffect(() => {
    if (!where) return
    let live = true
    get('/api/conditions', { lat: where.lat, lng: where.lng, lang, demo }).then(x => live && setC(x)).catch(() => live && setC({}))
    return () => { live = false }
  }, [where?.lat, where?.lng, demo])
  return c
}

function useNbri(where) {
  const { lang } = useT()
  const [n, setN] = useState(null)
  useEffect(() => {
    if (!where?.gn?.district) return
    get('/api/nbri', { lang, district: where.gn.district, ds: where.gn.ds }).then(setN).catch(() => setN({ reachable: false }))
  }, [where?.gn?.district, lang])
  return n
}

/* Warnings in effect: official ones that name this place first, then GeoCrack's own forecast alerts. */
export function useWarnings(where, demo) {
  const { lang } = useT()
  const [w, setW] = useState(null)
  useEffect(() => {
    if (!where) return
    let live = true, tries = 0, timer = null
    const load = () => get('/api/warnings', { lat: where.lat, lng: where.lng, lang, demo }).then(x => {
      if (!live) return
      setW(x)
      if (x.pending && tries++ < 6) timer = setTimeout(load, 5000)
    }).catch(() => live && setW({ here: [], forecast: [], all: [], ok: false }))
    load()
    return () => { live = false; clearTimeout(timer) }
  }, [where?.lat, where?.lng, lang, demo])
  return w
}

const ISSUER_KEY = { 'Department of Meteorology': 'src_met', 'Irrigation Department': 'src_irrigation',
  'Disaster Management Centre': 'src_dmc' }
const issuerName = (issuer, t) => (ISSUER_KEY[issuer] ? t(ISSUER_KEY[issuer]) : issuer)
const HAZ_ICON = { heavy_rain: '🌧️', flood: '🌊', cyclone: '🌀', strong_wind: '💨', lightning: '⚡', landslide: '⛰️', marine: '⚓' }

export function WarningCard({ w }) {
  const { t } = useT()
  return (
    <article className={`warn-card lvl-${w.level}${w.official ? '' : ' forecast'}`}>
      <div className="warn-ico" aria-hidden="true">{HAZ_ICON[w.hazard] || '⚠️'}</div>
      <div className="grow">
        <div className="warn-tags">
          <span className="warn-level">{t(`lvl_${w.level}`)}</span>
          <span className="warn-kind">{w.official ? (w.demo ? t('warn_demo_tag') : `✔ ${t('warn_official_tag')}`) : w.source === 'GDACS' ? t('warn_gdacs_tag') : t('warn_forecast_tag')}</span>
        </div>
        <h3>{w.title}</h3>
        <p className="warn-summary">{w.summary}</p>
        {w.advice?.length > 0 && <details className="warn-advice"><summary>{t('warn_advice')}</summary>
          <ul>{w.advice.map((a, i) => <li key={i}>{a}</li>)}</ul></details>}
        <div className="warn-meta small">
          {w.issuer && <span>🏛️ {issuerName(w.issuer, t)}</span>}
          {w.areas_text && <span>📍 {w.areas_text}</span>}
          {w.valid_until && <span>⏱ {t('warn_valid_until')} {w.valid_until}</span>}
          {w.source_url && <a href={w.source_url} target="_blank" rel="noreferrer">{t('roads_source')}: {w.source || 'link'} ↗</a>}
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
      try { new Notification(`GeoCrack: ${t(`lvl_${x.level}`)}`, { body: x.title, icon: '/logo.svg', tag: key }) } catch {}
    })
  }, [w])
}

function OfficialStatus({ w }) {
  const { t } = useT()
  if (w.ok) return null
  if (w.pending) return <p className="small muted">⏳ {t('warn_checking')}</p>
  return <p className="small muted">{t('warn_search_off')}{' '}
    <a href="https://meteo.gov.lk" target="_blank" rel="noreferrer">meteo.gov.lk ↗</a></p>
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
      <div className="row"><h2 className="grow">⚠️ {t('warn_title_here')}</h2>
        {go && <button className="btn ghost small" onClick={() => go('warnings')}>{t('warn_all')} ›</button>}</div>
      <OfficialStatus w={w} />
      {!here.length && !quietWhenEmpty && <div className="notice info"><span className="ico">🏛️</span><div>{t('warn_none_here')}</div></div>}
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
        {!w.ok && <div className="notice warn"><span className="ico">🏛️</span><div><OfficialStatus w={w} /></div></div>}
        {w.ok && !w.all.length && <div className="empty">{t('warn_none_all')}</div>}
        {w.all.map(x => <WarningCard key={x.id} w={x} />)}
      </>}
      <OfficialNote which={['met', 'irrigation', 'dmc']} />
    </Shell>
  )
}

// One "Warnings & weather" tile replaces NBRI warnings, Rainfall, Flood watch and Cyclone alert:
// all four opened the same Hazard watch page (17 Dec). The old routes still work for old links.
const TILES = [
  ['sos', '🆘', 'tile_sos', 'red'], ['crack', '⛰️', 'tile_crack', 'green'], ['hazard', '⚠️', 'tile_hazard', 'blue'],
  ['road', '🚧', 'tile_road', 'gold'], ['closed', '⛔', 'tile_closed', 'gold'], ['trip', '🧭', 'tile_trip', 'green'],
  ['notices', '📢', 'tile_notices', 'gold'], ['assist', '🙋', 'tile_assist', 'red'], ['help', '🏥', 'tile_help', 'red'],
]

function useTileStatus(where, demo) {
  const { lang } = useT()
  const [s, setS] = useState(null)
  useEffect(() => {
    if (!where) return
    get('/api/tile_status', { lat: where.lat, lng: where.lng, lang, demo }).then(setS).catch(() => {})
  }, [where?.lat, where?.lng, lang, demo])
  return s
}

/* One line at the top of home: is there a warning here, and how much rain is coming.
   Never says "safe": the lowest message is "no warnings, keep watching". If nothing could be checked,
   it says so in grey, never green. Taps open the warnings page. */
function HomeStatus({ w, demo, go, c, n }) {
  const { t } = useT()
  const wr = useWarnings(w.where, demo)
  if (!w.where) return null
  const r = c?.rain
  const here = wr?.here || []
  const rainLv = !r ? 0 : r.rain_past_24h >= 150 ? 3 : r.rain_past_24h >= 100 ? 2 : r.rain_past_24h >= 75 ? 1 : 0
  const nbriLv = n?.your_district_warned ? Math.min(3, n.ds_level || 1) : 0
  const offLv = Math.max(0, ...here.map(x => LV_RANK[x.level] || 0))
  const lvl = Math.max(rainLv, nbriLv, offLv)
  const place = (w.where.gn_line || '').split(' · ')[0]
  const loading = !wr || c === null || (n === null && !!w.where.gn?.district)
  const unknown = !loading && !lvl && (wr && !wr.ok) && !r
  const first = here.find(x => (LV_RANK[x.level] || 0) === lvl)
  const title = loading ? t('web_loading') : unknown ? t('home_unknown') : lvl ? t(`hub_lv_${lvl}`) : fill(t('home_none'), { p: place })
  const why = lvl ? (nbriLv === lvl ? fill(t('hub_r_nbri'), { d: n.your_district }) : first ? first.title : fill(t('hub_r_rain'), { mm: Math.round(r?.rain_past_24h || 0), n: rainLv, line: [null, 75, 100, 150][rainLv] })) : ''
  const whyDemo = lvl && nbriLv !== lvl && (first ? first.demo : r?.rain_mode === 'ditwah')
  const rainLine = r ? fill(t('home_rain_next'), { mm: Math.round(r.rain_next_24h) }) : ''
  const tone = loading || unknown ? 'grey' : LV_NAME[lvl]
  return (
    <button className={`home-status lv-${tone}`} onClick={() => go('hazard')} aria-live="polite">
      <span className="hs-dot" aria-hidden="true" />
      <span className="grow"><b>{title}</b>
        {why && <span className="hs-line">{why}{whyDemo ? ` · 🎬 ${first ? t('warn_demo_tag') : t('demo_ditwah_short')}` : ''}</span>}
        <span className="hs-line">{[rainLine, !lvl && !loading && !unknown ? t('home_keep_watching') : ''].filter(Boolean).join(' · ')}</span></span>
      <span aria-hidden="true">›</span>
    </button>
  )
}

export function ResidentHome({ user, w, demo, go }) {
  const { t } = useT()
  const c = useConditions(w.where, demo)
  const n = useNbri(w.where)
  const st = useTileStatus(w.where, demo)
  const lv = st?.levels || {}
  const word = lvl => (lvl ? t(`lvl_${lvl}`) : '')
  const rain = c?.rain
  // Each tile only flags its own warning; the warning itself is on that tile's page.
  const RANK = { advisory: 0, yellow: 1, amber: 2, red: 3 }
  const worst = ['heavy_rain', 'strong_wind', 'flood', 'cyclone', 'lightning', 'landslide'].map(k => lv[k]).filter(Boolean)
    .sort((a, b) => (RANK[b] || 0) - (RANK[a] || 0))[0]
  const hazHot = !!(n?.your_district_warned || worst || st?.cyclone_name || st?.situation_yours)
  const info = {
    hazard: n?.your_district_warned ? t('tile_warned') : worst ? word(worst) : st?.cyclone_name
      || (rain ? fill(t('tile_hazard_rain'), { mm: Math.round(rain.rain_next_24h ?? 0) }) : ''),
    closed: st ? fill(t('tile_closed_n'), { n: st.roads }) : '',
    notices: st?.notices ? String(st.notices) : '',
  }
  const hot = { hazard: hazHot, closed: st?.roads > 0, notices: st?.notices > 0 }
  return (
    <div className="page">
      <Hero kicker={user?.name ? `${t('hello')}, ${user.name}` : null} title={t('web_h_resident')} sub={t('web_sub_resident')}
        chip={<NbriChip district={w.where?.gn?.district} />} />
      <div className="lift">
        <WherePicker w={w} compact />
      </div>
      <HomeStatus w={w} demo={demo} go={go} c={c} n={n} />
      <h2 className="tiles-title">{t('web_tiles_title')}</h2>
      <div className="tiles">
        {TILES.map(([k, icon, label, tone]) => (
          <button key={k} className={`tile tone-${tone}${hot[k] ? ' hot' : ''}${k === 'sos' ? ' sos' : ''}`} onClick={() => go(k)}>
            <span className="tile-ico" aria-hidden="true">{icon}</span>
            <span className="tile-label">{t(label)}</span>
            {info[k] && <span className="tile-info">{info[k]}</span>}
          </button>
        ))}
      </div>
    </div>
  )
}

function Shell({ title, sub, onBack, children, tone }) {
  const { t } = useT()
  return (
    <div className={`page screen${tone ? ` screen-${tone}` : ''}`}>
      <Hero size="sm" title={title} sub={sub}>
        <button className="btn glass back" onClick={onBack}>← {t('web_back')}</button>
      </Hero>
      <div className="lift-plain">{children}</div>
    </div>
  )
}

function OfficialNote({ which = [], gov }) {
  const { t } = useT()
  const links = { met: ['src_met', 'https://meteo.gov.lk'], irrigation: ['src_irrigation', 'https://www.irrigation.gov.lk'],
    dmc: ['src_dmc', 'https://www.dmc.gov.lk'], gdacs: ['GDACS', 'https://www.gdacs.org'] }
  return (
    <p className="small muted official">{t(gov ? 'gov_check_here' : 'cond_not_official')}{' '}
      {which.map((k, i) => <span key={k}>{i ? ' · ' : ''}<a href={links[k][1]} target="_blank" rel="noreferrer">{t(links[k][0])} ↗</a></span>)}
    </p>
  )
}

/* ---------- Emergency ---------- */
function SosScreen({ w, onBack }) {
  const { t, lang } = useT()
  const [photo, setPhoto] = useState(null)
  const [state, setState] = useState('ask')         // ask -> sending -> sent | offline
  const [res, setRes] = useState(null)
  const where = w.where
  const send = async () => {
    setState('sending')
    const f = new FormData()
    if (photo) f.append('photo', photo)
    f.append('lang', lang)
    if (where?.src === 'demo') f.append('spot_id', where.spot_id)
    f.append('lat', where.lat); f.append('lng', where.lng); f.append('address', where.address || '')
    try { setRes(await postForm('/api/sos', f)); setState('sent') } catch { setState('offline') }
  }
  const smsBody = `GeoCrack EMERGENCY: ground moving at ${where?.gn_line || ''} (${where?.lat?.toFixed(5)}, ${where?.lng?.toFixed(5)}).`
  return (
    <Shell title={t('sos_title')} sub={t('sos_sub')} onBack={onBack} tone="sos">
      {state === 'ask' || state === 'sending' ? (
        <div className="panel sos-panel">
          <WherePicker w={w} compact />
          <p className="sos-warn">⚠️ {t('sos_no_photo')}</p>
          <label className="btn gallery-btn">
            🖼️ {photo ? `✓ ${photo.name.slice(0, 24)}` : t('sos_add_photo')}
            <input type="file" accept="image/*" hidden onChange={async e => { const f = e.target.files?.[0]; setPhoto(f ? await shrinkPhoto(f) : null) }} />
          </label>
          <button className="btn sos-btn" disabled={!where || state === 'sending'} onClick={send}>
            {state === 'sending' ? t('web_sending') : `🆘 ${t('sos_send')}`}
          </button>
          <a className="btn call big-call" href="tel:117">📞 {t('sos_call')}</a>
        </div>
      ) : (
        <div className="stack">
          {state === 'sent'
            ? <div className="notice ok big"><span className="ico">✅</span><div><b>{t('sos_sent')}</b>
              <div>{fill(t('sos_sent_sub'), { gn: res?.gn_line || '' })}</div></div></div>
            : <div className="notice bad big"><span className="ico">📶</span><div><b>{t('sos_offline')}</b></div></div>}
          <div className="panel sos-do">
            <h3>{t('sos_do_title')}</h3>
            <ol>{['sos_do_1', 'sos_do_2', 'sos_do_3'].map(k => <li key={k}>{t(k)}</li>)}</ol>
            <div className="calls">
              <a className="btn call big-call" href="tel:117">📞 {t('sos_call')}</a>
              {state === 'offline' && <a className="btn" href={`sms:?body=${encodeURIComponent(smsBody)}`}>✉️ {t('send_sms')}</a>}
            </div>
          </div>
          {res?.safe_places?.length > 0 && <div className="panel"><h3>🏫 {t('sos_safe')}</h3><ul>{res.safe_places.map(p => <li key={p}>{p}</li>)}</ul></div>}
          <EmergencyCard hospitals={res?.hospitals} />
        </div>
      )}
    </Shell>
  )
}

/* ---------- Hazard Hub: landslide & rain, flood, storm & cyclone on one screen ----------
   The highest active level is shown first. Levels come only from official warnings, NBRI and NBRO's
   rain lines (75 / 100 / 150 mm); the hub never raises a level on its own. */
const LV_RANK = { advisory: 0, yellow: 1, amber: 2, red: 3 }
const LV_NAME = ['green', 'yellow', 'amber', 'red']
const HUB_TABS = [
  ['landslide', '⛰️', 'hub_tab_landslide', ['landslide', 'heavy_rain']],
  ['flood', '🌊', 'hub_tab_flood', ['flood']],
  ['storm', '🌀', 'hub_tab_storm', ['cyclone', 'strong_wind', 'lightning']],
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
      <h3>{t('hub_hourly')}</h3>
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
  const top = overall ? HUB_TABS.find(([k]) => lv[k] === overall)[0] : null
  // Opened from the home tile: show the most serious hazard first, until the person picks a tab.
  useEffect(() => { if (!picked && top && top !== tab) setTab(top) }, [top, picked])
  const line = [null, 75, 100, 150][rainLv]
  const reasons = [
    ...here.map(x => `${HAZ_ICON[x.hazard] || '⚠️'} ${t(`haz_${x.hazard}`)}: ${x.title}${x.issuer ? ` – ${issuerName(x.issuer, t)}` : ''}${x.valid_until ? ` (${t('warn_valid_until')} ${x.valid_until})` : ''}${x.demo ? ` · 🎬 ${t('warn_demo_tag')}` : ''}`),
    nbriLv ? `🏛️ ${fill(t('hub_r_nbri'), { d: n.your_district })}` : null,
    rainLv ? `🌧️ ${fill(t('hub_r_rain'), { mm: Math.round(r.rain_past_24h), n: rainLv, line })}${r.rain_mode === 'ditwah' ? ` · 🎬 ${t('demo_ditwah_short')}` : ''}` : null,
  ].filter(Boolean)
  const compound = overall > 0 && (rainLv || nbriLv || here.some(x => ['heavy_rain', 'cyclone', 'flood', 'strong_wind', 'lightning'].includes(x.hazard)))
  const sea = (wr?.all || []).filter(x => x.hazard === 'marine')
  const [, , , kinds] = HUB_TABS.find(([k]) => k === tab)
  const sub = [w.where?.gn_line, wr?.checked ? fill(t('warn_checked'), { t: wr.checked }) : ''].filter(Boolean).join(' · ')
  return (
    <Shell title={t('hub_title')} sub={sub} onBack={onBack}>
      <section className={`hub-status lv-${LV_NAME[overall]}`} role="status" aria-live="polite">
        <div className="hub-status-head"><span className="hub-dot" />
          <h2>{t(`hub_lv_${overall}`)}</h2></div>
        {reasons.length > 0 && <ul className="hub-reasons">{reasons.map((x, i) => <li key={i}>{x}</li>)}</ul>}
        {wr && !wr.ok && <OfficialStatus w={wr} />}
        {compound && <p className="hub-compound">{t('hub_compound')}{' '}
          <button className="btn small" onClick={() => go('crack')}>⛰️ {t('tile_crack')}</button></p>}
      </section>

      <div className="hub-grid">
        <div className="hub-tile"><div className="k">🌧️ {t('hub_t_rain24')}</div>
          <div className="v">{r ? <>{Math.round(r.rain_past_24h)} <small>mm</small>{r.rain_mode === 'ditwah' && <small> 🎬</small>}</> : '–'}</div>
          <div className="s">{r ? (r.rain_mode === 'ditwah' ? t('demo_ditwah_short') : fill(t('hub_rain_next'), { mm: Math.round(r.rain_next_24h) })) : ''}</div></div>
        <div className="hub-tile"><div className="k">💨 {t('wind_gust')}</div>
          <div className="v">{r ? <>{Math.round(r.gust_max_24h)} <small>km/h</small></> : '–'}</div>
          <div className="s">{t('rain_next')}</div></div>
        <div className="hub-tile"><div className="k">🏛️ {t('hub_t_official')}</div>
          <div className="v">{wr ? here.length + (nbriLv ? 1 : 0) : '–'}</div>
          <div className="s">{(w.where?.gn_line || '').split(' · ').pop()}</div></div>
        <button className="hub-tile link" onClick={() => go('closed')}><div className="k">⛰️ {t('hub_t_cracks')}</div>
          <div className="v">{st ? st.cracks_here ?? 0 : '–'}</div>
          <div className="s">{st ? fill(t('hub_roads_n'), { n: st.roads ?? 0 }) : ''}</div></button>
      </div>

      <SituationCard where={w.where} demo={demo} />

      <div className="hub-tabs" role="tablist">
        {HUB_TABS.map(([k, icon, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} className={`hub-tab lv-${LV_NAME[lv[k]]}${tab === k ? ' on' : ''}`}
            onClick={() => { setTab(k); setPicked(true) }}>
            <span aria-hidden="true">{icon}</span> {t(label)} <i className="hub-pip" />
            {top === k && <span className="hub-top">▲ {t('hub_highest')}</span>}
          </button>))}
      </div>

      <h3 className="hub-sec">{t('hub_here_now')}</h3>
      {tab === 'landslide' && (r ? <div className="panel"><RainBar mm={r.rain_past_24h} />
          <div className={`small ${r.rain_mode === 'ditwah' ? 'demo-note' : 'muted'}`}>{r.rain_mode === 'ditwah' ? `🎬 ${t('rain_demo_ditwah')}` : t('rain_past')}</div></div>
        : c && <div className="empty">{t('map_rain_unavailable')}</div>)}
      {tab === 'flood' && <div className="notice info"><span className="ico">🌊</span><div>{t('hub_rivers')}{' '}
        <a href="https://www.irrigation.gov.lk" target="_blank" rel="noreferrer">{t('src_irrigation')} ↗</a></div></div>}
      {tab === 'storm' && (r ? <div className="panel"><WindBar kmh={r.gust_max_24h} /></div>
        : c && <div className="empty">{t('map_rain_unavailable')}</div>)}

      <h3 className="hub-sec">{t('hub_official_box')}</h3>
      {tab === 'landslide' && <NbriAlert district={w.where?.gn?.district} ds={w.where?.gn?.ds || ''} />}
      <WarningsHere where={w.where} demo={demo} filter={kinds} go={onBack} skipForecast quietWhenEmpty />
      {tab === 'storm' && sea.length > 0 && <section className="warnings"><h2>⚓ {t('hub_sea')}</h2>{sea.map(x => <WarningCard key={x.id} w={x} />)}</section>}
      {wr && tab !== 'landslide' && !here.some(x => kinds.includes(x.hazard)) && !(tab === 'storm' && sea.length) &&
        <p className="none-line">{t(tab === 'flood' ? 'none_flood' : 'none_storm')}</p>}

      {r && (Math.max(0, ...(r.hourly_next || [])) >= 0.5 || Math.max(0, ...(r.gust_hourly_next || [])) >= 40) &&
        <HourlyChart rain={r.hourly_next || []} gust={r.gust_hourly_next || []} />}
      <button className="btn tremor-btn" onClick={() => go('tremor')}>🌍 {t('tr_hub_btn')}</button>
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
          <h3>{t('rain_hourly')}</h3>
          <div className="bars" role="img" aria-label={t('rain_hourly')}>
            {r.hourly_next.map((mm, i) => <span key={i} style={{ height: `${Math.min(100, mm * 6 + 2)}%` }} title={`${mm} mm`} />)}
          </div>
          <div className="bars-axis small muted"><span>{t('now')}</span><span>+12 h</span><span>+24 h</span></div>
        </div>
        {r.gust_max_24h >= 50 && <div className="notice warn"><span className="ico">💨</span><div>{t('wind_strong')}</div></div>}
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
      <button className="btn" style={{ marginTop: '1rem' }} onClick={() => onBack('road')}>🚧 {t('roads_report')}</button>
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
  const [d, setD] = useState(null)
  const district = w.where?.gn?.district || ''
  useEffect(() => {
    get('/api/closed_roads', { lang, district, lat: w.where?.lat, lng: w.where?.lng }).then(setD).catch(() => setD({ verified: [], news: [], news_ok: false }))
  }, [lang, district])
  return (
    <Shell title={t('roads_title')} sub={w.where?.gn_line} onBack={onBack}>
      <button className="btn primary" onClick={() => onBack('road')}>🚧 {t('roads_report')}</button>
      <p className="small muted" style={{ marginTop: '.8rem' }}>🇱🇰 {t('roads_all')}</p>
      <h3 className="sub-h">✅ {t('roads_verified')}</h3>
      {!d ? <p className="muted">{t('web_loading')}</p> : !d.verified.length ? <div className="empty">{t('no_road_alerts')}</div>
        : d.verified.map(h => <HazardItem key={h.id} h={h} />)}
      <h3 className="sub-h">📰 {t('roads_news')}</h3>
      {d && !d.news_ok && <div className="notice warn small"><span className="ico">📰</span><div>{t('roads_news_off')}</div></div>}
      {d && d.news_ok && !d.news.length && <div className="empty">{t('roads_news_none_all')}</div>}
      {d?.news.map(n => (
        <div key={n.id} className="item lv-amber">
          <span className="dot lv-amber" />
          <div className="grow">
            <h4>⛔ {n.road} {n.here && <span className="badge">📍 {t('roads_your_district')}</span>}</h4>
            <div className="sub">{n.cause_text} · {n.status_text} · {n.place}{n.date ? ` · ${n.date}` : ''}</div>
            <div className="lines">{n.title}</div>
            <a className="small" href={n.source_url} target="_blank" rel="noreferrer">{t('roads_source')}: {n.source || 'link'} ↗</a>
          </div>
          <span className="badge mt">{t('roads_unverified')}</span>
        </div>
      ))}
    </Shell>
  )
}

/* ---------- screens router ---------- */
export function ResidentScreen({ screen, user, w, demo, go }) {
  const { t } = useT()
  const back = to => go(typeof to === 'string' ? to : 'home')
  const [sent, setSent] = useState(0)
  switch (screen) {
    case 'sos': return <SosScreen w={w} onBack={back} />
    case 'crack': return (
      <Shell title={t('tile_crack')} sub={t('web_sub_resident')} onBack={back}>
        <div className="panel"><WherePicker w={w} /></div>
        <SignForm where={w.where} demo={demo} onSent={() => setSent(s => s + 1)} />
      </Shell>)
    case 'road': return (
      <Shell title={t('tile_road')} sub={t('web_roads_sub')} onBack={back}>
        <div className="panel"><WherePicker w={w} /></div>
        <RoadForm where={w.where} />
        <NoSignal where={w.where} />
      </Shell>)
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
        <HelpStrip where={w.where} />
        <Shelters where={w.where} />
        <button className="btn primary" style={{ marginTop: '.6rem' }} onClick={() => go('assist')}>🙋 {t('tile_assist')}</button>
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
      <div className="page"><Hero size="sm" title={t('map_page')} sub={t('web_map_sub')} /><div className="lift-plain"><MapView demo={demo} where={w.where} /></div></div>)
    case 'reports': return (
      <div className="page"><Hero size="sm" title={t('my_reports')} sub={t('web_reports_sub')} />
        <div className="lift-plain"><MyReports refresh={sent} onUpdate={r => { if (r.lat != null) w.setPoint(r.lat, r.lng); go('crack') }} /></div></div>)
    default: return <ResidentHome user={user} w={w} demo={demo} go={go} />
  }
}
