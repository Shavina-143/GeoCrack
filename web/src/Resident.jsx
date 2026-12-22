import { Ic } from './icons'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { captcha, get, photoUrl, postForm, store, waitForJob } from './api'
import { SecureImg } from './Secure'
import 'leaflet/dist/leaflet.css'
import { CircleMarker, MapContainer, TileLayer, useMapEvents } from 'react-leaflet'
import { CallBack, Dot, EmergencyCard, HazardItem, HelpStrip, LEVEL_NUM, NbriAlert, PhotoPicker, Progress, RainBar, StepHead, VoiceNote, shrinkPhoto } from './common'
import { useT } from './i18n'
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

/* Hero status chip: is this district in today's NBRI warning? */
export function NbriChip({ district }) {
  const { t, lang } = useT()
  const [n, setN] = useState(null)
  useEffect(() => { if (district) get('/api/nbri', { lang, district }).then(setN).catch(() => setN(null)) }, [district, lang])
  if (!n?.reachable || !n.your_district) return null
  if (n.expired || n.no_warning) return <span className="hero-chip"><Ic n="gov" /> {t(n.expired ? 'nbri_expired' : 'nbri_no_warning')}</span>
  return n.your_district_warned
    ? <span className="hero-chip warn"><span className="pulse" />{t('nbri_your_district')} ({n.your_district})</span>
    : <span className="hero-chip"><Ic n="gov" /> {t('nbri_not_your_district')} ({n.your_district})</span>
}

/* Shown before the camera opens: safety first, then what makes a photo useful (the AI compares
   the crack against a coin). Same three lines as the assistant's photo answer. */
function PhotoTips() {
  const { t } = useT()
  return (
    <div className="notice warn photo-tips" style={{ marginBottom: '.8rem' }}>
      <span className="ico"><Ic n="camera" /></span>
      <ol>
        <li><b>{t('tip_safe')}</b></li>
        <li>{t('tip_coin')}</li>
        <li>{t('tip_two')}</li>
      </ol>
    </div>
  )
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
        <h3>{t('web_pick_map')}</h3>
        <p className="small muted" style={{ margin: '.2rem 0 .6rem' }}>{t('web_pick_map_help')}</p>
        <div className="pick-map">
          <MapContainer center={pt || [7.0, 80.7]} zoom={pt ? 12 : 8}>
            <TileLayer attribution='&copy; OpenStreetMap' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            <ClickToPick onPick={setPt} />
            {pt && <CircleMarker center={pt} radius={10} pathOptions={{ color: '#fff', weight: 3, fillColor: '#CF2F2F', fillOpacity: 1 }} />}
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

export function WherePicker({ w, compact }) {
  const { t } = useT()
  const [mapOpen, setMapOpen] = useState(false)
  return (
    <div>
      <div className="row">
        <button className="btn primary" onClick={w.locate}><Ic n="pin" /> {t('use_location')}</button>
        <button className="btn" onClick={() => setMapOpen(true)}><Ic n="map" /> {t('web_pick_map')}</button>
        {w.locState === 'wait' && <span className="small muted">{t('location_wait')}</span>}
      </div>
      {LOC_MSG[w.locState] && <div className="notice warn small" style={{ marginTop: '.6rem' }}><span className="ico"><Ic n="pin" /></span><div>{t(LOC_MSG[w.locState])}</div></div>}
      {mapOpen && <MapPicker start={w.where} onClose={() => setMapOpen(false)} onDone={([lat, lng]) => { w.setPoint(lat, lng); setMapOpen(false) }} />}
      <div className={`here-box${w.where ? ' ok' : ''}`} aria-live="polite">
        {w.pending || w.locState === 'wait' ? <span className="muted"><Ic n="wait" /> {t('location_wait')}</span>
          : w.where ? <>
            <span className="here-src"><Ic n={{ gps: 'pin', map: 'map' }[w.where.src] || 'demo'} /> {t({ gps: 'web_using_gps', map: 'web_using_map' }[w.where.src] || 'web_using_demo')}</span>
            <b>{w.where.gn_line}</b>
            <span className="small muted">{t('sent_to_gn')}: <b>{(w.where.gn_line || '').split(' · ')[0]}</b></span>
            {w.where.src === 'gps' && w.where.acc > 1000 && <span className="small" style={{ color: 'var(--warn, #9a5b00)' }}><Ic n="warn" /> {t('web_loc_rough').replace('{km}', Math.round(w.where.acc / 1000))}</span>}
            {w.where.src !== 'demo' && w.editAddr && <label className="addr-field">
              <span className="small">{t('addr_label')}</span>
              <input className="input" value={w.addr} maxLength={200} onChange={e => w.editAddr(e.target.value)}
                placeholder={w.addrState === 'wait' ? t('addr_wait') : t('addr_placeholder')} />
              <span className="small muted">{w.addrState === 'found' ? t('addr_found') : w.addrState === 'none' ? t('addr_none') : ''} {t('addr_gn_note')}</span>
            </label>}</>
          : <span className="muted">{t('web_no_place')}</span>}
      </div>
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
const newRef = () => (window.crypto?.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`)

function SavedNote({ saved, err, onRetry, running }) {
  const { t } = useT()
  return <>
    {saved?.ref && <div className="notice ok" style={{ marginTop: '.8rem' }} role="status"><span className="ico"><Ic n="ok" /></span><div><b>{t('as_saved_ref').replace('{ref}', saved.ref)}</b></div></div>}
    {err && <div className="notice bad" style={{ marginTop: '.8rem' }} role="alert"><div>{err}</div>
      {onRetry && !running && <button className="btn" style={{ marginLeft: 'auto' }} onClick={onRetry}><Ic n="refresh" /> {t('web_retry')}</button>}</div>}
  </>
}

function Result({ r }) {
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
          {r.reasons?.length > 0 && <><h3>{t('reasons')}</h3><ul>{r.reasons.map((x, i) => <li key={i}>{x}</li>)}</ul></>}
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

export function SignForm({ where, demo, onSent }) {
  const { t, lang } = useT()
  const [photo, setPhoto] = useState(null)
  const [note, setNote] = useState('')
  const [voice, setVoice] = useState(null)
  const [job, setJob] = useState(null)
  const [err, setErr] = useState('')
  const [result, setResult] = useState(null)
  const [fp, setFp] = useState(null)
  const [saved, setSaved] = useState(null)
  const [phone, setPhone] = useState('')
  const ref = useRef(null)
  useEffect(() => { ref.current = null }, [photo])     // a new photo is a new report
  useEffect(() => {
    if (!where?.spot_id) return
    setResult(null)
    get('/api/followup', { spot_id: where.spot_id, lang }).then(setFp).catch(() => setFp(null))
  }, [where?.spot_id])

  const send = async () => {
    setErr('')
    if (!photo) return setErr(t('need_photo'))
    const form = new FormData()
    form.append('photo', photo)
    if (voice) form.append('audio', voice, 'note.wav')
    form.append('note', note); form.append('lang', lang); form.append('demo', demo ? 'true' : 'false')
    form.append('address', where.address || '')
    if (where.src === 'demo') form.append('spot_id', where.spot_id)
    form.append('lat', where.lat); form.append('lng', where.lng)
    if (!ref.current) ref.current = newRef()
    form.append('client_ref', ref.current)
    form.append('contact_phone', phone)
    form.append('recaptcha', await captcha('report'))
    setResult(null); setSaved(null)
    setJob({ state: 'running', steps: [{ key: 'pstep_received', done: false }] })
    let stored = null
    try {
      const r = await postForm('/api/report', form)
      stored = r; setSaved(r)                    // saved on the server: never "failed" from here on
      const s = await waitForJob(r.job, setJob)
      if (s.state === 'done') { setResult(s.result); ref.current = null; setPhoto(null); setNote(''); setVoice(null); onSent?.() }
      else setErr(t('error_check'))
    } catch (e) {
      setJob(j => ({ ...(j || { steps: [] }), state: 'failed' }))
      // Not saved -> say so and offer the same submission again. Saved -> it is safe in My reports.
      setErr(stored ? t('as_pending') : e.code === 'too_many' ? t('too_many') : e.code === 'save_failed' ? t('save_failed') : e.status ? t('error_check') : t('send_unsure'))
    }
  }
  const running = job?.state === 'running'
  return (
    <>
      <StepHead n="2">{t('step_photo2')}</StepHead>
      {fp?.due && (
        <div className="notice warn" style={{ marginBottom: '.8rem' }}>
          {fp.previous && <SecureImg src={photoUrl('report', fp.previous.id)} alt="" style={{ width: 110, borderRadius: 10 }} />}
          <div><b>{t('followup_needed')}</b>{fp.previous && <div className="small">{t('previous_photo')} · {fp.previous.at}</div>}
            <div className="small">{t('same_angle_hint')}</div></div>
        </div>
      )}
      {!photo && <PhotoTips />}
      <PhotoPicker file={photo} onChange={setPhoto} />
      <StepHead n="3">{t('step_note')}</StepHead>
      <textarea className="input" value={note} onChange={e => setNote(e.target.value)} placeholder={t('describe_note')} aria-label={t('describe_note')} />
      <div style={{ marginTop: '.6rem' }}><VoiceNote value={voice} onChange={setVoice} /></div>
      <div style={{ marginTop: '.8rem' }}><CallBack value={phone} onChange={setPhone} /></div>
      <div style={{ marginTop: '1.2rem' }}>
        <button className="btn primary big" onClick={send} disabled={running || !where}>{running ? t('web_sending') : t('check_button')}</button>
      </div>
      <SavedNote saved={saved} err={err} running={running} onRetry={saved ? null : send} />
      {job && running && <div style={{ marginTop: '1rem' }}><Progress title={t('progress_title')} steps={job.steps} state={job.state} /></div>}
      {job?.heard && <p className="small muted">{t('voice_heard')}: “{job.heard}”</p>}
      {result && <Result r={result} />}
      <NoSignal where={where} note={note} />
    </>
  )
}

function Choice({ name, options, value, onChange, label }) {
  return (
    <fieldset className="tick" data-qa={name}>
      <legend>{label}</legend>
      {options.map(([v, text]) => (
        <label key={v} className={value === v ? 'on' : ''}>
          <input type="radio" name={name} value={v} checked={value === v} onChange={() => onChange(v)} />
          <span className="box" aria-hidden="true">{value === v ? '✓' : ''}</span>{text}
        </label>))}
    </fieldset>
  )
}

const BLOCKAGES = ['completely_blocked', 'one_lane_blocked', 'passable_with_caution']
const ROAD_TYPES = ['mud_or_landslide_debris', 'flood_water', 'fallen_tree', 'rocks_or_rockfall', 'road_collapse_or_crack', 'other']

export function RoadForm({ where }) {
  const { t, lang } = useT()
  const [blockage, setBlockage] = useState('')
  const [kind, setKind] = useState('')
  const [photo, setPhoto] = useState(null)
  const [road, setRoad] = useState('')
  const [note, setNote] = useState('')
  const [voice, setVoice] = useState(null)
  const [job, setJob] = useState(null)
  const [done, setDone] = useState(null)
  const [err, setErr] = useState('')
  const [saved, setSaved] = useState(null)
  const ref = useRef(null)
  useEffect(() => { ref.current = null }, [photo])
  const send = async () => {
    setErr('')
    if (!photo) return setErr(t('need_photo'))
    const form = new FormData()
    form.append('photo', photo)
    if (voice) form.append('audio', voice, 'note.wav')
    form.append('note', note); form.append('road', road); form.append('lang', lang)
    form.append('address', where.address || '')
    form.append('blockage', blockage === 'unsure' ? '' : blockage); form.append('hazard_type', kind)
    form.append('lat', where.lat); form.append('lng', where.lng)
    if (!ref.current) ref.current = newRef()
    form.append('client_ref', ref.current)
    setDone(null); setSaved(null)
    setJob({ state: 'running', steps: [{ key: 'pstep_received', done: false }] })
    let stored = null
    try {
      const r = await postForm('/api/road', form)
      stored = r; setSaved(r)
      const s = await waitForJob(r.job, setJob)
      if (s.state === 'done') { setDone(s.result); ref.current = null; setPhoto(null); setRoad(''); setNote(''); setVoice(null); setBlockage(''); setKind('') } else setErr(t('error_check'))
    } catch (e) {
      setJob(j => ({ ...(j || { steps: [] }), state: 'failed' }))
      setErr(stored ? t('as_pending') : e.code === 'too_many' ? t('too_many') : e.code === 'save_failed' ? t('save_failed') : e.status ? t('error_check') : t('send_unsure'))
    }
  }
  const running = job?.state === 'running'
  return (
    <>
      <StepHead n="2">{t('step_photo2')}</StepHead>
      <PhotoPicker file={photo} onChange={setPhoto} />
      <StepHead n="3">{t('step_note')}</StepHead>
      <Choice name="blockage" label={t('web_q_blocked')} value={blockage} onChange={setBlockage}
        options={[...BLOCKAGES.map(b => [b, t(`blk_${b}`)]), ['unsure', t('web_not_sure')]]} />
      <Choice name="kind" label={t('web_q_type')} value={kind} onChange={setKind}
        options={ROAD_TYPES.map(k => [k, t(`ht_${k}`)])} />
      <label className="field"><span>{t('road_name')}</span><input className="input" value={road} onChange={e => setRoad(e.target.value)} /></label>
      <textarea className="input" value={note} onChange={e => setNote(e.target.value)} placeholder={t('describe_note')} aria-label={t('describe_note')} />
      <div style={{ marginTop: '.6rem' }}><VoiceNote value={voice} onChange={setVoice} /></div>
      <div style={{ marginTop: '1.2rem' }}>
        <button className="btn primary big" onClick={send} disabled={running || !where}>{running ? t('web_sending') : t('send_road')}</button>
      </div>
      <SavedNote saved={saved} err={err} running={running} onRetry={saved ? null : send} />
      {job && running && <div style={{ marginTop: '1rem' }}><Progress title={t('progress_road')} steps={job.steps} state={job.state} /></div>}
      {done && (
        <div className="notice ok" style={{ marginTop: '1rem' }}>
          <span className="ico"><Ic n="ok" /></span>
          <div><b>{t('road_sent')}</b><div className="small">{t('ai_saw')}: {done.type} · {done.blockage_text} · <Ic n="gov" /> {done.gn}</div></div>
        </div>
      )}
    </>
  )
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

export function MyReports({ refresh, onUpdate }) {
  const { t, lang } = useT()
  const [items, setItems] = useState(null)
  const [helps, setHelps] = useState([])
  const [, tick] = useState(0)
  const [again, setAgain] = useState(0)
  const [q, setQ] = useState('')
  useEffect(() => { get('/api/my_reports', { lang }).then(setItems).catch(() => setItems([])) }, [lang, refresh, again])
  useEffect(() => { get('/api/my_assist', { lang }).then(setHelps).catch(() => setHelps([])) }, [lang, refresh])
  useEffect(() => { const id = setInterval(() => tick(x => x + 1), 30000); return () => clearInterval(id) }, [])
  if (items === null) return <p className="muted">{t('web_loading')}</p>
  const key = q.trim().toLowerCase().replace(/^#/, '')
  const hit = x => !key || `${x.ref} ${x.place || ''}`.toLowerCase().includes(key)
  const shownHelps = helps.filter(hit)
  return (
    <div className="section" style={{ marginTop: 0 }}>
      {!items.length && <div className="empty">{t('no_my_reports')}</div>}
      {items.length + helps.length > 2 && <input className="input mr-search" value={q} onChange={e => setQ(e.target.value)} placeholder={`${t('my_search')} (GC-…)`} aria-label={t('my_search')} />}
      {items.filter(hit).map(r => (
        <div key={r.id} className={`item lv-${r.level}`}>
          <Dot level={r.level} />
          <div className="grow">
            <h4>{r.place}</h4>
            <div className="sub">{t(`level_${r.level}`)}{r.assessment_status === 'AI_UNAVAILABLE' && r.assessment_source !== 'MANUAL' ? ` (${t('as_temp')})` : ''} · {r.at}</div>
            <div className="lines">
              {r.assessment_text && <div className={r.assessment_status === 'AI_UNAVAILABLE' && r.assessment_source !== 'MANUAL' ? 'manual-box citizen small' : 'small muted'}>
                {r.assessment_status === 'AI_UNAVAILABLE' && r.assessment_source !== 'MANUAL' && <b><Ic n="warn" /> {t('as_status_text')}<br /></b>}
                {r.assessment_source === 'MANUAL' && <><Ic n="ok" /> </>}{r.assessment_text}
                {r.review_note && <div><Ic n="note" /> “{r.review_note}”</div>}</div>}
              <div className="row" style={{ gap: '.35rem' }}><span className="badge ref">{r.ref}</span>
                <span className={`badge cs cs-${r.cs}`}>{t(r.cs)}</span>{r.kind === 'sos' && <span className="badge sos-badge"><Ic n="sos" /> {t('tile_sos')}</span>}</div>
              {r.info_request && !r.info_request.answered && <ReplyBox r={r} onDone={() => setAgain(x => x + 1)} />}
              {r.info_request?.answered && <div className="small muted"><Ic n="ok" /> {t('mr_replied')}</div>}
              {r.next_photo_at && (untilText(r.next_photo_at, t)
                ? <div className="next-photo"><Ic n="clock" /> {fill(t('next_photo_in'), { t: untilText(r.next_photo_at, t) })}</div>
                : <div className="next-photo due"><Ic n="camera" /> <b>{t('next_photo_due')}</b>
                    {onUpdate && <button className="btn primary" onClick={() => onUpdate(r)}>{t('send_update')}</button>}</div>)}
              {r.lines.map((l, i) => <div key={i}>{{ warn: <Ic n="warn" />, alert: <Ic n="notice" />, safe: <Ic n="school" /> }[l.kind]} {l.text}
                {l.translated && <span className="badge mt" title={l.original}> {t('machine_translated_short')}</span>}</div>)}
              {r.return && (
                <div className="notice ok" style={{ marginTop: '.5rem' }}>
                  <span className="ico"><Ic n="home" /></span>
                  <div><b>{t('rs_return_allowed')}</b> <span className="small muted">({r.return.by}, {r.return.at})</span>
                    <div><Ic n="note" /> “{r.return.note}” {r.return.translated && <span className="badge mt" title={`${t('original_text')}: ${r.return.original}`}>{t('machine_translated_short')}</span>}</div>
                    <div className="small">{t('rs_return_watch')}</div></div>
                </div>
              )}
              <Timeline r={r} />
            </div>
          </div>
        </div>
      ))}
      {shownHelps.length > 0 && <>
        <h3 className="sub-h"><Ic n="assist" /> {t('mr_help_title')}</h3>
        {shownHelps.map(h => <div key={h.id} className="item lv-amber"><Dot level="amber" icon="assist" /><div className="grow">
          <h4>{t(`as_${h.type}`)} · {h.people} <Ic n="person" /></h4><div className="sub">{h.place} · {h.at}</div>
          <div className="lines"><div className="row" style={{ gap: '.35rem' }}><span className="badge ref">{h.ref}</span><span className={`badge cs cs-${h.cs}`}>{t(h.cs)}</span></div>
            <Timeline r={h} /></div></div></div>)}
      </>}
    </div>
  )
}

function RoadsNear({ where }) {
  const { t, lang } = useT()
  const [items, setItems] = useState([])
  useEffect(() => {
    if (!where) return
    get('/api/hazards_near', { lat: where.lat, lng: where.lng, lang }).then(setItems).catch(() => setItems([]))
  }, [where?.lat, where?.lng, lang])
  return (
    <div className="section">
      <h2>{t('traffic_ahead')}</h2>
      {!items.length ? <div className="empty">{t('no_road_alerts')}</div> : items.map(h => <HazardItem key={h.id} h={h} />)}
    </div>
  )
}

export { useWhere }
