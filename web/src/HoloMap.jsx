import { useEffect, useMemo, useRef, useState } from 'react'
import { get } from './api'
import { useT } from './i18n'
import { Ic } from './icons'
import { calm } from './ui'

/* The control-room map: DS divisions drawn as light on a tilted table, with a beam of light at every open case.
   Everything on it is real data: beam colour = the case's level, raised divisions = an NBRI warning there.
   Drag to turn it. The numbers on the beams are ordinary buttons, so they work with a keyboard too. */
const COL = { red: '#FF5A4F', amber: '#FFA03A', yellow: '#FFD447', green: '#4FD69A', road: '#9CC3C8' }
const RANK = { red: 4, amber: 3, yellow: 2, green: 1, road: 0 }
const NUM = { red: 3, amber: 2, yellow: 1, green: 0 }
const RISE = { 3: .085, 2: .055, 1: .03 }
const NBRI = { 3: '#FF5A4F', 2: '#FFA03A', 1: '#FFD447' }
const KX = Math.cos(7 * Math.PI / 180)
let dsCache = null

function thin(ring, tol = .007) {                 // fewer points: a shape this size needs no more
  const out = [ring[0]]
  for (const p of ring) { const q = out[out.length - 1]; if (Math.hypot(p[0] - q[0], p[1] - q[1]) > tol) out.push(p) }
  return out
}

function groups(cards, hazards) {
  const m = new Map()
  const add = (o, lat, lng) => {
    const k = `${lat.toFixed(2)},${lng.toFixed(2)}`
    if (!m.has(k)) m.set(k, { k, lat, lng, items: [] })
    m.get(k).items.push(o)
  }
  cards.filter(c => c.lat != null && c.stage !== 'resolved').forEach(c => add({ kind: 'incident', id: c.id, level: c.level, ref: c.ref, title: c.title, place: c.place }, c.lat, c.lng))
  hazards.filter(h => h.lat != null && !['cleared', 'dismissed'].includes(h.status)).forEach(h => add({ kind: 'hazard', id: h.id, level: 'road', title: h.type, place: h.place }, h.lat, h.lng))
  return [...m.values()].map(g => {
    g.items.sort((a, b) => RANK[b.level] - RANK[a.level])
    return { ...g, level: g.items[0].level, place: (g.items[0].place || '').split(',')[0] }
  }).sort((a, b) => RANK[b.level] - RANK[a.level] || b.items.length - a.items.length)
}

export default function HoloMap({ hazards = [], stamp, onOpen }) {
  const { t, lang } = useT()
  const box = useRef(), base = useRef(), top = useRef(), pins = useRef({})
  const [ds, setDs] = useState(dsCache)
  const [cards, setCards] = useState([])
  const [pick, setPick] = useState(null)
  useEffect(() => { if (!dsCache) get('/api/map/ds').then(d => { dsCache = d; setDs(d) }).catch(() => {}) }, [])
  useEffect(() => { get('/api/officer/board', { lang }).then(d => setCards(d.cards || [])).catch(() => {}) }, [lang, stamp])
  const gs = useMemo(() => groups(cards, hazards), [cards, hazards])
  const shapes = useMemo(() => (ds?.features || []).flatMap(f => {
    const g = f.geometry, polys = g.type === 'MultiPolygon' ? g.coordinates : [g.coordinates]
    return polys.map(p => ({ level: f.properties.level || 0, ring: thin(p[0]) })).filter(s => s.ring.length > 3)
  }), [ds])

  useEffect(() => {
    const el = box.current, cb = base.current.getContext('2d'), ct = top.current.getContext('2d')
    let W = 0, H = 0, raf = 0, last = 0, seen = true, yaw = calm() ? -.22 : -.75, dragFrom = null, touched = false
    const t0 = performance.now()
    // look at the middle of the open cases; with none, at the hill country
    const lats = gs.map(g => g.lat), lngs = gs.map(g => g.lng)
    const c = gs.length ? [(Math.min(...lats) + Math.max(...lats)) / 2, (Math.min(...lngs) + Math.max(...lngs)) / 2] : [7, 80.75]
    const span = Math.max(1.15, gs.length ? (Math.max(...lngs) - Math.min(...lngs)) * 1.45 : 0, gs.length ? (Math.max(...lats) - Math.min(...lats)) * 2 : 0)
    let cy, sy, fit = 1
    const P = (lng, lat, z = 0) => {
      const x = (lng - c[1]) * KX, y = lat - c[0]
      const rx = x * cy - y * sy, ry = x * sy + y * cy
      const k = 1 / (1 + ry * .34 / span * 1.2)                    // nearer is larger
      const s = Math.min(W, H * 1.9) / span * fit
      return [W * .5 + rx * s * k, H * .57 - ry * s * .6 * k - z * s * k, k]
    }
    const drawBase = () => {
      cy = Math.cos(yaw); sy = Math.sin(yaw)
      cb.clearRect(0, 0, W, H)
      cb.lineJoin = 'round'
      // floor grid
      cb.strokeStyle = 'rgba(95,214,207,.075)'; cb.lineWidth = 1; cb.beginPath()
      for (let i = -12; i <= 12; i++) {
        const a = i * .2
        let p = P(c[1] + a, c[0] - 2.4), q = P(c[1] + a, c[0] + 2.4); cb.moveTo(p[0], p[1]); cb.lineTo(q[0], q[1])
        p = P(c[1] - 2.4, c[0] + a); q = P(c[1] + 2.4, c[0] + a); cb.moveTo(p[0], p[1]); cb.lineTo(q[0], q[1])
      }
      cb.stroke()
      const path = (ring, z) => { cb.beginPath(); ring.forEach((p, i) => { const q = P(p[0], p[1], z); i ? cb.lineTo(q[0], q[1]) : cb.moveTo(q[0], q[1]) }); cb.closePath() }
      cb.fillStyle = 'rgba(38,120,124,.17)'; cb.strokeStyle = 'rgba(111,226,218,.38)'; cb.lineWidth = .8
      shapes.forEach(s => { if (!s.level) { path(s.ring, 0); cb.fill(); cb.stroke() } })
      shapes.filter(s => s.level).forEach(s => {                    // NBRI warning: the division stands up
        const z = RISE[s.level], col = NBRI[s.level]
        cb.globalAlpha = .16; cb.fillStyle = col
        for (let i = 0; i < s.ring.length; i++) {
          const a = s.ring[i], b = s.ring[(i + 1) % s.ring.length]
          const p = P(a[0], a[1]), q = P(b[0], b[1]), r = P(b[0], b[1], z), u = P(a[0], a[1], z)
          cb.beginPath(); cb.moveTo(p[0], p[1]); cb.lineTo(q[0], q[1]); cb.lineTo(r[0], r[1]); cb.lineTo(u[0], u[1]); cb.fill()
        }
        cb.globalAlpha = .3; path(s.ring, z); cb.fill(); cb.globalAlpha = .9; cb.strokeStyle = col; cb.stroke(); cb.globalAlpha = 1
      })
    }
    const height = g => (.11 + .05 * RANK[g.level]) * span / 1.6
    const place = () => {                                           // put the buttons on top of their beams
      // every number tile keeps its space; a name shows only where it covers nothing
      const used = gs.map(g => { const [x, y] = P(g.lng, g.lat, height(g)); return { g, box: [x - 14, y - 14, x + 14, y + 14] } })
      gs.forEach(g => {
        const b = pins.current[g.k]; if (!b) return
        const [x, y] = P(g.lng, g.lat, height(g))
        b.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`
        const wide = 26 + g.place.length * (lang === 'en' ? 7.5 : 9), left = x + wide > W - 6 && x - wide > 6
        b.classList.toggle('left', left)
        b.classList.toggle('edge', x + 250 > W); b.classList.toggle('up', y > H * .55)
        const r = left ? [x - wide, y - 14, x + 14, y + 14] : [x - 14, y - 14, x + wide, y + 14]
        const hit = used.some(u => u.g !== g && r[0] < u.box[2] && r[2] > u.box[0] && r[1] < u.box[3] && r[3] > u.box[1])
        b.classList.toggle('quiet', hit); if (!hit) used.push({ g, box: r })
      })
    }
    const drawTop = now => {
      ct.clearRect(0, 0, W, H)
      gs.forEach((g, i) => {
        const col = COL[g.level], [x, y, k] = P(g.lng, g.lat), [x2, y2] = P(g.lng, g.lat, height(g))
        const up = calm() ? 1 : Math.min(1, Math.max(0, (now - t0 - 700 - i * 90) / 500)), yt = y + (y2 - y) * up
        const gr = ct.createLinearGradient(0, y, 0, y2); gr.addColorStop(0, col + '10'); gr.addColorStop(1, col)
        ct.strokeStyle = gr; ct.lineWidth = 9; ct.globalAlpha = .22; ct.beginPath(); ct.moveTo(x, y); ct.lineTo(x2, yt); ct.stroke()
        ct.lineWidth = 2; ct.globalAlpha = 1; ct.beginPath(); ct.moveTo(x, y); ct.lineTo(x2, yt); ct.stroke()
        ct.strokeStyle = col; ct.fillStyle = col
        ct.beginPath(); ct.ellipse(x, y, 4 * k, 2.4 * k, 0, 0, 7); ct.fill()
        const ph = calm() ? .5 : ((now / 2600 + i * .23) % 1)       // rings on the ground; only Level 3 keeps pulsing
        if (g.level === 'red') { ct.globalAlpha = (1 - ph) * .8; ct.lineWidth = 1.5; ct.beginPath(); ct.ellipse(x, y, (6 + ph * 40) * k, (6 + ph * 40) * .6 * k, 0, 0, 7); ct.stroke() }
        else { ct.globalAlpha = .45; ct.lineWidth = 1; ct.beginPath(); ct.ellipse(x, y, 13 * k, 7.8 * k, 0, 0, 7); ct.stroke() }
        ct.globalAlpha = 1
      })
    }
    const size = () => {
      const r = el.getBoundingClientRect(), d = Math.min(2, window.devicePixelRatio || 1)
      W = r.width; H = r.height
      for (const cv of [base.current, top.current]) { cv.width = W * d; cv.height = H * d; cv.getContext('2d').setTransform(d, 0, 0, d, 0, 0) }
      cy = Math.cos(-.22); sy = Math.sin(-.22)                     // shrink until every beam fits inside the box
      for (fit = 1; fit > .35; fit *= .94) {
        if (gs.every(g => { const [x, y] = P(g.lng, g.lat, height(g)); return y > 24 && x > 22 && x < W - 22 })) break
      }
      drawBase(); place(); drawTop(performance.now())
    }
    const loop = now => {
      raf = requestAnimationFrame(loop)
      if (!seen || document.hidden || now - last < 32) return
      last = now
      const e = (now - t0) / 1500
      if (!touched && e < 1.03) { yaw = -.22 - .53 * Math.pow(1 - Math.min(1, e), 3); drawBase(); place() }
      drawTop(now)
    }
    const down = e => { if (e.target.closest('button,ul')) return; dragFrom = [e.clientX, yaw]; touched = true; el.setPointerCapture?.(e.pointerId) }
    const move = e => { if (!dragFrom) return; yaw = dragFrom[1] + (e.clientX - dragFrom[0]) * .005; drawBase(); place(); if (calm()) drawTop(e.timeStamp) }
    const up = () => { dragFrom = null }
    const ro = new ResizeObserver(size); ro.observe(el)
    const io = new IntersectionObserver(x => { seen = x[0].isIntersecting }); io.observe(el)
    el.addEventListener('pointerdown', down); el.addEventListener('pointermove', move); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up)
    if (!calm()) raf = requestAnimationFrame(loop)
    return () => { cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); el.removeEventListener('pointerdown', down); el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', up); el.removeEventListener('pointercancel', up) }
  }, [shapes, gs, lang])

  const click = g => (g.items.length === 1 ? onOpen(g.items[0]) : setPick(p => (p === g.k ? null : g.k)))
  return (
    <div className="holo" ref={box} role="group" aria-label={t('map_title')}>
      <canvas ref={base} aria-hidden="true" /><canvas ref={top} aria-hidden="true" />
      {gs.map(g => (
        <div key={g.k} className={`pin lv-${g.level}${pick === g.k ? ' open' : ''}`} ref={e => { pins.current[g.k] = e }}>
          <button onClick={() => click(g)} aria-expanded={g.items.length > 1 ? pick === g.k : undefined}
            aria-label={`${g.place}: ${g.level === 'road' ? t('cat_road') : t(`level_${g.level}`)} (${g.items.length})`}>
            <b>{g.level === 'road' ? <Ic n="road" /> : NUM[g.level]}</b><span>{g.place}{g.items.length > 1 && <i>{g.items.length}</i>}</span></button>
          {pick === g.k && <ul>{g.items.map(x => <li key={x.id}><button onClick={() => { setPick(null); onOpen(x) }}><i className={`dot lv-${x.level}`} /><span>{x.title}</span>{x.ref && <small>{x.ref}</small>}</button></li>)}</ul>}
        </div>))}
    </div>
  )
}
