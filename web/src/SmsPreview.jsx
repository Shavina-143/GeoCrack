import { useEffect, useState } from 'react'
import { get, post } from './api'
import { when } from './common'
import { useT } from './i18n'
import { Ic } from './icons'
import { GnPicker } from './Start'

const KINDS = [['rain', 'rain'], ['leave', 'warn'], ['shelters', 'school']]
const NAME = { en: 'English', si: 'සිංහල', ta: 'தமிழ்' }

/* The exact words of an SMS to a whole area, what it would cost, and what still stops it.
   Nothing on this screen sends anything: real sending goes through the DMC. */
export default function SmsPreview({ officer, toast }) {
  const { t, lang } = useT()
  const all = officer.gn === '__all__'
  const [kind, setKind] = useState('rain')
  const [place, setPlace] = useState({ province: 'Central', district: 'Nuwara Eliya', ds: 'Norwood', gn: '' })
  const [level, setLevel] = useState('gn')
  const [centre, setCentre] = useState('')
  const [ok, setOk] = useState({ approved_by: 'NBRI', approval_note: '' })
  const [p, setP] = useState(null)
  const [err, setErr] = useState('')
  const [list, setList] = useState([])
  const [busy, setBusy] = useState(false)
  const [stamp, setStamp] = useState(0)
  const say = e => (t(e.code) !== e.code ? t(e.code) : t('web_offline'))
  const body = { kind, level, centre_id: centre, ...(all ? { district: place.district, ds: place.ds, gn: place.gn } : {}) }
  useEffect(() => { get('/api/officer/sms').then(setList).catch(() => {}) }, [stamp])
  useEffect(() => {
    if (all && !place.gn) return undefined
    let live = true
    post('/api/officer/sms/preview', body).then(r => { if (live) { setP(r); setErr('') } }).catch(e => { if (live) { setP(null); setErr(say(e)) } })
    return () => { live = false }
  }, [kind, level, centre, place.district, place.ds, place.gn, stamp])
  const save = async () => {
    setBusy(true); setErr('')
    try { await post('/api/officer/sms/prepare', { ...body, centre_id: p.centre_id, ...ok }); toast(t('sm_saved')); setStamp(s => s + 1); setOk({ ...ok, approval_note: '' }) } catch (e) { setErr(say(e)) }
    setBusy(false)
  }
  const end = async id => { try { await post(`/api/officer/sms/${id}/end`) } catch (e) { toast(say(e)) } setStamp(s => s + 1) }
  const stop = p && (p.problem ? t(p.problem) : p.repeat ? t('sms_repeat') : '')
  return (
    <div className="sms-page">
      <p className="notice warn"><Ic n="info" /> {t('sm_only')}</p>
      <div className="two-col-gn">
        <div className="panel sms-form">
          <fieldset className="kinds"><legend>{t('sm_kind')}</legend>
            {KINDS.map(([k, icon]) => <label key={k} className={kind === k ? 'on' : ''}>
              <input type="radio" name="sms-kind" checked={kind === k} onChange={() => { setKind(k); setCentre('') }} />
              <Ic n={icon} size={24} /><span><b>{t(`sm_${k}`)}</b><small>{t(`sm_${k}_sub`)}</small></span></label>)}
          </fieldset>
          {all && <GnPicker value={place} onChange={setPlace} home={false} />}
          {kind !== 'leave' && <label className="field"><span>{t('sm_area')}</span>
            <select className="input" value={level} onChange={e => setLevel(e.target.value)}><option value="gn">{t('sm_gn')}</option><option value="ds">{t('sm_ds')}</option></select></label>}
          {kind === 'leave' && p?.centres.length > 0 && <label className="field"><span>{t('sm_centre')}</span>
            <select className="input" value={p.centre_id} onChange={e => setCentre(e.target.value)}>
              {p.centres.map(c => <option key={c.id} value={c.id}>{c.name} · {c.km} km{c.check_old ? ` (${t('sm_old')})` : ''}</option>)}</select></label>}
          {kind === 'leave' && <>
            <label className="field"><span>{t('sm_approve')}</span><select className="input" value={ok.approved_by} onChange={e => setOk({ ...ok, approved_by: e.target.value })}><option>NBRI</option><option>DMC</option></select></label>
            <label className="field"><span>{t('sm_approve_note')}</span><input className="input" value={ok.approval_note} maxLength={200} onChange={e => setOk({ ...ok, approval_note: e.target.value })} /></label></>}
          {p && <p className="small muted with-ic"><Ic n="gov" /> {p.nbri_level ? t('sm_nbri').replace('{n}', p.nbri_level) : t('sm_nbri_0')}</p>}
        </div>
        <div className="sms-out">
          {p && ['en', 'si', 'ta'].map(l => { const m = p.texts[l]; return (
            <article key={l} className={`sms-msg k-${p.kind}`}>
              <h3 aria-level="2">{NAME[l]}</h3>
              <p className="bubble" lang={l}>{m.text}</p>
              <p className="small muted">{t('sm_parts').replace('{c}', m.chars).replace('{p}', m.parts).replace('{r}', m.rs_per_1000.toLocaleString('en'))}</p>
              {!m.checked && <p className="small draft"><Ic n="warn" /> {t('sm_draft')}</p>}
            </article>) })}
          {p?.example_link && p.kind !== 'leave' && <p className="small muted with-ic"><Ic n="link" /> {t('sm_link_note')}</p>}
          {(stop || err) && <p className="notice bad" role="alert"><Ic n="warn" /> {err || stop}</p>}
          <button className="btn primary big" disabled={busy || !p || !!stop || (kind === 'leave' && ok.approval_note.trim().length < 5)} onClick={save}><Ic n="check" /> {t(kind === 'leave' ? 'sm_save_leave' : 'sm_save')}</button>
        </div>
      </div>
      <h2 className="group-h">{t('sm_list')}</h2>
      {!list.length && <p className="muted">{t('sm_none')}</p>}
      {list.map(d => (
        <div key={d.id} className={`item lv-${d.active ? { rain: 'yellow', leave: 'red', shelters: 'green' }[d.kind] : 'none'}`}>
          <span className={`dot dot-ic lv-${d.active ? { rain: 'yellow', leave: 'red', shelters: 'green' }[d.kind] : 'none'}`} aria-hidden="true"><Ic n={KINDS.find(k => k[0] === d.kind)[1]} /></span>
          <div className="grow"><h4 aria-level="3">{t(`sm_${d.kind}`)}: {d.area.gn || d.area.ds}</h4>
            <div className="sub">{d.by} · {when(d.at, lang)}{d.approved_by ? ` · ${d.approved_by}: ${d.approval_note}` : ''}</div>
            <div className="sub"><b>{d.active ? d.try_link && t('sm_until').replace('{t}', when(d.expires_at, lang)) : t('sm_ended')}</b></div></div>
          {d.active && <div className="item-acts">{d.try_link && <a className="btn" href={d.try_link} target="_blank" rel="noreferrer"><Ic n="link" /> {t('sm_try')}</a>}
            <button className="btn" onClick={() => end(d.id)}><Ic n="close" /> {t('sm_end')}</button></div>}
        </div>))}
    </div>
  )
}
