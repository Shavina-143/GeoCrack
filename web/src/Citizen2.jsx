import { Ic } from './icons'
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { CircleMarker, MapContainer, TileLayer, useMapEvents } from 'react-leaflet'
import { captcha, get, linkArea, post } from './api'
import { CallBack, Checked, Dot, HazardItem } from './common'
import { useT } from './i18n'
import { useEscape, useNet } from './ui'

export const fill = (text, v) => text.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '')
const LV = { red: 'red', amber: 'amber', yellow: 'yellow', advisory: 'green' }

/* ---------- DMC situation report (Cyclone Kaani etc.) ---------- */
export function SituationCard({ where, demo }) {
  const { t, lang } = useT()
  const [s, setS] = useState(null)
  useEffect(() => { get('/api/situation', { lang, district: where?.gn?.district || '', demo }).then(setS).catch(() => setS(null)) }, [lang, where?.gn?.district, demo])
  if (!s?.available) return null
  const n = v => (v == null ? '–' : Number(v).toLocaleString())
  return (
    <section className="sit-card">
      <div className="row"><h3 aria-level="2" className="grow"><Ic n="chart" /> {t('sit_title')}: {s.event_text || s.event}</h3>
        {s.yours && <span className="badge sos-badge"><Ic n="pin" /> {t('sit_yours')}</span>}</div>
      <div className="sit-grid">
        {[['people_affected', 'sit_affected'], ['deaths', 'sit_deaths'], ['injured', 'sit_injured'], ['missing', 'sit_missing'],
          ['houses_damaged', 'sit_houses'], ['safety_centres', 'sit_centres'], ['people_in_centres', 'sit_in_centres']]
          .filter(([k]) => s[k] != null).map(([k, l]) => <div key={k}><b>{n(s[k])}</b><span>{t(l)}</span></div>)}
      </div>
      <p className="small" style={{ margin: '.6rem 0 0' }}><b>{t('sit_districts')}:</b>{' '}
        {s.districts_text?.length ? s.districts_text.join(', ') : s.districts_count ? fill(t('sit_districts_n'), { n: s.districts_count }) : '–'}
        {s.worst && <> · {t('sit_worst')}: <b>{s.worst}</b></>}</p>
      <p className="small muted" style={{ margin: '.3rem 0 0' }}>{s.issuer} · {s.as_of}{s.demo ? ` · ${t('sit_demo')}` : ''} · <a href={s.source_url} target="_blank" rel="noreferrer">{s.source} <Ic n="out" /></a></p>
    </section>
  )
}

/* ---------- safety centres ---------- */
export function Shelters({ where }) {
  const { t, lang } = useT()
  const { back } = useNet()
  const [list, setList] = useState(null)        // false: could not be loaded, so never shown as "none"
  useEffect(() => { get('/api/shelters', { lat: where?.lat, lng: where?.lng, lang, ...linkArea }).then(setList).catch(() => setList(false)) }, [where?.lat, where?.lng, lang, back])
  return (
    <section className="section" style={{ marginTop: '1rem' }}>
      <h3 aria-level="2" style={{ marginBottom: '.6rem' }}><Ic n="school" /> {t('shelters_title')}</h3>
      {list === null ? <p className="muted">{t('web_loading')}</p> : list === false ? <div className="notice warn"><span className="ico"><Ic n="signal" /></span><div>{t('list_unknown')}</div></div> : !list.length ? <div className="notice info"><span className="ico"><Ic n="school" /></span><div>
          {t('shelters_none_15')}
          {where?.lat != null && <div style={{ marginTop: '.5rem' }}>
            <a className="btn small" href={`https://www.google.com/maps/search/school+OR+community+hall/@${where.lat},${where.lng},14z`}
              target="_blank" rel="noreferrer"><Ic n="map" /> {t('shelters_halls_map')} <Ic n="out" /></a>
            <div className="small muted" style={{ marginTop: '.3rem' }}>{t('shelters_halls_note')}</div></div>}
        </div></div>
        : list.slice(0, 5).map(s => (
          <div key={s.id} className={`item lv-${s.demo || s.check_old ? 'none' : 'green'}`}>
            <Dot level={s.demo || s.check_old ? 'none' : 'green'} icon="school" />
            <div className="grow"><h4 aria-level="3">{s.name} {s.demo && <span className="badge mt">demo</span>}</h4>
              <div className="sub">{s.place}{s.km != null ? ` · ${s.km} km` : ''}{s.capacity ? ` · ${t('shelter_capacity')} ${s.capacity}` : ''}</div>
              <Checked s={s} />
              {s.demo && <div className="sub"><Ic n="warn" /> {t('sh_example')}</div>}</div>
            <a className="btn" href={s.directions} target="_blank" rel="noreferrer"><Ic n="trip" /> {t('shelter_directions')}</a>
          </div>))}
    </section>
  )
}

/* ---------- GN notices ---------- */
export function Notices({ where }) {
  const { t, lang } = useT()
  const { back, off } = useNet()
  const [list, setList] = useState(null)
  useEffect(() => { if (where) get('/api/notices', { lat: where.lat, lng: where.lng, lang }).then(setList).catch(() => setList(false)) }, [where?.lat, where?.lng, lang, back])
  if (!where) return <p className="muted">{t(off ? 'list_unknown' : 'hm_no_place')}</p>
  if (list === null) return <p className="muted">{t('web_loading')}</p>
  if (list === false) return <div className="notice warn"><span className="ico"><Ic n="signal" /></span><div>{t('list_unknown')}</div></div>
  if (!list.length) return <div className="notice info"><span className="ico"><Ic n="notice" /></span><div>{t('notices_none')}</div></div>
  return list.map(n => (
    <article key={n.id} className={`warn-card lvl-${n.level}`}>
      <div className="warn-ico" aria-hidden="true"><Ic n="notice" /></div>
      <div className="grow">
        <div className="warn-tags"><span className="warn-level">{t(`lvl_${n.level}`)}</span><span className="warn-kind">{t(`nk_${n.kind}`)}</span>
          {n.translated && <span className="warn-kind" title={n.original}>{t('machine_translated_short')}</span>}</div>
        <h3 aria-level="2">{n.title}</h3><p>{n.message}</p>
        <div className="warn-meta small"><span><Ic n="gov" /> {t('notice_by')}: {n.by} (GN)</span><span><Ic n="pin" /> {n.area_text}</span><span><Ic n="clock" /> {n.at_text}</span></div>
      </div>
    </article>))
}

/* ---------- ask for help ---------- */
const ASSIST = ['tremor', 'missing', 'transport', 'food_water', 'medical', 'shelter', 'other']
const TREMOR_Q = [['strength', ['weak', 'strong', 'fell']], ['damage', ['none', 'cracks', 'house']], ['action', ['stayed', 'outside']]]
export function AssistForm({ where, initial = '', go }) {
  const { t } = useT()
  const [kind, setKind] = useState(initial)
  const [tr, setTr] = useState({})
  const [people, setPeople] = useState(1)
  const [note, setNote] = useState('')
  const [done, setDone] = useState(null)
  const [busy, setBusy] = useState(false)
  const [phone, setPhone] = useState('')
  const send = async () => {
    setBusy(true)
    try {
      setDone(await post('/api/assist', { type: kind, people, note, lat: where.lat, lng: where.lng, contact_phone: phone,
        recaptcha: await captcha('assist'), ...(kind === 'tremor' ? { tremor: tr } : {}) }))
    } catch (e) { setDone({ error: true, code: e.code }) }
    setBusy(false)
  }
  if (done && !done.error) return <>
    <div className="notice ok big"><span className="ico"><Ic n="ok" /></span><div><b>{fill(t('assist_sent'), { ref: done.ref })}</b></div></div>
    {kind === 'missing' && <div className="notice bad" style={{ marginTop: '.7rem' }}><span className="ico"><Ic n="phone" /></span><div>
      <b>{t('missing_call')}</b>
      <div className="row" style={{ marginTop: '.5rem' }}><a className="btn danger" href="tel:119"><Ic n="phone" /> 119</a><a className="btn danger" href="tel:117"><Ic n="phone" /> 117</a></div></div></div>}
    {kind === 'tremor' && ['cracks', 'house'].includes(tr.damage) && <div className="notice warn" style={{ marginTop: '.7rem' }}><span className="ico"><Ic n="slope" /></span><div>
      <b>{t('tr_crack_next')}</b>{go && <div style={{ marginTop: '.5rem' }}><button className="btn primary" onClick={() => go('crack')}><Ic n="slope" /> {t('tile_crack')}</button></div>}</div></div>}
    {kind === 'tremor' && <div className="notice info" style={{ marginTop: '.7rem' }}><span className="ico"><Ic n="notice" /></span><div>{t('tr_watch')}</div></div>}
  </>
  return (
    <div className="panel">
      <fieldset className="tick"><legend>{t('assist_type')}</legend>
        {ASSIST.map(k => <label key={k} className={kind === k ? 'on' : ''}><input type="radio" name="assist" checked={kind === k} onChange={() => setKind(k)} />
          <span className="box" aria-hidden="true">{kind === k ? '✓' : ''}</span>{t(`as_${k}`)}</label>)}
      </fieldset>
      {kind === 'missing' && <div className="notice info small"><span className="ico"><Ic n="lock" /></span><div>{t('missing_private')}</div></div>}
      {kind === 'tremor' && <>
        {TREMOR_Q.map(([q, opts]) => <fieldset key={q} className="tick tremor-q"><legend>{t(`tr_${q}`)}</legend>
          {opts.map(o => <label key={o} className={tr[q] === o ? 'on' : ''}><input type="radio" name={`tr-${q}`} checked={tr[q] === o} onChange={() => setTr({ ...tr, [q]: o })} />
            <span className="box" aria-hidden="true">{tr[q] === o ? '✓' : ''}</span>{t(`tr_${q[0]}_${o}`)}</label>)}
        </fieldset>)}
        <div className="notice info small"><span className="ico"><Ic n="tremor" /></span><div>{t('tr_note')}</div></div>
      </>}
      {kind !== 'tremor' && <label className="field"><span>{t(kind === 'missing' ? 'missing_people' : 'assist_people')}</span>
        <input className="input" type="number" min="1" max="200" value={people} onChange={e => setPeople(e.target.value)} style={{ maxWidth: 120 }} /></label>}
      <label className="field"><span>{t(kind === 'missing' ? 'missing_note' : 'assist_note')}</span><textarea className="input" value={note}
        placeholder={kind === 'missing' ? t('missing_note_hint') : ''} onChange={e => setNote(e.target.value)} /></label>
      <div style={{ margin: '.2rem 0 .8rem' }}><CallBack value={phone} onChange={setPhone} /></div>
      <button className="btn primary big" disabled={!kind || !where || busy || (kind === 'tremor' && TREMOR_Q.some(([q]) => !tr[q]))} onClick={send}>{busy ? t('web_sending') : <><Ic n="assist" /> {t('assist_send')}</>}</button>
      {done?.error && <div className="notice bad" style={{ marginTop: '.7rem' }}>{t(done.code === 'too_many' ? 'too_many' : 'web_offline')}</div>}
    </div>
  )
}

/* ---------- trip check ---------- */
function Pick({ onPick }) { useMapEvents({ click: e => onPick([e.latlng.lat, e.latlng.lng]) }); return null }

function PlaceSearch({ value, onChange }) {
  const { t, lang } = useT()
  const [q, setQ] = useState('')
  const [hits, setHits] = useState([])
  const [map, setMap] = useState(false)
  const [pt, setPt] = useState(null)
  useEscape(() => setMap(false))
  useEffect(() => {
    if (q.trim().length < 2) { setHits([]); return }
    const id = setTimeout(() => get('/api/place_search', { q, lang }).then(setHits).catch(() => setHits([])), 250)
    return () => clearTimeout(id)
  }, [q, lang])
  return (
    <div className="place-search">
      {value ? <div className="here-box ok"><b><Ic n="pin" /> {value.label}</b><button className="btn ghost small" onClick={() => onChange(null)}><Ic n="close" /></button></div> : <>
        <input className="input" value={q} onChange={e => setQ(e.target.value)} placeholder={t('trip_search_ph')} aria-label={t('trip_to')} />
        {hits.length > 0 && <ul className="hits">{hits.map((h, i) => <li key={i}><button onClick={() => { onChange(h); setQ(''); setHits([]) }}>{h.label}</button></li>)}</ul>}
        <button className="btn" style={{ marginTop: '.5rem' }} onClick={() => setMap(true)}><Ic n="map" /> {t('trip_pick')}</button>
      </>}
      {map && createPortal(
        <div className="modal" role="dialog" aria-modal="true"><div className="modal-card">
          <div className="pick-map"><MapContainer center={[7.2, 80.7]} zoom={8}>
            <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            <Pick onPick={setPt} />{pt && <CircleMarker center={pt} radius={10} pathOptions={{ color: '#fff', weight: 3, fillColor: '#C62828', fillOpacity: 1 }} />}
          </MapContainer></div>
          <div className="row" style={{ justifyContent: 'flex-end', marginTop: '.8rem' }}>
            <button className="btn" onClick={() => setMap(false)}>{t('web_cancel')}</button>
            <button className="btn primary" disabled={!pt} onClick={() => { onChange({ label: `${pt[0].toFixed(4)}, ${pt[1].toFixed(4)}`, lat: pt[0], lng: pt[1] }); setMap(false) }}>{t('web_use_this')}</button>
          </div></div></div>, document.body)}
    </div>
  )
}

export function TripCheck({ where, demo }) {
  const { t, lang } = useT()
  const [to, setTo] = useState(null)
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const check = async () => {
    setBusy(true); setRes(null)
    try { setRes(await get('/api/trip', { from_lat: where.lat, from_lng: where.lng, to_lat: to.lat, to_lng: to.lng, lang, demo })) } catch { setRes({ error: true }) }
    setBusy(false)
  }
  const lv = { 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }
  return (
    <>
      <div className="panel trip-form">
        <label className="field"><span>{t('trip_from')}</span>
          <div className="here-box ok"><b><Ic n="pin" /> {t('trip_from_here')}: {where?.gn_line || '…'}</b></div></label>
        <label className="field" style={{ marginBottom: '.4rem' }}><span>{t('trip_to')}</span></label>
        <PlaceSearch value={to} onChange={v => { setTo(v); setRes(null) }} />
        <button className="btn primary big" style={{ marginTop: '1rem' }} disabled={!to || !where || busy} onClick={check}><Ic n="trip" /> {busy ? t('web_checking') : t('trip_check')}</button>
      </div>
      {res?.error && <div className="notice bad" style={{ marginTop: '1rem' }}>{t('web_offline')}</div>}
      {res && !res.error && <div className="stack" style={{ marginTop: '1rem' }}>
        <div className="panel">
          <div className="small muted">{fill(t('trip_km'), { km: res.km })}</div>
          <div><b>{t('trip_passes')}:</b> {res.districts.join(' → ')}</div>
          <a className="btn primary" style={{ marginTop: '.7rem' }} href={res.maps} target="_blank" rel="noreferrer"><Ic n="map" /> {t('trip_maps')} <Ic n="out" /></a>
        </div>
        <h3 aria-level="2" className="sub-h"><Ic n="closed" /> {t('trip_roads')} ({res.roads.length})</h3>
        {!res.roads.length ? <div className="notice info"><span className="ico"><Ic n="route" /></span><div>{t('trip_no_roads')}</div></div>
          : res.roads.map(r => r.verified ? <HazardItem key={r.id} h={r} /> : (
            <div key={r.id} className="item lv-amber"><Dot level="amber" icon="road" /><div className="grow">
              <h4 aria-level="3">{r.road} <span className="badge mt">{t('roads_unverified')}</span></h4><div className="sub">{r.title} · {r.place}</div>
              <a className="small" href={r.source_url} target="_blank" rel="noreferrer">{t('roads_source')}: {r.source} <Ic n="out" /></a></div></div>))}
        {res.nbri.length > 0 && <>
          <h3 aria-level="2" className="sub-h"><Ic n="gov" /> {t('trip_nbri')}</h3>
          {res.nbri.map((n, i) => <div key={i} className={`item lv-${{ 3: 'red', 2: 'amber', 1: 'yellow' }[n.level] || 'amber'}`}>
            <Dot level={{ 3: 'red', 2: 'amber', 1: 'yellow' }[n.level] || 'amber'} />
            <div className="grow"><h4 aria-level="3">{n.ds}, {n.district}</h4><div className="sub">{n.level ? t(lv[n.level]) : t('nbri_your_district')}</div></div></div>)}
        </>}
        <h3 aria-level="2" className="sub-h"><Ic n="warn" /> {t('trip_warnings')}</h3>
        {!res.warnings.length && !res.notices.length ? <div className="notice info"><span className="ico"><Ic n="gov" /></span><div>{t('trip_no_warnings')}</div></div> : null}
        {res.warnings.map(w => <div key={w.id} className={`item lv-${LV[w.level]}`}><Dot level={LV[w.level]} icon="warn" /><div className="grow">
          <h4 aria-level="3">{t(`lvl_${w.level}`)} · {w.title}</h4><div className="sub">{w.summary}</div>
          <a className="small" href={w.source_url} target="_blank" rel="noreferrer">{w.issuer} <Ic n="out" /></a></div></div>)}
        {res.notices.map(n => <div key={n.id} className={`item lv-${LV[n.level]}`}><Dot level={LV[n.level]} icon="notice" /><div className="grow">
          <h4 aria-level="3">{n.title}</h4><div className="sub">{n.message} · {n.area_text}</div></div></div>)}
      </div>}
    </>
  )
}
