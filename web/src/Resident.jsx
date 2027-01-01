import { Ic } from './icons'
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { get, photoUrl, postForm, store } from './api'
import { SecureImg } from './Secure'
import 'leaflet/dist/leaflet.css'
import { CircleMarker, MapContainer, TileLayer, useMapEvents } from 'react-leaflet'
import { EmergencyCard, LEVEL_NUM, RainBar, shrinkPhoto } from './common'
import { useT } from './i18n'
import { flush, useOutbox } from './outbox'
import { TrackCard, useMyTrack } from './Tracker'
import { useEscape } from './ui'

const fill = (text, v) => text.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '')

/* Where is the problem? The person's own location (GPS or a point picked on the map) always wins.
   Demo places are only for the video. The send button waits until the place is confirmed by the
   server, so a report can never go to the previous (demo) place by mistake. */
const LOC_KEY = 'geocrack_loc'
const LOC_MAX_AGE = 30 * 60 * 1000          // reuse a fix for 30 min (tab switches, reloads)

function useWhere(lang) {
  const saved = store.get(LOC_KEY)
  const fresh = saved && Date.now() - saved.at < LOC_MAX_AGE ? saved : null
  const [places, setPlaces] = useState([])
  const [loc, setLoc] = useState(fresh)                       // {lat, lng, src: 'gps'|'map', at}
  const [demo, setDemo] = useState(() => (fresh ? null : store.get('geocrack_demo_place', null)))
  const [locState, setLocState] = useState('')
  const [where, setWhere] = useState(null)
  const [pending, setPending] = useState(false)
  const key = loc ? `${loc.lat.toFixed(5)},${loc.lng.toFixed(5)}` : demo ? `demo:${demo}` : ''

  // The street address of the pin: looked up once, and the person can correct it. It is only a note for
  // the officer; the GN division always comes from the pin itself.
  const [addr, setAddr] = useState(() => (fresh && fresh.addr) || '')
  const [addrState, setAddrState] = useState('')
  useEffect(() => { get('/api/places', { lang }).then(setPlaces).catch(() => {}) }, [lang])
  useEffect(() => {
    if (!loc) { setAddr(''); setAddrState(''); return }
    if (loc.addrFor === key) return                       // already looked up (or typed) for this pin
    let live = true
    setAddrState('wait')
    get('/api/address', { lat: loc.lat, lng: loc.lng, lang })
      .then(a => { if (!live) return; setAddr(a.address || ''); setAddrState(a.address ? 'found' : 'none')
        store.set(LOC_KEY, { ...loc, addr: a.address || '', addrFor: key }) })
      .catch(() => live && setAddrState('none'))
    return () => { live = false }
  }, [key])
  const editAddr = v => { setAddr(v); setAddrState('typed'); if (loc) store.set(LOC_KEY, { ...loc, addr: v, addrFor: key }) }
  useEffect(() => {
    if (!key) { setWhere(null); return }
    let live = true
    setPending(true)
    get('/api/where', { lang, ...(loc ? { lat: loc.lat, lng: loc.lng } : { spot_id: demo }) })
      .then(w => { if (live) { setWhere({ ...w, key, src: loc ? loc.src : 'demo', acc: loc ? loc.acc : null }); setPending(false) } })
      .catch(() => live && setPending(false))
    return () => { live = false }
  }, [key, lang])

  const useHere = (lat, lng, src, acc = null) => {
    const l = { lat, lng, src, acc, at: Date.now() }
    store.set(LOC_KEY, l); setLoc(l); setDemo(null); setLocState('')
  }
  const locate = () => {
    if (!window.isSecureContext) return setLocState('insecure')
    if (!navigator.geolocation) return setLocState('unavailable')
    setLocState('wait')
    const got = p => useHere(p.coords.latitude, p.coords.longitude, 'gps', p.coords.accuracy)
    // GPS first; laptops without GPS often time out, so try once more with Wi-Fi location.
    navigator.geolocation.getCurrentPosition(got, e => {
      if (e.code === 1) return setLocState('denied')
      navigator.geolocation.getCurrentPosition(got, e2 => setLocState(e2.code === 1 ? 'denied' : 'unavailable'),
        { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 })
    }, { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 })
  }
  // If the person allowed location before, find it straight away on opening.
  useEffect(() => {
    if (fresh || !navigator.permissions) return
    navigator.permissions.query({ name: 'geolocation' }).then(p => { if (p.state === 'granted') locate() }).catch(() => {})
  }, [])
  const pickDemo = id => { store.set(LOC_KEY, null); store.set('geocrack_demo_place', id); setLoc(null); setDemo(id) }
  const ready = !!where && where.key === key && !pending
  return { places, loc, demo, locState, locate, where: ready ? { ...where, address: loc ? addr : '' } : null, lastWhere: where, ready, pending,
    setPoint: (lat, lng) => useHere(lat, lng, 'map'), pickDemo, addr, addrState, editAddr }
}

function ClickToPick({ onPick }) {
  useMapEvents({ click: e => onPick([e.latlng.lat, e.latlng.lng]) })
  return null
}

function MapPicker({ start, onDone, onClose }) {
  const { t } = useT()
  const [pt, setPt] = useState(start ? [start.lat, start.lng] : null)
  useEscape(onClose)
  return (
    createPortal(<div className="modal" role="dialog" aria-modal="true" aria-label={t('web_pick_map')}>
      <div className="modal-card">
        <h3 aria-level="2">{t('web_pick_map')}</h3>
        <p className="small muted" style={{ margin: '.2rem 0 .6rem' }}>{t('web_pick_map_help')}</p>
        <div className="pick-map">
          <MapContainer center={pt || [7.0, 80.7]} zoom={pt ? 12 : 8}>
            <TileLayer attribution='&copy; OpenStreetMap' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            <ClickToPick onPick={setPt} />
            {pt && <CircleMarker center={pt} radius={10} pathOptions={{ color: '#fff', weight: 3, fillColor: '#C62828', fillOpacity: 1 }} />}
          </MapContainer>
        </div>
        <div className="row" style={{ justifyContent: 'flex-end', marginTop: '.8rem' }}>
          <button className="btn" onClick={onClose}>{t('web_cancel')}</button>
          <button className="btn primary" disabled={!pt} onClick={() => onDone(pt)}>{t('web_use_this')}</button>
        </div>
      </div>
    </div>, document.body)
  )
}

const LOC_MSG = { denied: 'web_loc_denied', unavailable: 'web_loc_unavailable', insecure: 'web_loc_insecure' }

export function WherePicker({ w, compact, quiet }) {
  const { t } = useT()
  const [mapOpen, setMapOpen] = useState(false)
  return (
    <div>
      <div className="row">
        <button className={`btn${w.where?.src === 'gps' ? '' : ' primary'}`} onClick={w.locate}><Ic n="pin" /> {t('use_location')}</button>
        <button className="btn" onClick={() => setMapOpen(true)}><Ic n="map" /> {t('web_pick_map')}</button>
        {w.locState === 'wait' && <span className="small muted">{t('location_wait')}</span>}
      </div>
      {LOC_MSG[w.locState] && <div className="notice warn small" style={{ marginTop: '.6rem' }}><span className="ico"><Ic n="pin" /></span><div>{t(LOC_MSG[w.locState])}</div></div>}
      {mapOpen && <MapPicker start={w.where} onClose={() => setMapOpen(false)} onDone={([lat, lng]) => { w.setPoint(lat, lng); setMapOpen(false) }} />}
      {!(quiet && !w.where && !w.pending && w.locState !== 'wait') && <div className={`here-box${w.where ? ' ok' : ''}`} aria-live="polite">
        {w.pending || w.locState === 'wait' ? <span className="muted"><Ic n="wait" /> {t('location_wait')}</span>
          : w.where ? <>
            <span className="here-src"><Ic n={{ gps: 'pin', map: 'map' }[w.where.src] || 'demo'} /> {t({ gps: 'web_using_gps', map: 'web_using_map' }[w.where.src] || 'web_using_demo')}</span>
            <b>{w.where.gn_line}</b>
            <span className="small muted">{t('sent_to_gn')}: <b>{(w.where.gn_line || '').split(' · ')[0]}</b></span>
            {w.where.src === 'gps' && w.where.acc > 1000 && <span className="small" style={{ color: 'var(--amber-ink)' }}><Ic n="warn" /> {t('web_loc_rough').replace('{km}', Math.round(w.where.acc / 1000))}</span>}
            {w.where.src !== 'demo' && w.editAddr && <label className="addr-field">
              <span className="small">{t('addr_label')}</span>
              <input className="input" value={w.addr} maxLength={200} onChange={e => w.editAddr(e.target.value)}
                placeholder={w.addrState === 'wait' ? t('addr_wait') : t('addr_placeholder')} />
              <span className="small muted">{w.addrState === 'found' ? t('addr_found') : w.addrState === 'none' ? t('addr_none') : ''} {t('addr_gn_note')}</span>
            </label>}</>
          : <span className="muted">{t('web_no_place')}</span>}
      </div>}
      <details className="demo-places">
        <summary>{t('web_demo_places')}</summary>
        <select className="input" value={w.demo || ''} onChange={e => e.target.value && w.pickDemo(e.target.value)} aria-label={t('web_demo_places')}>
          <option value="">—</option>
          {w.places.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}
        </select>
      </details>
    </div>
  )
}

/* One id per submission: pressing "Try again" after a network error resends the SAME report,
   and the server answers with the saved one instead of making a duplicate. */
export const newRef = () => (window.crypto?.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`)

export function Result({ r }) {
  const { t } = useT()
  const label = t(`level_${r.level}`)
  const [head, ...rest] = label.split(' - ')
  const num = LEVEL_NUM[r.level]
  return (
    <div className={`result lv-${r.level}`}>
      <div className="band">
        <div className="num" aria-hidden="true">{num || '✓'}</div>
        <div>
          <h2>{rest.length ? rest.join(' - ') : label}{r.assessment_status === 'AI_UNAVAILABLE' && r.assessment_source !== 'MANUAL' ? ` (${t('as_temp')})` : ''}</h2>
          <p>{rest.length ? head : ''}{rest.length ? ' · ' : ''}{r.place}</p>
        </div>
      </div>
      {r.assessment_status === 'AI_UNAVAILABLE' && r.assessment_source !== 'MANUAL' && (
        <div className="manual-box citizen" role="status"><b><Ic n="warn" /> {t('as_status_text')}</b><p>{r.assessment_text}</p></div>)}
      {r.message && <div className="msg"><div className="small muted" style={{ marginBottom: '.2rem' }}>{t('your_message')}</div>{r.message}</div>}
      <div className="body">
        <div>
          {r.reasons?.length > 0 && <><h3 aria-level="2">{t('reasons')}</h3><ul>{r.reasons.map((x, i) => <li key={i}>{x}</li>)}</ul></>}
          {r.signs && <p className="small muted">{t('ai_saw')}: {r.signs}</p>}
          {r.assessment_text && r.assessment_status !== 'AI_UNAVAILABLE' && <p className="small muted"><Ic n="info" /> {r.assessment_text}</p>}
        </div>
        <div>
          <RainBar mm={r.rain_24h} />
          <p className="small muted">72 h: {Math.round(r.rain_72h)} mm · {r.rain_source}</p>
          {r.checked_in_s != null && <p className="small muted"><Ic n="clock" /> {fill(t('checked_in'), { s: Math.round(r.checked_in_s) })}</p>}
          {r.nbri_level > 0 && <p className="small">{t('nbro_level_here')}: <b>{t({ 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }[r.nbri_level])}</b></p>}
        </div>
      </div>
      <div style={{ padding: '0 1.3rem 1.3rem' }} className="stack">
        {r.gn_alerted && <div className="notice bad"><span className="ico"><Ic n="shield" /></span><div>{t('gn_alerted')}</div></div>}
        {r.level === 'red' && <div className="notice bad"><span className="ico"><Ic n="warn" /></span><div><b>{t('red_no_photo')}</b></div></div>}
        {r.level !== 'red' && r.follow_up_due_at && <div className="notice info"><span className="ico"><Ic n="camera" /></span><div>{t('next_photo_safe')}: <b>{r.follow_up_due_at}</b></div></div>}
        {(r.level === 'red' || r.level === 'amber') && <EmergencyCard hospitals={r.hospitals} />}
      </div>
    </div>
  )
}

export function NoSignal({ where, note }) {
  const { t } = useT()
  const body = `GeoCrack: ${t('sms_body')} ${where?.place || ''} (${where?.lat?.toFixed(5)}, ${where?.lng?.toFixed(5)}). ${note || ''}`.trim()
  return (
    <details className="panel" style={{ marginTop: '1rem' }}>
      <summary style={{ cursor: 'pointer', fontWeight: 600 }}><Ic n="signal" /> {t('no_data_title')}</summary>
      <p className="small">{t('no_data_help')}</p>
      <div className="calls">
        <a className="btn call" href={`sms:?body=${encodeURIComponent(body)}`}><Ic n="send" /> {t('send_sms')}</a>
        <a className="btn call" href="tel:117"><Ic n="phone" /> 117</a>
      </div>
    </details>
  )
}

/* When this place already has a photo that is due again: show it, so the new one is taken from the same angle. */
export function Followup({ where }) {
  const { t, lang } = useT()
  const [fp, setFp] = useState(null)
  useEffect(() => { if (where?.spot_id) get('/api/followup', { spot_id: where.spot_id, lang }).then(setFp).catch(() => setFp(null)) }, [where?.spot_id])
  if (!fp?.due) return null
  return (
    <div className="notice warn">
      {fp.previous && <SecureImg src={photoUrl('report', fp.previous.id)} alt="" style={{ width: 110, borderRadius: 10 }} />}
      <div><b>{t('followup_needed')}</b>{fp.previous && <div className="small">{t('previous_photo')}: {fp.previous.at}</div>}
        <div className="small">{t('same_angle_hint')}</div></div>
    </div>)
}

function untilText(iso, t) {
  const ms = new Date(iso) - Date.now()
  if (ms <= 0) return null
  const h = Math.floor(ms / 3600000), m = Math.max(1, Math.round((ms % 3600000) / 60000))
  return h >= 48 ? `${Math.round(h / 24)} ${t('days_short')}` : h ? `${h} ${t('hours_short')} ${m} ${t('min_short')}` : `${m} ${t('min_short')}`
}

const ACT = a => (a.startsWith('moved:') ? 'act_moved' : `act_${a}`)

function ReplyBox({ r, onDone }) {
  const { t, lang } = useT()
  const [text, setText] = useState('')
  const [photo, setPhoto] = useState(null)
  const [busy, setBusy] = useState(false)
  const send = async () => {
    setBusy(true)
    const f = new FormData(); f.append('text', text); f.append('lang', lang)
    if (photo) f.append('photo', photo)
    try { await postForm(`/api/reports/${r.id}/reply`, f); onDone() } catch {}
    setBusy(false)
  }
  return (
    <div className="ask-box">
      <b><Ic n="ask" /> {t('mr_gn_asked')}:</b> “{r.info_request.question}”
      <textarea className="input" value={text} onChange={e => setText(e.target.value)} placeholder={t('mr_reply_ph')} />
      <div className="row" style={{ marginTop: '.5rem' }}>
        <label className="btn"><Ic n="camera" /> {photo ? '✓' : t('mr_add_photo')}<input type="file" accept="image/*" hidden onChange={async e => setPhoto(e.target.files?.[0] ? await shrinkPhoto(e.target.files[0]) : null)} /></label>
        <button className="btn primary" disabled={busy || (!text.trim() && !photo)} onClick={send}>{t('mr_reply')}</button>
      </div>
    </div>
  )
}

function Timeline({ r }) {
  const { t } = useT()
  const [open, setOpen] = useState(false)
  if (!r.history?.length) return null
  return (
    <details className="timeline" open={open} onToggle={e => setOpen(e.target.open)}>
      <summary>{t('mr_timeline')} ({r.history.length + 1})</summary>
      <ol>
        <li><span className="tl-at">{r.at}</span> {t('act_submitted')}</li>
        {r.history.map((h, i) => <li key={i}><span className="tl-at">{h.at}</span> {t(ACT(h.action))}{h.by ? ` · ${h.by}` : ''}{h.note ? ` — ${h.note}` : ''}</li>)}
      </ol>
    </details>
  )
}

/* Reports kept on this phone until the signal returns. */
export function Waiting() {
  const { t } = useT()
  const { items, sent } = useOutbox()
  const [busy, setBusy] = useState(false)
  if (!items.length) return sent ? <p className="notice ok" role="status"><Ic n="ok" /> {t('of_sent')}</p> : null
  return (
    <section className="notice warn waiting" role="status"><Ic n="signal" size={24} />
      <div className="grow"><b>{fill(t('of_waiting'), { n: items.length })}</b><div className="small">{items.map(i => i.label).join(', ')}</div></div>
      <button className="btn" disabled={busy} onClick={async () => { setBusy(true); await flush(); setBusy(false) }}><Ic n="send" /> {t('of_try')}</button></section>)
}

/* Every report sent by this person or from this phone, each with its four steps. What needs an answer comes first. */
export function MyReports({ user, refresh, onUpdate, onSignUp }) {
  const { t, lang } = useT()
  const [more, setMore] = useState({})              // the longer record, for people who signed in
  const [helps, setHelps] = useState([])
  const [, tick] = useState(0)
  const [again, setAgain] = useState(0)
  const [q, setQ] = useState('')
  const items = useMyTrack(`${refresh}-${again}`)
  useEffect(() => {
    if (!user) return
    get('/api/my_reports', { lang }).then(x => setMore(Object.fromEntries(x.map(r => [r.id, r])))).catch(() => {})
    get('/api/my_assist', { lang }).then(setHelps).catch(() => setHelps([]))
  }, [lang, refresh, again, user?.token])
  useEffect(() => { const id = setInterval(() => tick(x => x + 1), 30000); return () => clearInterval(id) }, [])
  if (items === null) return <p className="muted">{t('web_loading')}</p>
  const key = q.trim().toLowerCase().replace(/^#/, '')
  const hit = x => !key || `${x.ref} ${x.place || ''}`.toLowerCase().includes(key)
  const asks = r => more[r.id]?.info_request && !more[r.id].info_request.answered
  const list = items.filter(hit).sort((a, b) => (asks(b) ? 1 : 0) - (asks(a) ? 1 : 0))
  return (
    <div className="stack">
      <Waiting />
      {!user && <div className="notice"><Ic n="info" /><div className="grow">{t('trk_phone_only')}</div>
        {onSignUp && <button className="btn" onClick={onSignUp}>{t('guest_signup')}</button>}</div>}
      {!items.length && !helps.length && <div className="empty">{t('trk_none')}</div>}
      {items.length + helps.length > 3 && <input className="input mr-search" value={q} onChange={e => setQ(e.target.value)} placeholder={`${t('my_search')} (GC-…)`} aria-label={t('my_search')} />}
      {list.map(r => { const m = more[r.id]; return (
        <TrackCard key={r.id} r={r}>
          {m && <>
            {asks(r) && <ReplyBox r={m} onDone={() => setAgain(x => x + 1)} />}
            {m.info_request?.answered && <p className="small muted"><Ic n="ok" /> {t('mr_replied')}</p>}
            {m.next_photo_at && (untilText(m.next_photo_at, t)
              ? <p className="next-photo"><Ic n="clock" /> {fill(t('next_photo_in'), { t: untilText(m.next_photo_at, t) })}</p>
              : <div className="next-photo due"><Ic n="camera" /> <b>{t('next_photo_due')}</b>
                {onUpdate && <button className="btn" onClick={() => onUpdate(m)}>{t('send_update')}</button>}</div>)}
            {m.lines.map((l, i) => <p key={i} className="small">{{ warn: <Ic n="warn" />, alert: <Ic n="notice" />, safe: <Ic n="school" /> }[l.kind]} {l.text}
              {l.translated && <span className="badge mt" title={l.original}> {t('machine_translated_short')}</span>}</p>)}
            {m.return && <div className="notice ok"><Ic n="home" /><div><b>{t('rs_return_allowed')}</b> <span className="small">({m.return.by}, {m.return.at})</span>
              <div>“{m.return.note}” {m.return.translated && <span className="badge mt" title={`${t('original_text')}: ${m.return.original}`}>{t('machine_translated_short')}</span>}</div>
              <div className="small">{t('rs_return_watch')}</div></div></div>}
            <details className="timeline"><summary>{t('web_why')}</summary>
              <p className="small">{t(`level_${m.level}`)}{m.assessment_status === 'AI_UNAVAILABLE' && m.assessment_source !== 'MANUAL' ? ` (${t('as_temp')})` : ''}. {m.assessment_text}</p>
              {m.review_note && <p className="small"><Ic n="note" /> “{m.review_note}”</p>}</details>
            <Timeline r={m} /></>}
        </TrackCard>) })}
      {helps.filter(hit).length > 0 && <>
        <h2 className="group-h"><Ic n="assist" /> {t('mr_help_title')}</h2>
        {helps.filter(hit).map(h => <article key={h.id} className="track-card"><header><h3 aria-level="2">{t(`as_${h.type}`)}, {h.people} <Ic n="person" /></h3><span className="badge ref">{h.ref}</span></header>
          <p className="muted"><Ic n="pin" /> {h.place}<br /><Ic n="clock" /> {h.at}</p><p><b>{t(h.cs)}</b></p><Timeline r={h} /></article>)}
      </>}
    </div>
  )
}
export { useWhere }
