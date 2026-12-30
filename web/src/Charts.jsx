import { useState } from 'react'
import { useT } from './i18n'

/* Charts for the dark dashboard, drawn by hand in SVG (no chart library to download on a phone).
   Lime and emerald are the brand; red, amber and yellow appear only where they mean a danger level. */

const polar = (cx, cy, r, turn) => [cx + r * Math.sin(turn * 2 * Math.PI), cy - r * Math.cos(turn * 2 * Math.PI)]
function arc(cx, cy, r, from, to) {
  const [x1, y1] = polar(cx, cy, r, from), [x2, y2] = polar(cx, cy, r, to)
  return `M${x1.toFixed(2)} ${y1.toFixed(2)}A${r} ${r} 0 ${to - from > .5 ? 1 : 0} 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`
}

/* One whole in up to five ordered parts. rows: [key, label, number]; every number is also in the legend. */
export function Donut({ rows, total, label }) {
  const [on, setOn] = useState(null)
  const sum = rows.reduce((s, r) => s + r[2], 0)
  const parts = rows.filter(r => r[2] > 0)
  let at = 0
  const picked = rows.find(r => r[0] === on)
  return (
    <div className="donut">
      <div className="donut-ring">
        <svg viewBox="0 0 120 120" aria-hidden="true">
          <circle className="donut-track" cx="60" cy="60" r="47" />
          {parts.map(([k, , n]) => {
            const from = at, to = at + n / sum
            at = to
            const cls = `donut-part s-${k}${on && on !== k ? ' dim' : ''}`, hover = { onPointerEnter: () => setOn(k), onPointerLeave: () => setOn(null) }
            return parts.length === 1 ? <circle key={k} className={cls} cx="60" cy="60" r="47" {...hover} />
              : <path key={k} className={cls} d={arc(60, 60, 47, from + .004, to - .004)} {...hover} />
          })}
        </svg>
        <div className="donut-mid"><b>{picked ? picked[2] : total}</b><span>{picked ? picked[1] : label}</span></div>
      </div>
      <ul className="donut-key">
        {rows.map(([k, name, n]) => (
          <li key={k} className={on && on !== k ? 'dim' : ''} onPointerEnter={() => setOn(k)} onPointerLeave={() => setOn(null)}>
            <span><i className={`s-${k}`} />{name}</span><b>{n}</b></li>))}
      </ul>
    </div>
  )
}

/* A curve that never swings above or below its own points (monotone cubic). */
function curve(p) {
  const n = p.length, d = [], m = []
  for (let i = 0; i < n - 1; i++) d[i] = (p[i + 1][1] - p[i][1]) / (p[i + 1][0] - p[i][0])
  for (let i = 0; i < n; i++) {
    const a = d[i - 1], b = d[i]
    m[i] = a === undefined ? b : b === undefined ? a : a * b <= 0 ? 0 : 2 * a * b / (a + b)
  }
  let s = `M${p[0][0]} ${p[0][1]}`
  for (let i = 0; i < n - 1; i++) {
    const h = (p[i + 1][0] - p[i][0]) / 3
    s += `C${p[i][0] + h} ${p[i][1] + m[i] * h} ${p[i + 1][0] - h} ${p[i + 1][1] - m[i + 1] * h} ${p[i + 1][0]} ${p[i + 1][1]}`
  }
  return s
}

/* Change over time, one series. days: [{day, n}]. Point at it, or use the arrow keys, to read a day. */
export function Area({ days, title }) {
  const [at, setAt] = useState(null)
  if (days.length < 2) return null
  const last = days.length - 1, i = at ?? last
  const max = Math.max(4, ...days.map(d => d.n))
  const pts = days.map((d, k) => [k / last * 100, 96 - d.n / max * 84])
  const line = curve(pts)
  const move = e => { const r = e.currentTarget.getBoundingClientRect(); setAt(Math.max(0, Math.min(last, Math.round((e.clientX - r.left) / r.width * last)))) }
  const key = e => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key]
    if (step) { e.preventDefault(); setAt(Math.max(0, Math.min(last, i + step))) }
  }
  return (
    <section className="panel area">
      <header><h3>{title}</h3><p aria-live="polite"><b>{days[i].n}</b><span>{days[i].day}</span></p></header>
      <div className="area-plot" role="group" tabIndex={0} aria-label={title} onPointerMove={move} onPointerLeave={() => setAt(null)} onKeyDown={key} onBlur={() => setAt(null)}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <defs><linearGradient id="area-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" className="af-top" /><stop offset="1" className="af-end" /></linearGradient></defs>
          {[12, 54].map(y => <line key={y} className="area-grid" x1="0" x2="100" y1={y} y2={y} />)}
          <path fill="url(#area-fill)" d={`${line}L100 100L0 100Z`} />
          <path className="area-line" d={line} />
          {at !== null && <line className="area-cross" x1={pts[i][0]} x2={pts[i][0]} y1="0" y2="100" />}
        </svg>
        <i className="area-dot" style={{ left: `${pts[i][0]}%`, top: `${pts[i][1]}%` }} />
      </div>
      <div className="bars-axis small muted" aria-hidden="true"><span>{days[0].day}</span><span>{days[last].day}</span></div>
      <div className="sr-only"><table><caption>{title}</caption><tbody>{days.map(d => <tr key={d.day}><th scope="row">{d.day}</th><td>{d.n}</td></tr>)}</tbody></table></div>
    </section>
  )
}

/* A share of a whole, as a half ring in the corner of a card. */
export function HalfRing({ share }) {
  const v = Math.max(0, Math.min(1, share || 0))
  return (
    <svg className="half-ring" viewBox="0 0 120 64" aria-hidden="true">
      <path className="hr-track" d={arc(60, 60, 50, -.25, .25)} />
      {v > 0 && <path className="hr-fill" d={arc(60, 60, 50, -.25, -.25 + v / 2)} />}
    </svg>
  )
}

/* Rain that has fallen, against the 75 / 100 / 150 mm lines that set the level. */
const TOP = 200
export function RainGauge({ mm, demo }) {
  const { t } = useT()
  const at = v => -.25 + Math.min(v, TOP) / TOP / 2
  return (
    <span className="rain-gauge" role="img" aria-label={`${t('rain_24h')}: ${Math.round(mm)} mm. 75 / 100 / 150 mm`}>
      <svg viewBox="-8 -6 176 100" aria-hidden="true">
        <path className="rg-track" d={arc(80, 80, 58, -.25, .25)} />
        {mm > 0 && <path className="rg-fill" d={arc(80, 80, 58, -.25, at(Math.max(2, mm)))} />}
        {[['yellow', 75, 100], ['amber', 100, 150], ['red', 150, TOP]].map(([c, a, b]) => <path key={c} className={`rg-zone lv-${c}`} d={arc(80, 80, 70, at(a) + .004, at(b) - .002)} />)}
        {[75, 100, 150].map(v => { const [x, y] = polar(80, 80, 81, at(v)); return <text key={v} x={x} y={y + 3} textAnchor={v === 150 ? 'start' : 'middle'}>{v}</text> })}
      </svg>
      <span className="rg-num" aria-hidden="true"><b>{Math.round(mm)}</b> mm</span>
      <span className="rg-cap" aria-hidden="true">{t('rain_24h')}{demo && <em>{t('demo_ditwah_short')}</em>}</span>
    </span>
  )
}
