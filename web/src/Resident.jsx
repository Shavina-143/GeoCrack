import { useEffect, useState } from 'react'
import { get, photoUrl, postForm, store, waitForJob } from './api'
import { Dot, EmergencyCard, HazardItem, Hero, LEVEL_NUM, NbriBanner, PhotoPicker, Progress, RainBar, StepHead, VoiceNote } from './common'
import { useT } from './i18n'

/* Where is the sign? The phone's location (GN found from Survey Department boundaries) or a demo place. */
function useWhere(lang) {
  const [places, setPlaces] = useState([])
  const [choice, setChoice] = useState(() => store.get('bimsanna_place', 'badulla-01'))
  const [loc, setLoc] = useState(null)
  const [locState, setLocState] = useState('')
  const [where, setWhere] = useState(null)
  useEffect(() => { get('/api/places', { lang }).then(setPlaces).catch(() => {}) }, [lang])
  useEffect(() => {
    const p = choice === 'here' && loc ? { lat: loc.lat, lng: loc.lng } : { spot_id: choice }
    if (choice === 'here' && !loc) return
    get('/api/where', { lang, ...p }).then(setWhere).catch(() => {})
    store.set('bimsanna_place', choice === 'here' ? 'badulla-01' : choice)
  }, [choice, loc, lang])
  const locate = () => {
    if (!navigator.geolocation) return setLocState('failed')
    setLocState('wait')
    navigator.geolocation.getCurrentPosition(
      p => { setLoc({ lat: p.coords.latitude, lng: p.coords.longitude }); setChoice('here'); setLocState('') },
      () => setLocState('failed'), { enableHighAccuracy: true, timeout: 15000 })
  }
  return { places, choice, setChoice, loc, locState, locate, where }
}

/* Hero status chip: is this district in today's NBRI warning? */
function NbriChip({ district }) {
  const { t, lang } = useT()
  const [n, setN] = useState(null)
  useEffect(() => { if (district) get('/api/nbri', { lang, district }).then(setN).catch(() => setN(null)) }, [district, lang])
  if (!n?.reachable || !n.your_district) return null
  return n.your_district_warned
    ? <span className="hero-chip warn"><span className="pulse" />{t('nbri_your_district')} ({n.your_district})</span>
    : <span className="hero-chip">🏛️ {t('nbri_not_your_district')} ({n.your_district})</span>
}

function WherePicker({ w }) {
  const { t } = useT()
  return (
    <div>
      <div className="row">
        <button className="btn" onClick={w.locate}>📍 {t('use_location')}</button>
        {w.locState === 'wait' && <span className="small muted">{t('location_wait')}</span>}
        {w.locState === 'failed' && <span className="small" style={{ color: 'var(--red)' }}>{t('location_failed')}</span>}
      </div>
      <label className="field" style={{ marginTop: '.8rem', marginBottom: '.5rem' }}><span>{t('or_pick_place')}</span>
        <select className="input" value={w.choice} onChange={e => w.setChoice(e.target.value)}>
          {w.loc && <option value="here">{t('my_location')}</option>}
          {w.places.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}
        </select>
      </label>
      {w.where && <div className="small muted">{t('sent_to_gn')}: <b style={{ color: 'var(--ink)' }}>{w.where.gn_line}</b></div>}
    </div>
  )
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
          <h2>{rest.length ? rest.join(' - ') : label}</h2>
          <p>{rest.length ? head : ''}{rest.length ? ' · ' : ''}{r.place}</p>
        </div>
      </div>
      {r.message && <div className="msg"><div className="small muted" style={{ marginBottom: '.2rem' }}>{t('your_message')}</div>{r.message}</div>}
      <div className="body">
        <div>
          {r.reasons?.length > 0 && <><h3>{t('reasons')}</h3><ul>{r.reasons.map((x, i) => <li key={i}>{x}</li>)}</ul></>}
          {r.signs && <p className="small muted">{t('ai_saw')}: {r.signs}</p>}
        </div>
        <div>
          <RainBar mm={r.rain_24h} />
          <p className="small muted">72 h: {Math.round(r.rain_72h)} mm · {r.rain_source}</p>
          {r.nbri_level > 0 && <p className="small">{t('nbro_level_here')}: <b>{t({ 3: 'level_red', 2: 'level_amber', 1: 'level_yellow' }[r.nbri_level])}</b></p>}
        </div>
      </div>
      <div style={{ padding: '0 1.3rem 1.3rem' }} className="stack">
        {r.gn_alerted && <div className="notice bad"><span className="ico">🛡️</span><div>{t('gn_alerted')}</div></div>}
        {r.level === 'red' && <div className="notice bad"><span className="ico">⚠️</span><div><b>{t('red_no_photo')}</b></div></div>}
        {r.level !== 'red' && r.follow_up_due_at && <div className="notice info"><span className="ico">📷</span><div>{t('next_photo_safe')}: <b>{r.follow_up_due_at}</b></div></div>}
        {(r.level === 'red' || r.level === 'amber') && <EmergencyCard hospitals={r.hospitals} />}
      </div>
    </div>
  )
}

function NoSignal({ where, note }) {
  const { t } = useT()
  const body = `BimSanna: ${t('sms_body')} ${where?.place || ''} (${where?.lat?.toFixed(5)}, ${where?.lng?.toFixed(5)}). ${note || ''}`.trim()
  return (
    <details className="panel" style={{ marginTop: '1rem' }}>
      <summary style={{ cursor: 'pointer', fontWeight: 600 }}>📶 {t('no_data_title')}</summary>
      <p className="small">{t('no_data_help')}</p>
      <div className="calls">
        <a className="btn call" href={`sms:?body=${encodeURIComponent(body)}`}>✉️ {t('send_sms')}</a>
        <a className="btn call" href="tel:117">📞 117</a>
      </div>
    </details>
  )
}

function SignForm({ where, demo, onSent }) {
  const { t, lang } = useT()
  const [photo, setPhoto] = useState(null)
  const [note, setNote] = useState('')
  const [voice, setVoice] = useState(null)
  const [job, setJob] = useState(null)
  const [err, setErr] = useState('')
  const [result, setResult] = useState(null)
  const [fp, setFp] = useState(null)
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
    if (where.spot_id && !where.spot_id.includes(',')) form.append('spot_id', where.spot_id)
    form.append('lat', where.lat); form.append('lng', where.lng)
    setResult(null)
    setJob({ state: 'running', steps: [{ key: 'pstep_received', done: false }] })
    try {
      const { job: id } = await postForm('/api/report', form)
      const s = await waitForJob(id, setJob)
      if (s.state === 'done') { setResult(s.result); setPhoto(null); setNote(''); setVoice(null); onSent?.() }
      else setErr(t('error_check'))
    } catch (e) {
      setJob(j => ({ ...(j || { steps: [] }), state: 'failed' }))
      setErr(e.status ? t('error_check') : t('web_offline'))
    }
  }
  const running = job?.state === 'running'
  return (
    <>
      <StepHead n="2">{t('step_photo2')}</StepHead>
      {fp?.due && (
        <div className="notice warn" style={{ marginBottom: '.8rem' }}>
          {fp.previous && <img src={photoUrl('report', fp.previous.id)} alt="" style={{ width: 110, borderRadius: 10 }} />}
          <div><b>{t('followup_needed')}</b>{fp.previous && <div className="small">{t('previous_photo')} · {fp.previous.at}</div>}
            <div className="small">{t('same_angle_hint')}</div></div>
        </div>
      )}
      <PhotoPicker file={photo} onChange={setPhoto} />
      <StepHead n="3">{t('step_note')}</StepHead>
      <textarea className="input" value={note} onChange={e => setNote(e.target.value)} placeholder={t('describe_note')} aria-label={t('describe_note')} />
      <div style={{ marginTop: '.6rem' }}><VoiceNote value={voice} onChange={setVoice} /></div>
      <div style={{ marginTop: '1.2rem' }}>
        <button className="btn primary big" onClick={send} disabled={running || !where}>{running ? t('web_sending') : t('check_button')}</button>
      </div>
      {err && <div className="notice bad" style={{ marginTop: '.8rem' }}>{err}</div>}
      {job && (running || job.state === 'failed') && <div style={{ marginTop: '1rem' }}><Progress title={t('progress_title')} steps={job.steps} state={job.state} /></div>}
      {job?.heard && <p className="small muted">{t('voice_heard')}: “{job.heard}”</p>}
      {result && <Result r={result} />}
      <NoSignal where={where} note={note} />
    </>
  )
}

function RoadForm({ where }) {
  const { t, lang } = useT()
  const [photo, setPhoto] = useState(null)
  const [road, setRoad] = useState('')
  const [note, setNote] = useState('')
  const [voice, setVoice] = useState(null)
  const [job, setJob] = useState(null)
  const [done, setDone] = useState(null)
  const [err, setErr] = useState('')
  const send = async () => {
    setErr('')
    if (!photo) return setErr(t('need_photo'))
    const form = new FormData()
    form.append('photo', photo)
    if (voice) form.append('audio', voice, 'note.wav')
    form.append('note', note); form.append('road', road); form.append('lang', lang)
    form.append('lat', where.lat); form.append('lng', where.lng)
    setDone(null)
    setJob({ state: 'running', steps: [{ key: 'pstep_received', done: false }] })
    try {
      const { job: id } = await postForm('/api/road', form)
      const s = await waitForJob(id, setJob)
      if (s.state === 'done') { setDone(s.result); setPhoto(null); setRoad(''); setNote(''); setVoice(null) } else setErr(t('error_check'))
    } catch (e) { setErr(e.status ? t('error_check') : t('web_offline')) }
  }
  const running = job?.state === 'running'
  return (
    <>
      <StepHead n="2">{t('step_photo2')}</StepHead>
      <PhotoPicker file={photo} onChange={setPhoto} />
      <StepHead n="3">{t('step_note')}</StepHead>
      <label className="field"><span>{t('road_name')}</span><input className="input" value={road} onChange={e => setRoad(e.target.value)} /></label>
      <textarea className="input" value={note} onChange={e => setNote(e.target.value)} placeholder={t('describe_note')} aria-label={t('describe_note')} />
      <div style={{ marginTop: '.6rem' }}><VoiceNote value={voice} onChange={setVoice} /></div>
      <div style={{ marginTop: '1.2rem' }}>
        <button className="btn primary big" onClick={send} disabled={running || !where}>{running ? t('web_sending') : t('send_road')}</button>
      </div>
      {err && <div className="notice bad" style={{ marginTop: '.8rem' }}>{err}</div>}
      {job && running && <div style={{ marginTop: '1rem' }}><Progress title={t('progress_road')} steps={job.steps} state={job.state} /></div>}
      {done && (
        <div className="notice ok" style={{ marginTop: '1rem' }}>
          <span className="ico">✅</span>
          <div><b>{t('road_sent')}</b><div className="small">{t('ai_saw')}: {done.type} · {done.blockage_text} · 🏛️ {done.gn}</div></div>
        </div>
      )}
    </>
  )
}

function MyReports({ refresh }) {
  const { t, lang } = useT()
  const [items, setItems] = useState(null)
  useEffect(() => { get('/api/my_reports', { lang }).then(setItems).catch(() => setItems([])) }, [lang, refresh])
  if (items === null) return null
  return (
    <div className="section">
      <h2>{t('my_reports')}</h2>
      {!items.length && <div className="empty">{t('no_my_reports')}</div>}
      {items.map(r => (
        <div key={r.id} className={`item lv-${r.level}`}>
          <Dot level={r.level} />
          <div className="grow">
            <h4>{r.place}</h4>
            <div className="sub">{t(`level_${r.level}`)} · {r.at}</div>
            <div className="lines">
              <div><span className="badge">{r.status_text}</span></div>
              {r.lines.map((l, i) => <div key={i}>{l.kind === 'warn' ? '⚠️ ' : l.kind === 'alert' ? '📣 ' : l.kind === 'safe' ? '🏫 ' : ''}{l.text}
                {l.translated && <span className="badge mt" title={l.original}> {t('machine_translated_short')}</span>}</div>)}
              {r.return && (
                <div className="notice ok" style={{ marginTop: '.5rem' }}>
                  <span className="ico">🏠</span>
                  <div><b>{t('rs_return_allowed')}</b> <span className="small muted">({r.return.by}, {r.return.at})</span>
                    <div>💬 “{r.return.note}” {r.return.translated && <span className="badge mt" title={`${t('original_text')}: ${r.return.original}`}>{t('machine_translated_short')}</span>}</div>
                    <div className="small">{t('rs_return_watch')}</div></div>
                </div>
              )}
            </div>
          </div>
        </div>
      ))}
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

export default function ResidentReport({ user, demo, w }) {
  const { t } = useT()
  const [mode, setMode] = useState('sign')
  const [sent, setSent] = useState(0)
  const where = w.where
  return (
    <div className="page">
      <Hero kicker={user?.name ? `${t('hello')}, ${user.name}` : null} title={t('web_h_resident')} sub={t('web_sub_resident')}
        chip={<NbriChip district={where?.gn?.district} />} />
      <div className="lift">
        <div className="mode" role="group">
          <button aria-pressed={mode === 'sign'} onClick={() => setMode('sign')}>
            <span className="mi">⛰️</span><span>{t('mode_sign')}</span></button>
          <button aria-pressed={mode === 'road'} onClick={() => setMode('road')}>
            <span className="mi">🚧</span><span>{t('mode_road')}</span></button>
        </div>
        <StepHead n="1">{t('step_where')}</StepHead>
        <WherePicker w={w} />
      </div>
      <div style={{ marginTop: '1rem' }}><NbriBanner district={where?.gn?.district || 'Badulla'} ds={where?.gn?.ds || ''} /></div>
      {mode === 'sign' ? <SignForm where={where} demo={demo} onSent={() => setSent(s => s + 1)} /> : <RoadForm where={where} />}
      {user?.id && <MyReports refresh={sent} />}
      <RoadsNear where={where} />
    </div>
  )
}

export { useWhere }
