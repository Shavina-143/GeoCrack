import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useMemo, useState } from 'react'
import { CircleMarker, GeoJSON, MapContainer, Marker, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet'
import { get } from './api'
import { useNet } from './ui'
import { when } from './common'
import { Ic } from './icons'
import { useT } from './i18n'

const NBRI_FILL = { 3: '#C62828', 2: '#F59E0B', 1: '#FACC15' }
let dsCache = null

/* Pins: a filled shape with a dark outline, a picture and a word, so no meaning rests on colour alone.
   Round = road hazard. Triangle = sign on a slope. */
const ART = {
  blocked: '<circle cx="12" cy="12" r="8"/><path d="m6.4 6.4 11.2 11.2"/>', lane: '<path d="M7 20 9 4M17 20 15 4M12 5v3M12 11v3M12 17v3"/>', care: '<path d="M12 5v9M12 18.5v.5"/>',
  cleared: '<path d="m5 12 5 5 9-10"/>', ask: '<path d="M9 9a3 3 0 1 1 4 2.8c-.8.4-1 1-1 2M12 18v.3"/>', slope: '<path d="m4 18 6-10 4 6 2-3 4 7z"/>', me: '<circle cx="12" cy="12" r="5"/>',
}
const pin = (kind, level, word, on) => L.divIcon({
  className: '', iconSize: [48, 48], iconAnchor: [24, 24],
  html: `<span class="mpin mp-${kind} lv-${level}${on ? ' on' : ''}"><i><svg viewBox="0 0 24 24">${ART[kind]}</svg></i><b>${word.replace(/[&<>"]/g, '')}</b></span>`,
})
const ON_TOP = { blocked: 900, lane: 800, care: 700, ask: 600, cleared: -900 }       // a danger is never hidden under a cleared pin
const roadPin = h => (h.status === 'cleared' ? ['cleared', 'green', 'mp_cleared'] : h.status === 'reported' ? ['ask', 'none', 'mp_unchecked']
  : h.blockage === 'completely_blocked' ? ['blocked', 'red', 'mp_blocked'] : h.blockage === 'one_lane_blocked' ? ['lane', 'amber', 'mp_one_lane'] : ['care', 'yellow', 'mp_care'])

function Follow({ to }) {
  const map = useMap()
  useEffect(() => { if (to) map.setView([to.lat, to.lng], Math.max(map.getZoom(), 13)) }, [to])
  return null
}
function Zoom({ onZoom }) { const map = useMapEvents({ zoomend: () => onZoom(map.getZoom()) }); return null }

export default function MapView({ demo, where, officer }) {
  const { t, lang } = useT()
  const [ds, setDs] = useState(dsCache)
  const { back } = useNet()
  const [pts, setPts] = useState(null)
  const [show, setShow] = useState({ nbri: false, rain: false, reports: true })
  const [zoom, setZoom] = useState(where && !officer ? 11 : 8)
  const [sel, setSel] = useState(null)
  useEffect(() => { if (show.nbri && !dsCache) get('/api/map/ds').then(d => { dsCache = d; setDs(d) }).catch(() => {}) }, [show.nbri])
  useEffect(() => {
    get('/api/map/points', { lang, demo, lat: where?.lat, lng: where?.lng }).then(setPts).catch(() => setPts(p => p || { failed: true, rain: [], reports: [], hazards: [] }))
  }, [lang, demo, where?.lat, where?.lng, officer, back])
  const centre = where && !officer ? [where.lat, where.lng] : [7.05, 80.75]
  const roads = pts?.hazards || []
  const chosen = roads.find(h => h.id === sel)
  const icons = useMemo(() => Object.fromEntries(roads.map(h => { const [k, l, w] = roadPin(h); return [h.id, pin(k, l, t(w), h.id === sel)] })), [roads, sel, lang])
  const toggle = k => setShow(s => ({ ...s, [k]: !s[k] }))
  const row = h => { const [k, l, w] = roadPin(h); return (
    <button key={h.id} className={`map-row${h.id === sel ? ' on' : ''}`} aria-pressed={h.id === sel} onClick={() => setSel(h.id)}>
      <span className={`mpin flat mp-${k} lv-${l}`} aria-hidden="true"><i><svg viewBox="0 0 24 24" dangerouslySetInnerHTML={{ __html: ART[k] }} /></i></span>
      <span><b>{t(w)}: {h.type}</b><small>{h.road ? `${h.road}, ` : ''}{h.place}</small>{h.test && <small className="demo-tag"><Ic n="demo" /> {t('of_test_run')}</small>}</span></button>) }
  return (
    <div className="map-page">
      <div className={`map-wrap${zoom >= 11 ? ' near' : ''}`}>
        <MapContainer center={centre} zoom={where && !officer ? 11 : 8} scrollWheelZoom={false}>
          <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          <Zoom onZoom={setZoom} /><Follow to={chosen} />
          {show.nbri && ds && <GeoJSON key="ds" data={ds} style={f => ({
            color: '#5B6F75', weight: .6, fillColor: NBRI_FILL[f.properties.level] || '#000', fillOpacity: f.properties.level ? .38 : 0 })}
            onEachFeature={(f, l) => l.bindTooltip(`${f.properties.ds}, ${f.properties.district}. NBRI: ${f.properties.level ? t({ 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }[f.properties.level]) : '–'}`)} />}
          {show.rain && pts?.rain.map((r, i) => (
            <CircleMarker key={`r${i}`} center={[r.lat, r.lng]} radius={4 + Math.min(r.mm, 200) / 12} pathOptions={{ color: '#22629C', weight: 1.5, fillColor: '#22629C', fillOpacity: .25 }}>
              <Tooltip>{r.ds}: {Math.round(r.mm)} mm / 24 h{r.next != null ? ` (+${Math.round(r.next)} mm)` : ''}</Tooltip></CircleMarker>))}
          {show.reports && pts?.reports.map((r, i) => (
            <Marker key={`p${i}`} zIndexOffset={{ red: 400, amber: 200 }[r.level] || 0} position={[r.lat, r.lng]} icon={pin('slope', r.level || 'none', t('mp_sign'))} alt={`${t('mp_sign')}, ${r.place}`}>
              <Tooltip>{r.place}: {t(`level_${r.level}`)}</Tooltip></Marker>))}
          {where && !officer && <Marker position={[where.lat, where.lng]} icon={pin('me', 'none', t('mp_you'))} alt={t('mp_you')} interactive={false} />}
          {roads.map(h => <Marker key={h.id} position={[h.lat, h.lng]} icon={icons[h.id]} alt={`${t(roadPin(h)[2])}, ${h.type}`} zIndexOffset={ON_TOP[roadPin(h)[0]]} eventHandlers={{ click: () => setSel(h.id) }} />)}
        </MapContainer>
      </div>
      {chosen && <section className="map-card" aria-live="polite">{row(chosen)}
        <p className="muted"><Ic n="clock" /> {chosen.status_text}, {when(chosen.updated, lang)}</p>
        {chosen.gn_note && <p><Ic n="note" /> {chosen.gn_note}</p>}
        {chosen.maps && <a className="btn" href={chosen.maps} target="_blank" rel="noreferrer"><Ic n="out" /> {t('mp_other_way')}</a>}</section>}
      {pts && !roads.length && <p className="notice"><Ic n="info" /> {t(pts.failed ? 'list_unknown' : 'mp_none')}</p>}
      {roads.length > 0 && <section className="map-list"><h2 className="group-h">{t('mp_list')}</h2>{roads.filter(h => h.id !== sel).slice(0, 30).map(row)}</section>}
      <details className="sheet more"><summary><Ic n="level" /> {t('mp_layers')}</summary>
        <div className="map-tools">
          {[['reports', 'slope', 'map_reports'], ['nbri', 'gov', 'map_nbri'], ['rain', 'rain', 'map_rain']].map(([k, i, label]) => (
            <label key={k} className="switch"><input type="checkbox" checked={show[k]} onChange={() => toggle(k)} /><Ic n={i} /> {t(label)}</label>))}
          {show.nbri && <p className="map-key">{[3, 2, 1].map(n => <span key={n}><i style={{ background: NBRI_FILL[n] }} />{t({ 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }[n])}</span>)}</p>}
          {show.rain && <p className="small muted">{t(pts?.rain_mode === 'ditwah' ? 'map_rain_ditwah' : 'map_rain_live')}{pts && !pts.rain.length ? `. ${t('map_rain_unavailable')}` : ''}</p>}
        </div></details>
      <p className="small muted">Boundaries: Survey Department of Sri Lanka (COD-AB). Rain: Open-Meteo (CC BY 4.0). Map: OpenStreetMap.</p>
    </div>
  )
}
