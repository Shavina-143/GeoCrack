import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { get, store } from './api'
import { useT } from './i18n'

export const LEVEL_NUM = { red: 3, amber: 2, yellow: 1, green: 0 }

/* Topographic contour lines, like an NBRI hazard map: rings around three hill tops,
   with ridges along the bottom that melt into the page. Drawn once, in code (no photo to download). */
function ring(cx, cy, r, seed) {
  const pts = []
  const n = 28
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2
    const k = 1 + .16 * Math.sin(3 * a + seed) + .09 * Math.sin(5 * a + seed * 1.7) + .05 * Math.cos(7 * a + seed * .6)
    pts.push([cx + Math.cos(a) * r * k * 1.35, cy + Math.sin(a) * r * k * .8])
  }
  let d = `M${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`
  for (let i = 0; i < n; i++) {               // Catmull-Rom -> cubic Bezier, closed
    const p0 = pts[(i - 1 + n) % n], p1 = pts[i], p2 = pts[(i + 1) % n], p3 = pts[(i + 2) % n]
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6]
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6]
    d += ` C${c1[0].toFixed(1)} ${c1[1].toFixed(1)} ${c2[0].toFixed(1)} ${c2[1].toFixed(1)} ${p2[0].toFixed(1)} ${p2[1].toFixed(1)}`
  }
  return d
}

const PEAKS = [[930, 150, 1.2], [260, 330, 3.1], [640, 520, 4.4]]
const TOPO = PEAKS.flatMap(([cx, cy, seed], p) =>
  Array.from({ length: 12 }, (_, i) => ({ d: ring(cx, cy, 22 + i * 30, seed + i * .22), key: `${p}-${i}`, major: i % 4 === 3 })))

export function Topo() {
  return (
    <svg className="topo" viewBox="0 0 1200 560" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {TOPO.map(c => <path key={c.key} d={c.d} className={c.major ? 'major' : ''} pathLength="1" />)}
      <circle cx="930" cy="150" r="5" className="peak" />
    </svg>
  )
}

/* Full-width hero. size: "lg" (start screens), "md" (pages), "sm" (forms). Children go under the text. */
export function Hero({ kicker, title, sub, size = 'md', chip, children, greet }) {
  return (
    <section className={`hero hero-${size}`}>
      <Topo />
      <div className="hero-in">
        {chip}
        {(kicker || greet) && <p className="kicker">{kicker || greet}</p>}
        {title && <h1>{title}</h1>}
        {sub && <p className="lede">{sub}</p>}
        {children}
      </div>
      <svg className="ridge" viewBox="0 0 1200 60" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 60 L0 34 C140 14 260 40 420 26 C560 14 640 44 800 30 C950 16 1060 38 1200 22 L1200 60 Z" />
      </svg>
    </section>
  )
}

export const Dot = ({ level }) => <span className={`dot lv-${level || 'none'}`} aria-hidden="true" />

export function StepHead({ n, children }) {
  // Labels already start with their number ("1 · Where is it?"); show that number in saffron.
  const m = typeof children === 'string' && children.match(/^\s*(\d+)\s*[·.)-]\s*(.*)$/)
  return <div className="step-head"><span className="n">{m ? m[1] : n}</span><h3>{m ? m[2] : children}</h3></div>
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
      <h3 style={{ marginBottom: '.6rem' }}>{t('emergency')}</h3>
      <div className="calls">
        {['117', '1990', '119'].map(n => <a key={n} className="btn call" href={`tel:${n}`}>📞 {n} · {t(`em_${n}`)}</a>)}
      </div>
      {hospitals && <p className="small" style={{ marginBottom: 0 }}><a href={hospitals} target="_blank" rel="noreferrer">{t('nearest_hospital')} ↗</a></p>}
    </div>
  )
}

/* Live camera inside the page. Works on laptops too (a file input with `capture` only opens a
   file picker there). Needs https or localhost; if it fails the person can still use the gallery. */
function CameraModal({ onShot, onClose }) {
  const { t } = useT()
  const video = useRef()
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
            <button type="button" className="btn" onClick={take}>📷 {t('web_take_photo')}</button>
            <button type="button" className="btn" onClick={() => gallery.current.click()}>🖼️ {t('web_gallery')}</button>
          </div>
        </div>
      ) : (
        <div className="photo-pick">
          <button type="button" className="dropzone" data-qa="camera" onClick={take}>
            <span className="cam">📷</span>{t('web_take_photo')}
          </button>
          <button type="button" className="btn gallery-btn" onClick={() => gallery.current.click()}>🖼️ {t('web_gallery')}</button>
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
      <b>🆘 {t('web_help_title')}</b>
      <div className="calls">
        {['117', '1990', '119'].map(n => <a key={n} className="btn call" href={`tel:${n}`}>📞 {n} · {t(`em_${n}`)}</a>)}
        {where?.lat != null && <a className="btn" href={`https://www.google.com/maps/search/hospital/@${where.lat},${where.lng},13z`}
          target="_blank" rel="noreferrer">🏥 {t('web_hospitals')} ↗</a>}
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
    try { new Notification(t('web_warn_title'), { body: fill('web_warn_district', { d: n.your_district }), icon: '/logo.svg', tag: key }) } catch {}
  }, [warned, perm, n?.link])

  if (!n) return null
  if (!n.reachable) return <NbriBanner district={district} ds={ds} />
  if (!warned) {
    if (n.no_warning || n.expired) return <NbriBanner district={district} ds={ds} />
    return <div className="notice info"><span className="ico">🏛️</span><div>
      {fill('web_warn_none_here', { list: n.districts.join(', '), d: n.your_district || district })}{' '}
      <a href={n.link} target="_blank" rel="noreferrer">{t('nbri_read_link')} ↗</a></div></div>
  }
  const lv = { 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }
  const col = { 3: 'red', 2: 'amber', 1: 'yellow' }
  const ask = async () => { try { setPerm(await Notification.requestPermission()) } catch {} }
  return (
    <section className={`alert-card${n.ds_level === 3 ? ' l3' : ''}`} role="alert">
      <div className="alert-head"><span className="alert-ico">⚠️</span><h2>{t('web_warn_title')}</h2></div>
      <p className="alert-lead">{fill('web_warn_district', { d: n.your_district })}
        {n.issued && <span className="muted small"> · {t('web_issued')} {localDate(n.issued, lang)}</span>}</p>
      {n.ds_name && <p className="alert-you">{fill('web_warn_yours', { ds: n.ds_name })}{' '}
        <b className={`lvl lv-${col[n.ds_level] || 'green'}`}>{n.ds_level ? t(lv[n.ds_level]) : t('nbro_none')}</b></p>}
      {(n.ds_rows || []).length > 0 && <>
        <p className="small" style={{ margin: '.6rem 0 .3rem', fontWeight: 700 }}>{fill('web_warn_areas', { d: n.your_district })}</p>
        <ul className="areas">{n.ds_rows.map(r => <li key={r.level}><Dot level={col[r.level]} /> <b>{t(lv[r.level])}:</b> {r.ds.join(', ')}</li>)}</ul>
      </>}
      {n.reading && <p className="small muted"><i>⏳ {t('nbri_reading')}</i></p>}
      <p className="alert-do">{t('web_warn_do')}</p>
      <div className="row">
        <a className="btn" href={n.link} target="_blank" rel="noreferrer">🏛️ {t('nbri_read_link')} ↗</a>
        {perm === 'default' && <button className="btn" onClick={ask}>🔔 {t('web_notify_on')}</button>}
        {perm === 'granted' && <span className="small muted">🔔 {t('web_notify_done')}</span>}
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
      {rec ? <button type="button" className="btn danger" onClick={stop}>⏹ {t('web_stop')}</button>
        : <button type="button" className="btn" onClick={start}>🎙️ {t('web_record')}</button>}
      {value && !rec && <>
        <span className="badge">✓ {t('web_recorded')}</span>
        <audio controls src={URL.createObjectURL(value)} style={{ height: 36 }} />
        <button type="button" className="btn ghost small" onClick={() => onChange(null)}>✕</button>
      </>}
    </div>
  )
}

export function Progress({ title, steps, state }) {
  const { t } = useT()
  return (
    <div className="panel" aria-live="polite">
      <h3 style={{ marginBottom: '.5rem' }}>{state === 'failed' ? t('pstep_failed') : title}</h3>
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
  if (!n.reachable) return <div className="notice info"><span className="ico">🏛️</span><div>{t('nbri_unreachable')} <a href={n.page || 'https://nbri.gov.lk'} target="_blank" rel="noreferrer">{t('nbri_read_link')} ↗</a></div></div>
  if (n.no_warning) return <div className="notice ok"><span className="ico">🏛️</span><div>{t('nbri_no_warning')} <a href={n.link} target="_blank" rel="noreferrer">{t('nbri_read_link')} ↗</a></div></div>
  if (n.expired) return <div className="notice info"><span className="ico">🏛️</span><div>{t('nbri_expired')}{n.issued ? ` ${t('nbri_last_one')} ${localDate(n.issued, lang)}.` : ''}{' '}
    <a href={n.link} target="_blank" rel="noreferrer">{t('nbri_read_link')} ↗</a></div></div>
  const lv = { 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }
  return (
    <div className="notice warn">
      <span className="ico">🏛️</span>
      <div>
        <b>{t('nbri_latest')}</b>{n.issued ? ` · ${n.issued}` : ''}
        {n.age_unknown && <div className="small"><i>{t('nbri_age_unknown')}</i></div>}
        <div>{t('nbri_districts')}: <b>{n.districts.join(', ')}</b></div>
        {n.your_district && <div>{n.your_district_warned ? <b>{t('nbri_your_district')} ({n.your_district}).</b> : `${t('nbri_not_your_district')} (${n.your_district}).`}</div>}
        {n.ds_name && <div>📍 {n.ds_name}: <b>{n.ds_level ? t(lv[n.ds_level]) : t('nbro_none')}</b></div>}
        {(n.ds_rows || []).map(r => <div key={r.level}><Dot level={{ 3: 'red', 2: 'amber', 1: 'yellow' }[r.level]} /> {t(lv[r.level])}: {r.ds.join(', ')}</div>)}
        {n.reading && <div className="muted"><i>⏳ {t('nbri_reading')}</i></div>}
        <a href={n.link} target="_blank" rel="noreferrer">{t('nbri_read_link')} ↗</a>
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
      <Dot level={h.status === 'cleared' ? 'green' : lv} />
      <div className="grow">
        <h4>🚧 {h.type}{h.road ? ` · ${h.road}` : ''}</h4>
        <div className="sub">{h.blockage_text} · {h.status_text} · {h.place}{h.km != null ? ` · ${h.km} km` : ''}</div>
        {h.gn_note && <div className="lines">💬 {h.gn_note}</div>}
        <a className="small" href={h.maps} target="_blank" rel="noreferrer">{t('open_maps')} ↗</a>
      </div>
    </div>
  )
}
