import { useEffect, useRef, useState } from 'react'
import { captcha, get, postForm, waitForJob } from './api'
import { CallBack, PhotoPicker, Progress, ShareWhatsApp, VoiceNote } from './common'
import { Ic } from './icons'
import { useT } from './i18n'
import { keep, toForm, useOutbox } from './outbox'
import { Followup, NoSignal, Result, WherePicker, newRef } from './Resident'
import { SignArt } from './signs'
import { TrackCard } from './Tracker'

const SIGNS = [['crack', 'sg_crack'], ['tree', 'sg_tree'], ['edge', 'sg_edge'], ['seep', 'sg_seep']]
const ROADS = [['rocks', 'rd_rocks', 'rocks_or_rockfall'], ['mud', 'rd_mud', 'mud_or_landslide_debris'], ['fallen', 'rd_tree', 'fallen_tree'],
  ['collapse', 'rd_collapse', 'road_collapse_or_crack'], ['flood', 'rd_flood', 'flood_water'], ['other', 'rd_other', 'other']]
const BLOCKED = [['completely_blocked', 'closed'], ['one_lane_blocked', 'road'], ['passable_with_caution', 'warn']]

/* Reporting in three short steps: what, photo, place. One question on each screen, one main button at the bottom.
   The step is part of the page address history, so the phone's Back button goes back one step. */
export default function Report({ step, go, w, demo, onSent }) {
  const { t, lang } = useT()
  const [pick, setPick] = useState(null)              // {group: 'slope'|'road', key, label, type}
  const [photo, setPhoto] = useState(null)
  const [blockage, setBlockage] = useState('')
  const [note, setNote] = useState('')
  const [voice, setVoice] = useState(null)
  const [phone, setPhone] = useState('')
  const [job, setJob] = useState(null)
  const [out, setOut] = useState(null)                // {saved, result, offline}
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const ref = useRef(null), title = useRef()
  const box = useOutbox()
  useEffect(() => { ref.current = null }, [photo, pick])        // a new photo is a new report
  useEffect(() => { if (step > 1 && !pick && !out) go('report') }, [step])       // opened on step 2 after a refresh: start again
  useEffect(() => { if (out?.result?.level === 'red') window.scrollTo(0, 0) }, [out])
  useEffect(() => { if (step > 1) title.current?.focus({ preventScroll: true }) }, [step, out])
  const choose = p => { setPick(p); setOut(null); setErr(''); go('report2') }

  const send = async () => {
    setErr(''); setBusy(true)
    const where = w.where
    ref.current ||= newRef()
    const road = pick.group === 'road'
    const item = { ref: ref.current, path: road ? '/api/road' : '/api/report', photo, audio: voice, at: Date.now(), label: pick.label,
      fields: { note, lang, lat: where.lat, lng: where.lng, address: where.address || '', contact_phone: phone,
        ...(road ? { blockage, hazard_type: pick.type } : { demo: demo ? 'true' : 'false', signs: pick.key, ...(where.src === 'demo' ? { spot_id: where.spot_id } : {}) }) } }
    setJob({ state: 'running', steps: [{ key: 'pstep_received', done: false }] })
    let saved = null
    try {
      if (!road) item.fields.recaptcha = await captcha('report')
      saved = await postForm(item.path, toForm(item))
      setOut({ saved, road, gn: (where.gn_line || '').split(' · ')[0] })            // saved on the server: never "failed" from here on
      window.scrollTo(0, 0)
      const s = await waitForJob(saved.job, setJob)
      if (s.state === 'done') setOut(o => ({ ...o, result: s.result })); else setErr(t('error_check'))
      onSent?.()
    } catch (e) {
      setJob(null)
      if (saved) setErr(t('as_pending'))
      else if (!e.status) {                            // no signal: keep it on the phone
        try { delete item.fields.recaptcha; await keep(item); setOut({ offline: true }); window.scrollTo(0, 0) } catch { setErr(t('send_unsure')) }
      } else setErr(e.code === 'too_many' ? t('too_many') : e.code === 'save_failed' ? t('save_failed') : t('error_check'))
    }
    setBusy(false)
  }
  const again = () => { setPick(null); setPhoto(null); setBlockage(''); setNote(''); setVoice(null); setOut(null); setErr(''); setJob(null); go('report') }

  const danger = out?.result && !out.road && out.result.level === 'red'      // "leave now" is read before "report sent"
  if (out) return (
    <div className="page flow-page">
      {danger && <Result r={out.result} />}
      {out.offline && box.sent > 0 && !box.items.length ? (
        <section className="sent" role="status"><Ic n="ok" size={36} /><h1>{t('of_sent')}</h1></section>
      ) : out.offline ? (
        <section className="sent off" role="status">
          <Ic n="signal" size={36} /><h1 ref={title} tabIndex={-1}>{t('of_saved')}</h1><p>{t('of_saved_do')}</p>
          <a className="btn" href="tel:117"><Ic n="phone" /> 117</a>
        </section>
      ) : (
        <section className="sent" role="status">
          <Ic n="ok" size={36} /><h1 ref={title} tabIndex={-1}>{t('rp_sent')}</h1>
          <p>{t('rp_sent_sub').replace('{ref}', out.saved.ref).replace('{gn}', out.gn)}</p>
        </section>)}
      {!out.offline && <SentTrack id={out.saved.hazard_id || out.saved.report_id} done={!!out.result} />}
      {err && <p className="notice bad" role="alert"><Ic n="warn" /> {err}</p>}
      {job?.state === 'running' && !out.offline && <Progress title={t(out.road ? 'progress_road' : 'progress_title')} steps={job.steps} state={job.state} />}
      {job?.heard && <p className="small muted">{t('voice_heard')}: “{job.heard}”</p>}
      {out.result && !out.road && !danger && <Result r={out.result} />}
      {out.result && out.road && out.result.type && <p className="notice"><Ic n="bot" /> <span>{t('ai_saw')}: {out.result.type}, {out.result.blockage_text}</span></p>}
      <div className="flow-end">
        <button className="btn primary big" onClick={() => go('reports')}>{t('nav_mine')}</button>
        <button className="btn big" onClick={again}>{t('rp_another')}</button>
        {out.result && !danger && <ShareWhatsApp code={w.where?.gn?.gn_code} label={t('po_tell')} className="btn big" />}
      </div>
      {out.offline && box.items.length > 0 && <NoSignal where={w.where} note={note} />}
    </div>)

  const Head = ({ h, sub }) => (
    <header className="flow-head">
      <div className="flow-bar"><button className="btn ghost back" onClick={() => (step === 1 ? go('home') : history.back())}><Ic n="back" /> {t('web_back')}</button>
        <span>{t('rp_step').replace('{n}', step)}</span></div>
      <div className="flow-dots" aria-hidden="true">{[1, 2, 3].map(n => <i key={n} className={n <= step ? 'on' : ''} />)}</div>
      <h1 ref={title} tabIndex={-1}>{h}</h1><p className="muted">{sub}</p>
    </header>)

  if (step === 1) return (
    <div className="page flow-page">
      {Head({ h: t('rp_1'), sub: t('rp_1_sub') })}
      <button className="emergency" onClick={() => go('sos')}><Ic n="sos" size={34} /><span><strong>{t('rp_now')}</strong><span>{t('rp_now_sub')}</span></span></button>
      <h2 className="group-h"><Ic n="slope" /> {t('rp_slope')}</h2>
      <div className="sign-grid wide">
        {SIGNS.map(([k, label]) => <button key={k} className="sign-card" onClick={() => choose({ group: 'slope', key: k, label: t(label) })}>
          <SignArt n={k} /><span><b>{t(label)}</b><small>{t(`${label}_d`)}</small></span></button>)}
      </div>
      <h2 className="group-h"><Ic n="road" /> {t('rp_road')}</h2>
      <div className="sign-grid">
        {ROADS.map(([k, label, type]) => <button key={k} className="sign-card" onClick={() => choose({ group: 'road', key: k, label: t(label), type })}>
          <SignArt n={k} /><span><b>{t(label)}</b></span></button>)}
      </div>
    </div>)

  if (!pick) return null
  if (step === 2) return (
    <div className="page flow-page">
      {Head({ h: t('rp_2'), sub: t('rp_2_sub') })}
      <p className="picked"><SignArt n={pick.key} /> <b>{pick.label}</b></p>
      {pick.group === 'slope' && <Followup where={w.where} />}
      <PhotoPicker file={photo} onChange={setPhoto} />
      {pick.key === 'crack' && !photo && <p className="muted with-ic"><Ic n="ruler" /> {t('rp_coin')}</p>}
      {photo && <div className="flow-foot"><button className="btn primary big" onClick={() => go('report3')}>{t('rp_next')}</button></div>}
    </div>)

  return (
    <div className="page flow-page">
      {Head({ h: t('rp_3'), sub: t('rp_3_sub') })}
      <section className="sheet"><WherePicker w={w} /></section>
      {pick.group === 'road' && (
        <fieldset className="blocked"><legend>{t('rp_blocked')}</legend>
          {BLOCKED.map(([b, icon]) => <label key={b} className={blockage === b ? 'on' : ''}>
            <input type="radio" name="blockage" checked={blockage === b} onChange={() => setBlockage(b)} /><Ic n={blockage === b ? 'check' : icon} size={24} /><span>{t(`blk_${b}`)}</span></label>)}
        </fieldset>)}
      <details className="sheet more"><summary><Ic n="note" /> {t('rp_more')}</summary>
        <textarea className="input" value={note} onChange={e => setNote(e.target.value)} placeholder={t('describe_note')} aria-label={t('describe_note')} />
        <VoiceNote value={voice} onChange={setVoice} /></details>
      <CallBack value={phone} onChange={setPhone} />
      {err && <p className="notice bad" role="alert"><Ic n="warn" /> {err}</p>}
      <div className="flow-foot"><button className="btn primary big" disabled={busy || !w.where || !photo} onClick={send}><Ic n="send" /> {busy ? t('web_sending') : t('rp_send')}</button></div>
    </div>)
}

function SentTrack({ id, done }) {
  const { lang } = useT()
  const [r, setR] = useState(null)
  useEffect(() => { get('/api/my_track', { lang }).then(all => setR(all.find(x => x.id === id) || null)).catch(() => {}) }, [id, done, lang])
  return r ? <TrackCard r={r} /> : null
}
