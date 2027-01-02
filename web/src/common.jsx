import { Ic } from './icons'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { get, isGuest, store } from './api'
import { useT } from './i18n'
import { useEscape } from './ui'

export const LEVEL_NUM = { red: 3, amber: 2, yellow: 1, green: 0 }

/* Only for someone not signed in: a number the GN officer can call back (optional). */
export function CallBack({ value, onChange }) {
  const { t } = useT()
  if (!isGuest()) return null
  return (
    <label className="field callback"><span>{t('cb_label')}</span>
      <input className="input" type="tel" inputMode="tel" autoComplete="tel" value={value}
        onChange={e => onChange(e.target.value)} placeholder="07X XXX XXXX" /></label>)
}

/* A ready WhatsApp message with a link. The link says only which GN division it came from, never who shared it. */
export function ShareWhatsApp({ code, label, className = 'btn' }) {
  const { t } = useT()
  const link = `${location.origin}/report${code ? `?src=wa-${code}` : ''}`
  return <a className={className} href={`https://wa.me/?text=${encodeURIComponent(t('po_wa_text').replace('{link}', link))}`} target="_blank" rel="noreferrer"><Ic n="share" /> {label || t('po_wa')}</a>
}

/* Google Maps walking directions from here to a place (no API key: a normal Google Maps link). */
export const directionsUrl = (lat, lng) => `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}&travelmode=walking`

/* Page heading. On a wide screen it sits beside the content; on a phone it sits above. */
export function PageHead({ title, sub, onBack, back }) {
  return (
    <header className="page-head">
      {onBack && <button className="btn ghost back" onClick={onBack}><Ic n="back" /> {back}</button>}
      <h1>{title}</h1>
      {sub && <p className="lede">{sub}</p>}
    </header>
  )
}

/* The danger level as a number tile (3, 2, 1, 0). Things that are not a landslide level (roads, shelters,
   help requests) pass an icon instead, so their tile is never read as "Level 3". */
/* "2026-12-31 01:36" from the server becomes "Today, 01:36" or "31 Dec, 01:36" in the reader's language. */
export function when(s, lang) {
  const d = new Date(String(s || '').replace(' ', 'T'))
  if (Number.isNaN(d.getTime())) return s || ''
  const loc = { si: 'si-LK', ta: 'ta-LK' }[lang] || 'en-GB'
  const days = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 864e5)
  const si = lang === 'si' && { 0: 'අද', '-1': 'ඊයේ' }[days]                  // some phones have no Sinhala date words
  const day = si || days === 0 || days === -1 ? si || new Intl.RelativeTimeFormat(loc, { numeric: 'auto' }).format(days, 'day') : d.toLocaleDateString(loc, { day: 'numeric', month: 'short' })
  return `${day[0].toUpperCase()}${day.slice(1)}, ${d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`
}

/* How long ago an officer last checked a safety centre. Old checks are shown as a warning, never hidden. */
export function Checked({ s, officer }) {
  const { t } = useT()
  if (s.demo) return null
  const old = s.check_old
  return <div className={`sub checked${old ? ' old' : ''}`}><Ic n={old ? 'warn' : 'clock'} /> <span>{old ? t(officer ? 'sh_ck_old_of' : 'sh_ck_old') : s.checked_h < 1 ? t('sh_ck_now') : t('sh_ck_h').replace('{h}', s.checked_h)}</span></div>
}

export const Dot = ({ level, icon }) => <span className={`dot lv-${level || 'none'}${icon ? ' dot-ic' : ''}`} aria-hidden="true">{icon && <Ic n={icon} />}</span>

export function StepHead({ n, children }) {
  // Labels already start with their number ("1 · Where is it?"); show that number in the circle.
  const m = typeof children === 'string' && children.match(/^\s*(\d+)\s*[·.)-]\s*(.*)$/)
  return <div className="step-head"><span className="n">{m ? m[1] : n}</span><h3 aria-level="2">{m ? m[2] : children}</h3></div>
}

export function RainBar({ mm = 0 }) {
  const { t } = useT()
  const top = 200
  const pct = Math.min(mm, top) / top * 100
  const colour = mm >= 150 ? 'var(--red)' : mm >= 100 ? 'var(--amber)' : mm >= 75 ? 'var(--yellow)' : 'var(--rain)'
  return (
    <div>
      <div className="small muted">{t('rain_scale')}</div>
      <div className="rain-mm" style={{ color: colour }}>{Math.round(mm)} mm</div>
      <div className="rainbar" role="img" aria-label={`${Math.round(mm)} mm`}>
        <div className="fill" style={{ width: `${pct}%`, background: colour }} />
        {[[1, 75, 'var(--yellow)'], [2, 100, 'var(--amber)'], [3, 150, 'var(--red)']].map(([n, v, c]) =>
          <span key={n} className="mark" style={{ left: `${v / top * 100}%`, color: c }}>L{n}</span>)}
      </div>
      <div className="small muted">NBRI: L1 75 mm, L2 100 mm, L3 150 mm</div>
    </div>
  )
}

export function EmergencyCard({ hospitals }) {
  const { t } = useT()
  return (
    <div className="panel">
      <h3 aria-level="2" style={{ marginBottom: '.6rem' }}>{t('emergency')}</h3>
      <div className="calls">
        {['117', '1990', '119'].map(n => <a key={n} className="btn call" href={`tel:${n}`}><Ic n="phone" /> {n} · {t(`em_${n}`)}</a>)}
      </div>
      {hospitals && <p className="small" style={{ marginBottom: 0 }}><a href={hospitals} target="_blank" rel="noreferrer">{t('nearest_hospital')} <Ic n="out" /></a></p>}
    </div>
  )
}

/* Live camera inside the page. Works on laptops too (a file input with `capture` only opens a
   file picker there). Needs https or localhost; if it fails the person can still use the gallery. */
function CameraModal({ onShot, onClose }) {
  const { t } = useT()
  const video = useRef()
  useEscape(onClose)
  const [err, setErr] = useState('')
  useEffect(() => {
    let stream
    navigator.mediaDevices?.getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1600 } }, audio: false })
      .then(s => { stream = s; video.current.srcObject = s; video.current.play().catch(() => {}) })
      .catch(() => setErr(t('web_camera_failed')))
    return () => stream?.getTracks().forEach(tr => tr.stop())
  }, [])
  const shoot = () => {
    const v = video.current
    if (!v?.videoWidth) return
    const c = document.createElement('canvas')
    c.width = v.videoWidth; c.height = v.videoHeight
    c.getContext('2d').drawImage(v, 0, 0)
    c.toBlob(b => b && onShot(new File([b], `photo-${Date.now()}.jpg`, { type: 'image/jpeg' })), 'image/jpeg', .9)
  }
  return (
    createPortal(<div className="modal" role="dialog" aria-modal="true" aria-label={t('web_take_photo')}>
      <div className="modal-card camera">
        {err ? <div className="notice bad">{err}</div> : <video ref={video} playsInline muted />}
        <div className="row" style={{ justifyContent: 'center', marginTop: '.8rem' }}>
          <button type="button" className="btn" onClick={onClose}>{t('web_cancel')}</button>
          {!err && <button type="button" className="shutter" aria-label={t('web_capture')} onClick={shoot} />}
        </div>
      </div>
    </div>, document.body)
  )
}

/* Phone photos are often 4-8 MB. Shrink to 1600 px JPEG (~300-600 KB) before upload: much faster on
   mobile data and Gemini needs no more detail than that. Falls back to the original file. */
export async function shrinkPhoto(file, maxSide = 1600) {
  if (!file || !file.type?.startsWith('image/') || file.size < 700 * 1024) return file
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: 'from-image' })
    const k = Math.min(1, maxSide / Math.max(bmp.width, bmp.height))
    const c = document.createElement('canvas')
    c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k)
    c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height)
    const blob = await new Promise(r => c.toBlob(r, 'image/jpeg', .85))
    return blob && blob.size < file.size ? new File([blob], file.name.replace(/\.\w+$/, '') + '.jpg', { type: 'image/jpeg' }) : file
  } catch { return file }
}

export function PhotoPicker({ file, onChange: setFile }) {
  const onChange = async f => setFile(f ? await shrinkPhoto(f) : null)
  const { t } = useT()
  const gallery = useRef()
  const phoneCam = useRef()
  const [url, setUrl] = useState(null)
  const [camera, setCamera] = useState(false)
  useEffect(() => {
    if (!file) { setUrl(null); return }
    const u = URL.createObjectURL(file)
    setUrl(u)
    return () => URL.revokeObjectURL(u)
  }, [file])
  const canLive = !!navigator.mediaDevices?.getUserMedia && window.isSecureContext
  const take = () => (canLive ? setCamera(true) : phoneCam.current.click())
  const pick = e => { onChange(e.target.files?.[0] || null); e.target.value = '' }
  return (
    <div>
      <input ref={gallery} type="file" accept="image/*" hidden onChange={pick} />
      <input ref={phoneCam} type="file" accept="image/*" capture="environment" hidden onChange={pick} />
      {url ? (
        <div className="preview">
          <img src={url} alt="" />
          <div className="preview-acts">
            <button type="button" className="btn" onClick={take}><Ic n="camera" /> {t('web_take_photo')}</button>
            <button type="button" className="btn" onClick={() => gallery.current.click()}><Ic n="image" /> {t('web_gallery')}</button>
          </div>
        </div>
      ) : (
        <div className="photo-pick">
          <button type="button" className="dropzone" data-qa="camera" onClick={take}>
            <span className="cam"><Ic n="camera" /></span>{t('web_take_photo')}
          </button>
          <button type="button" className="btn gallery-btn" onClick={() => gallery.current.click()}><Ic n="image" /> {t('web_gallery')}</button>
        </div>
      )}
      {camera && <CameraModal onClose={() => setCamera(false)} onShot={f => { onChange(f); setCamera(false) }} />}
    </div>
  )
}

/* Always-visible help: emergency numbers and hospitals near the chosen place. */
export function HelpStrip({ where }) {
  const { t } = useT()
  return (
    <div className="help-strip">
      <b><Ic n="sos" /> {t('web_help_title')}</b>
      <div className="calls">
        {['117', '1990', '119'].map(n => <a key={n} className="btn call" href={`tel:${n}`}><Ic n="phone" /> {n} · {t(`em_${n}`)}</a>)}
        {where?.lat != null && <a className="btn" href={`https://www.google.com/maps/search/hospital/@${where.lat},${where.lng},13z`}
          target="_blank" rel="noreferrer"><Ic n="hospital" /> {t('web_hospitals')} <Ic n="out" /></a>}
      </div>
    </div>
  )
}

/* The NBRI warning as it applies to where the person is: "you are in a warning area", which DS
   areas NBRI named in that district, and the person's own DS level. Optional browser notification. */
function localDate(text, lang) {
  const d = new Date(text)
  if (isNaN(d)) return text
  try { return d.toLocaleString(`${lang}-LK`, { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) } catch { return text }
}

export function NbriAlert({ district, ds }) {
  const { t, lang } = useT()
  const [n, setN] = useState(null)
  const [perm, setPerm] = useState(() => (window.Notification ? Notification.permission : 'unsupported'))
  useEffect(() => {
    if (!district) return
    let live = true
    const load = () => get('/api/nbri', { lang, district, ds }).then(x => {
      if (!live) return
      setN(x)
      if (x.reading) setTimeout(load, 15000)
    }).catch(() => live && setN({ reachable: false }))
    load()
    return () => { live = false }
  }, [lang, district, ds])

  const warned = n?.reachable && n.your_district_warned
  const fill = (k, v) => t(k).replace(/\{(\w+)\}/g, (_, x) => v[x] ?? '')
  useEffect(() => {          // one notification per NBRI notice and district
    if (!warned || perm !== 'granted') return
    const key = `bimsanna_notified_${n.link}_${district}`
    if (store.get(key)) return
    store.set(key, true)
    try { new Notification(t('web_warn_title'), { body: fill('web_warn_district', { d: n.your_district }), icon: '/icon-192.png?v=3', tag: key }) } catch {}
  }, [warned, perm, n?.link])

  if (!n) return null
  if (!n.reachable) return <NbriBanner district={district} ds={ds} />
  if (!warned) {
    if (n.no_warning || n.expired) return <NbriBanner district={district} ds={ds} />
    return <div className="notice info"><span className="ico"><Ic n="gov" /></span><div>
      {fill('web_warn_none_here', { list: n.districts.join(', '), d: n.your_district || district })}{' '}
      <a href={n.link} target="_blank" rel="noreferrer">{t('nbri_read_link')} <Ic n="out" /></a></div></div>
  }
  const lv = { 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }
  const col = { 3: 'red', 2: 'amber', 1: 'yellow' }
  const ask = async () => { try { setPerm(await Notification.requestPermission()) } catch {} }
  return (
    <section className={`alert-card${n.ds_level === 3 ? ' l3' : ''}`} role="alert">
      <div className="alert-head"><span className="alert-ico"><Ic n="warn" /></span><h2>{t('web_warn_title')}</h2></div>
      <p className="alert-lead">{fill('web_warn_district', { d: n.your_district })}
        {n.issued && <span className="muted small"> · {t('web_issued')} {localDate(n.issued, lang)}</span>}</p>
      {n.ds_name && <p className="alert-you">{fill('web_warn_yours', { ds: n.ds_name })}{' '}
        <b className={`lvl lv-${col[n.ds_level] || 'green'}`}>{n.ds_level ? t(lv[n.ds_level]) : t('nbro_none')}</b></p>}
      {(n.ds_rows || []).length > 0 && <>
        <p className="small" style={{ margin: '.6rem 0 .3rem', fontWeight: 700 }}>{fill('web_warn_areas', { d: n.your_district })}</p>
        <ul className="areas">{n.ds_rows.map(r => <li key={r.level}><Dot level={col[r.level]} /> <b>{t(lv[r.level])}:</b> {r.ds.join(', ')}</li>)}</ul>
      </>}
      {n.reading && <p className="small muted"><i><Ic n="wait" /> {t('nbri_reading')}</i></p>}
      <p className="alert-do">{t('web_warn_do')}</p>
      <div className="row">
        <a className="btn" href={n.link} target="_blank" rel="noreferrer"><Ic n="gov" /> {t('nbri_read_link')} <Ic n="out" /></a>
        {perm === 'default' && <button className="btn" onClick={ask}><Ic n="bell" /> {t('web_notify_on')}</button>}
        {perm === 'granted' && <span className="small muted"><Ic n="bell" /> {t('web_notify_done')}</span>}
      </div>
    </section>
  )
}

/* Voice note. The browser records webm/mp4; Gemini wants WAV, so it is converted here (16 kHz mono). */
async function toWav(blob) {
  const ctx = new (window.AudioContext || window.webkitAudioContext)()
  const buf = await ctx.decodeAudioData(await blob.arrayBuffer())
  const rate = 16000
  const offline = new OfflineAudioContext(1, Math.ceil(buf.duration * rate), rate)
  const src = offline.createBufferSource()
  src.buffer = buf
  src.connect(offline.destination)
  src.start()
  const pcm = (await offline.startRendering()).getChannelData(0)
  const view = new DataView(new ArrayBuffer(44 + pcm.length * 2))
  const w = (o, s) => [...s].forEach((c, i) => view.setUint8(o + i, c.charCodeAt(0)))
  w(0, 'RIFF'); view.setUint32(4, 36 + pcm.length * 2, true); w(8, 'WAVE'); w(12, 'fmt ')
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true)
  view.setUint32(24, rate, true); view.setUint32(28, rate * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true)
  w(36, 'data'); view.setUint32(40, pcm.length * 2, true)
  pcm.forEach((s, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 0x7fff, true))
  ctx.close()
  return new Blob([view], { type: 'audio/wav' })
}

export function VoiceNote({ value, onChange }) {
  const { t } = useT()
  const [rec, setRec] = useState(null)
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) return null
  const start = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const r = new MediaRecorder(stream)
      const parts = []
      r.ondataavailable = e => parts.push(e.data)
      r.onstop = async () => {
        stream.getTracks().forEach(tr => tr.stop())
        try { onChange(await toWav(new Blob(parts, { type: r.mimeType }))) } catch { onChange(null) }
      }
      r.start()
      setRec(r)
    } catch { setRec(null) }
  }
  const stop = () => { rec?.stop(); setRec(null) }
  return (
    <div className="row">
      {rec ? <button type="button" className="btn danger" onClick={stop}><Ic n="stop" /> {t('web_stop')}</button>
        : <button type="button" className="btn" onClick={start}><Ic n="mic" /> {t('web_record')}</button>}
      {value && !rec && <>
        <span className="badge">✓ {t('web_recorded')}</span>
        <audio controls src={URL.createObjectURL(value)} style={{ height: 36 }} />
        <button type="button" className="btn ghost small" onClick={() => onChange(null)}><Ic n="close" /></button>
      </>}
    </div>
  )
}

export function Progress({ title, steps, state }) {
  const { t } = useT()
  return (
    <div className="panel" aria-live="polite">
      <h3 aria-level="2" style={{ marginBottom: '.5rem' }}>{state === 'failed' ? t('pstep_failed') : title}</h3>
      <ul className="progress">
        {steps.map((s, i) => (
          <li key={i} className={s.done ? 'done' : state === 'running' ? 'now' : ''}>
            <span className="mark">{s.done ? '✓' : ''}</span>{t(s.key)}
          </li>
        ))}
      </ul>
    </div>
  )
}

/* Newest NBRI warning from nbri.gov.lk, and the person's own DS level once the bulletin is read. */
export function NbriBanner({ district, ds }) {
  const { t, lang } = useT()
  const [n, setN] = useState(null)
  useEffect(() => {
    let live = true
    const load = () => get('/api/nbri', { lang, district, ds }).then(x => {
      if (!live) return
      setN(x)
      if (x.reading) setTimeout(load, 15000)
    }).catch(() => live && setN({ reachable: false }))
    load()
    return () => { live = false }
  }, [lang, district, ds])
  if (!n) return null
  if (!n.reachable) return <div className="notice info"><span className="ico"><Ic n="gov" /></span><div>{t('nbri_unreachable')} <a href={n.page || 'https://nbri.gov.lk'} target="_blank" rel="noreferrer">{t('nbri_read_link')} <Ic n="out" /></a></div></div>
  if (n.no_warning) return <div className="notice info"><span className="ico"><Ic n="gov" /></span><div>{t('nbri_no_warning')} <a href={n.link} target="_blank" rel="noreferrer">{t('nbri_read_link')} <Ic n="out" /></a></div></div>
  if (n.expired) return <div className="notice info"><span className="ico"><Ic n="gov" /></span><div>{t('nbri_expired')}{n.issued ? ` ${t('nbri_last_one')} ${localDate(n.issued, lang)}.` : ''}{' '}
    <a href={n.link} target="_blank" rel="noreferrer">{t('nbri_read_link')} <Ic n="out" /></a></div></div>
  const lv = { 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }
  return (
    <div className="notice warn">
      <span className="ico"><Ic n="gov" /></span>
      <div>
        <b>{t('nbri_latest')}</b>{n.issued ? ` · ${n.issued}` : ''}
        {n.age_unknown && <div className="small"><i>{t('nbri_age_unknown')}</i></div>}
        <div>{t('nbri_districts')}: <b>{n.districts.join(', ')}</b></div>
        {n.your_district && <div>{n.your_district_warned ? <b>{t('nbri_your_district')} ({n.your_district}).</b> : `${t('nbri_not_your_district')} (${n.your_district}).`}</div>}
        {n.ds_name && <div><Ic n="pin" /> {n.ds_name}: <b>{n.ds_level ? t(lv[n.ds_level]) : t('nbro_none')}</b></div>}
        {(n.ds_rows || []).map(r => <div key={r.level}><Dot level={{ 3: 'red', 2: 'amber', 1: 'yellow' }[r.level]} /> {t(lv[r.level])}: {r.ds.join(', ')}</div>)}
        {n.reading && <div className="muted"><i><Ic n="wait" /> {t('nbri_reading')}</i></div>}
        <a href={n.link} target="_blank" rel="noreferrer">{t('nbri_read_link')} <Ic n="out" /></a>
      </div>
    </div>
  )
}

export function Toast({ text, onDone }) {
  useEffect(() => { const id = setTimeout(onDone, 2800); return () => clearTimeout(id) }, [text])
  return text ? <div className="toast" role="status">{text}</div> : null
}

export function HazardItem({ h }) {
  const { t } = useT()
  const lv = h.blockage === 'completely_blocked' ? 'red' : h.blockage === 'one_lane_blocked' ? 'amber' : 'yellow'
  return (
    <div className={`item lv-${h.status === 'cleared' ? 'green' : lv}`}>
      <Dot level={h.status === 'cleared' ? 'green' : lv} icon="road" />
      <div className="grow">
        <h4 aria-level="3">{h.type}{h.road ? `, ${h.road}` : ''}</h4>
        <div className="sub">{h.blockage_text}, {h.status_text}<br />{h.place}{h.km != null ? `, ${h.km} km` : ''}</div>
        {h.test && <span className="demo-tag"><Ic n="demo" /> {t('of_test_run')}</span>}
        {h.gn_note && <div className="lines"><Ic n="note" /> {h.gn_note}</div>}
        <a className="btn" href={h.maps} target="_blank" rel="noreferrer"><Ic n="map" /> {t('open_maps')}</a>
      </div>
    </div>
  )
}
