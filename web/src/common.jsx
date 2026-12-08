import { useEffect, useRef, useState } from 'react'
import { get } from './api'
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

export function PhotoPicker({ file, onChange }) {
  const { t } = useT()
  const input = useRef()
  const [url, setUrl] = useState(null)
  useEffect(() => {
    if (!file) { setUrl(null); return }
    const u = URL.createObjectURL(file)
    setUrl(u)
    return () => URL.revokeObjectURL(u)
  }, [file])
  return (
    <div>
      <input ref={input} type="file" accept="image/*" capture="environment" hidden
        onChange={e => { onChange(e.target.files?.[0] || null); e.target.value = '' }} />
      {url ? (
        <div className="preview">
          <img src={url} alt="" />
          <button type="button" className="btn" onClick={() => input.current.click()}>{t('web_retake')}</button>
        </div>
      ) : (
        <button type="button" className="dropzone" onClick={() => input.current.click()}>
          <span className="cam">📷</span>
          {t('web_add_photo')}
        </button>
      )}
    </div>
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
  const lv = { 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }
  return (
    <div className="notice warn">
      <span className="ico">🏛️</span>
      <div>
        <b>{t('nbri_latest')}</b>{n.issued ? ` · ${n.issued}` : ''}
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
