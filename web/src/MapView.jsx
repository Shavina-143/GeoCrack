import { Ic } from './icons'
import 'leaflet/dist/leaflet.css'
import { useEffect, useState } from 'react'
import { CircleMarker, GeoJSON, MapContainer, TileLayer, Tooltip } from 'react-leaflet'
import { get } from './api'
import { useT } from './i18n'

const NBRI_FILL = { 3: '#D32F2F', 2: '#E68A00', 1: '#E6C800' }
const REPORT = { red: '#CF2F2F', amber: '#E08E0B', yellow: '#D4B000', green: '#2E7D4F' }
let dsCache = null

/* NBRI level by DS division, rain in the last 24 h, reports and road hazards. */
export default function MapView({ demo, where, officer }) {
  const { t, lang } = useT()
  const [ds, setDs] = useState(dsCache)
  const [pts, setPts] = useState(null)
  const [show, setShow] = useState({ nbri: true, rain: true, reports: true, roads: true })
  useEffect(() => { if (!dsCache) get('/api/map/ds').then(d => { dsCache = d; setDs(d) }).catch(() => {}) }, [])
  useEffect(() => {
    get('/api/map/points', { lang, demo, lat: where?.lat, lng: where?.lng }).then(setPts).catch(() => setPts({ rain: [], reports: [], hazards: [] }))
  }, [lang, demo, where?.lat, where?.lng, officer])
  const centre = where && !officer ? [where.lat, where.lng] : [7.05, 80.75]
  const toggle = k => setShow(s => ({ ...s, [k]: !s[k] }))
  const lv = { 3: 'Level 3', 2: 'Level 2', 1: 'Level 1' }
  return (
    <div>
      <div className="map-tools" role="group" aria-label={t('web_layers')}>
        {[['nbri', <><Ic n="gov" /> {t('map_nbri')}</>], ['rain', <><Ic n="rain" /> {t('map_rain')}</>], ['reports', <><Ic n="pin" /> {t('map_reports')}</>], ['roads', <><Ic n="road" /> {t('road_alerts')}</>]]
          .map(([k, label]) => <button key={k} className="chip" aria-pressed={show[k]} onClick={() => toggle(k)}>{label}</button>)}
      </div>
      <div className="map-wrap">
        <MapContainer center={centre} zoom={where && !officer ? 10 : 8} scrollWheelZoom={false}>
          <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          {show.nbri && ds && <GeoJSON key="ds" data={ds} style={f => ({
            color: '#7A6A55', weight: .5, fillColor: NBRI_FILL[f.properties.level] || '#000', fillOpacity: f.properties.level ? .38 : 0 })}
            onEachFeature={(f, l) => l.bindTooltip(`${f.properties.ds} DS · ${f.properties.district} · NBRI ${lv[f.properties.level] || '–'}`)} />}
          {show.rain && pts?.rain.map((r, i) => (
            <CircleMarker key={`r${i}`} center={[r.lat, r.lng]} radius={4 + Math.min(r.mm, 200) / 12}
              pathOptions={{ color: '#2F6690', weight: 1, fillColor: '#2F6690', fillOpacity: .25 }}>
              <Tooltip>{r.ds} · {Math.round(r.mm)} mm / 24 h{r.next != null ? ` · +${Math.round(r.next)} mm` : ''}</Tooltip>
            </CircleMarker>))}
          {show.reports && pts?.reports.map((r, i) => (
            <CircleMarker key={`p${i}`} center={[r.lat, r.lng]} radius={9}
              pathOptions={{ color: '#fff', weight: 2, fillColor: REPORT[r.level] || '#777', fillOpacity: 1 }}>
              <Tooltip>{r.place} · {t(`level_${r.level}`)} · {Math.round(r.mm)} mm</Tooltip>
            </CircleMarker>))}
          {show.roads && pts?.hazards.map(h => (
            <CircleMarker key={h.id} center={[h.lat, h.lng]} radius={8}
              pathOptions={{ color: '#E5AC35', weight: 3, fillColor: '#5A4632', fillOpacity: 1 }}>
              <Tooltip><Ic n="road" /> {h.type} · {h.road || h.place} · {h.status_text}</Tooltip>
            </CircleMarker>))}
        </MapContainer>
        <div className="legend">
          <span><i style={{ background: '#D32F2F' }} />NBRI L3</span><span><i style={{ background: '#E68A00' }} />NBRI L2</span>
          <span><i style={{ background: '#E6C800' }} />NBRI L1</span>
          <span><i className="c" style={{ background: '#2F6690', opacity: .5 }} />{t('map_rain')} · {pts?.rain_mode === 'ditwah' ? t('map_rain_ditwah') : t('map_rain_live')}{pts && !pts.rain.length ? ` · ${t('map_rain_unavailable')}` : ''}</span>
          <span><i className="c" style={{ background: '#CF2F2F' }} />{t('map_reports')}</span>
          <span><i className="c" style={{ background: '#5A4632', outline: '2px solid #E5AC35' }} />{t('road_alerts')}</span>
          <span style={{ width: '100%', fontSize: '.75rem' }}>Boundaries: Survey Department of Sri Lanka (COD-AB). Rain: Open-Meteo (CC BY 4.0). Map: OpenStreetMap.</span>
        </div>
      </div>
    </div>
  )
}
