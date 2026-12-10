import { useEffect, useState } from 'react'
import { get, post } from './api'
import { Hero } from './common'
import { useT } from './i18n'

const LANGS = [['si', 'සිංහල'], ['ta', 'தமிழ்'], ['en', 'English']]

export function LanguageScreen({ onPick }) {
  return (
    <div className="page">
      <Hero size="lg" kicker="ආයුබෝවන් · வணக்கம் · Welcome" title="GeoCrack"
        sub="නායයෑමේ අනතුරු ලකුණු · மண்சரிவு எச்சரிக்கை அறிகுறிகள் · Landslide warning signs" />
      <div className="lift narrow">
        <p className="lift-title">භාෂාව තෝරන්න · மொழியைத் தேர்ந்தெடுக்கவும் · Choose your language</p>
        <div className="choices">
        {LANGS.map(([code, name]) => (
          <button key={code} className="choice lang" onClick={() => onPick(code)} lang={code}>
            <span className="big">{name}</span>
            <span className="arrow" aria-hidden="true">›</span>
          </button>
        ))}
        </div>
      </div>
    </div>
  )
}

export function RoleScreen({ onResident, onOfficer }) {
  const { t } = useT()
  return (
    <div className="page">
      <Hero size="lg" title="GeoCrack" sub={t('app_subtitle')} />
      <div className="lift narrow">
        <p className="lift-title">{t('web_choose_role')}</p>
        <div className="choices">
          <button className="choice" onClick={onResident}>
            <span className="ico">🏠</span>
            <span className="grow"><b>{t('role_resident')}</b><span className="sub">{t('role_resident_sub')}</span></span>
            <span className="arrow" aria-hidden="true">›</span>
          </button>
          <button className="choice" onClick={onOfficer}>
            <span className="ico">🛡️</span>
            <span className="grow"><b>{t('role_officer')}</b><span className="sub">{t('role_officer_sub')}</span></span>
            <span className="arrow" aria-hidden="true">›</span>
          </button>
        </div>
      </div>
    </div>
  )
}

/* Province -> District -> DS -> GN dropdowns (Survey Department boundaries), labels in the reader's
   language, values kept in English. The GN list loads one DS at a time so phones stay fast. */
export function GnPicker({ value, onChange, home = true }) {
  // home: sign-up wording ("District you live in"); otherwise plain area names for GN forms
  const { t, lang } = useT()
  const [tree, setTree] = useState(null)
  const [gns, setGns] = useState(null)
  useEffect(() => { get('/api/places_tree', { lang }).then(setTree).catch(() => setTree({ provinces: [] })) }, [lang])
  const provinces = tree?.provinces || []
  const prov = provinces.find(p => p.value === value.province) || provinces.find(p => p.districts.some(d => d.value === value.district))
  const dist = prov?.districts.find(d => d.value === value.district)
  useEffect(() => {                     // first load: Uva / Badulla / first DS
    if (!provinces.length || dist) return
    const p = provinces.find(x => x.value === 'Uva') || provinces[0]
    const d = p.districts.find(x => x.value === 'Badulla') || p.districts[0]
    onChange({ province: p.value, district: d.value, ds: d.ds[0]?.value || '', gn: '' })
  }, [tree])
  useEffect(() => {
    if (!value.district || !value.ds) return
    let live = true
    setGns(null)
    get('/api/gn_list', { district: value.district, ds: value.ds, lang }).then(list => {
      if (!live) return
      setGns(list)
      if (!list.some(g => g.value === value.gn)) onChange({ ...value, gn: list[0]?.value || '' })
    }).catch(() => live && setGns([]))
    return () => { live = false }
  }, [value.district, value.ds, lang])
  if (!tree) return <p className="muted">{t('web_loading')}</p>
  const setProv = pv => {
    const p = provinces.find(x => x.value === pv); const d = p.districts[0]
    onChange({ province: pv, district: d.value, ds: d.ds[0]?.value || '', gn: '' })
  }
  const setDist = dv => { const d = prov.districts.find(x => x.value === dv); onChange({ ...value, district: dv, ds: d.ds[0]?.value || '', gn: '' }) }
  return (
    <div className="picker-grid">
      <label className="field"><span>{t('province')}</span>
        <select className="input" value={prov?.value || ''} onChange={e => setProv(e.target.value)}>
          {provinces.map(p => <option key={p.value} value={p.value}>{p.label}</option>)}
        </select></label>
      <label className="field"><span>{t(home ? 'home_district' : 'area_district')}</span>
        <select className="input" value={value.district} onChange={e => setDist(e.target.value)}>
          {(prov?.districts || []).map(d => <option key={d.value} value={d.value}>{d.label}</option>)}
        </select></label>
      <label className="field"><span>{t(home ? 'home_ds' : 'area_ds')}</span>
        <select className="input" value={value.ds} onChange={e => onChange({ ...value, ds: e.target.value, gn: '' })}>
          {(dist?.ds || []).map(d => <option key={d.value} value={d.value}>{d.label}</option>)}
        </select></label>
      <label className="field"><span>{t(home ? 'home_gn' : 'area_gn')}</span>
        <select className="input" value={value.gn} disabled={!gns} onChange={e => onChange({ ...value, gn: e.target.value })}>
          {!gns && <option>{t('web_loading')}</option>}
          {(gns || []).map(g => <option key={g.value} value={g.value}>{g.label}</option>)}
        </select></label>
      {!tree.all_island && <p className="small muted" style={{ gridColumn: '1 / -1' }}>{t('web_hill_only')}</p>}
    </div>
  )
}

const NIC_OK = s => /^(\d{9}[vVxX]|\d{12})$/.test(s.trim())
const PHONE_OK = s => /^(\+94|0)7\d{8}$/.test(s.replace(/[\s-]/g, ''))

export function SignupScreen({ onDone, onBack }) {
  const { t, lang } = useT()
  const [f, setF] = useState({ name: '', nic: '', phone: '', agree: false, code: '' })
  const [place, setPlace] = useState({ province: '', district: '', ds: '', gn: '' })
  const [shown, setShown] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = k => e => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const ready = f.name.trim() && NIC_OK(f.nic) && PHONE_OK(f.phone)
  const problems = [!f.name.trim() && (f.nic || f.phone) && t('bad_name'), f.nic && !NIC_OK(f.nic) && t('bad_nic'),
    f.phone && !PHONE_OK(f.phone) && t('bad_phone')].filter(Boolean)

  const sendCode = async () => { setErr(''); try { setShown((await post('/api/signup/code', f)).code) } catch (e) { setErr(e.message) } }
  const create = async () => {
    setErr('')
    if (!f.agree) return setErr(t('need_consent'))
    setBusy(true)
    try { onDone(await post('/api/signup', { ...f, ...place, lang })) } catch (e) { setErr(t(e.code) || e.message) }
    setBusy(false)
  }
  const demo = async () => { setBusy(true); try { onDone(await post('/api/demo_signin', { lang })) } catch (e) { setErr(e.message) } setBusy(false) }

  return (
    <div className="page">
      <Hero size="sm" title={t('signup_title')} sub={t('privacy_note')} />
      <div className="narrow">
        <div className="panel lift">
          <label className="field"><span>{t('full_name')}</span><input className="input" value={f.name} onChange={set('name')} autoComplete="name" /></label>
          <label className="field"><span>{t('nic')}</span><input className="input" value={f.nic} onChange={set('nic')} placeholder="123456789V / 200012345678" /></label>
          <label className="field"><span>{t('phone')}</span><input className="input" value={f.phone} onChange={set('phone')} placeholder="07XXXXXXXX" inputMode="tel" autoComplete="tel" /></label>
          <GnPicker value={place} onChange={setPlace} />
          <label className="switch" style={{ margin: '.4rem 0' }}><input type="checkbox" checked={f.agree} onChange={set('agree')} />{t('consent')}</label>
          {problems.map(p => <p key={p} className="small" style={{ color: 'var(--red)', margin: '.2rem 0' }}>⚠️ {p}</p>)}
          {!shown ? (
            <button className="btn primary big" disabled={!ready} onClick={sendCode}>{t('send_code')}</button>
          ) : (
            <div className="stack">
              <div className="notice info"><span className="ico">📩</span><div>{t('code_sent_sim')}: <b>{shown}</b></div></div>
              <label className="field"><span>{t('enter_code')}</span>
                <input className="input" value={f.code} onChange={set('code')} maxLength={6} inputMode="numeric" autoComplete="one-time-code" /></label>
              <button className="btn primary big" disabled={busy} onClick={create}>{t('create_account')}</button>
            </div>
          )}
          {err && <div className="notice bad" style={{ marginTop: '.8rem' }}>{err}</div>}
        </div>
        <div className="row" style={{ marginTop: '1rem' }}>
          <button className="btn" onClick={demo} disabled={busy}>{t('demo_signin')}</button>
          <button className="btn ghost" onClick={onBack}>← {t('back')}</button>
        </div>
      </div>
    </div>
  )
}

export function OfficerLogin({ onDone, onBack, pinRequired }) {
  const { t } = useT()
  const [name, setName] = useState('')
  const [all, setAll] = useState(true)
  const [place, setPlace] = useState({ province: '', district: '', ds: '', gn: '' })
  const [pin, setPin] = useState('')
  const [err, setErr] = useState('')
  const go = async () => {
    setErr('')
    if (!name.trim()) return setErr(`${t('officer_name')} ?`)
    try { onDone(await post('/api/officer/login', { name, pin, gn: all ? '__all__' : place.gn })) }
    catch (e) { setErr(t(e.code) || e.message) }
  }
  return (
    <div className="page">
      <Hero size="sm" title={t('role_officer')} sub={t('role_officer_sub')} />
      <div className="narrow">
        <div className="panel lift">
          <label className="field"><span>{t('officer_name')}</span><input className="input" value={name} onChange={e => setName(e.target.value)} /></label>
          <label className="switch" style={{ marginBottom: '.9rem' }}><input type="checkbox" checked={all} onChange={e => setAll(e.target.checked)} />{t('all_divisions')}</label>
          {!all && <GnPicker value={place} onChange={setPlace} home={false} />}
          {pinRequired && <label className="field"><span>{t('officer_pin')}</span><input className="input" type="password" value={pin} onChange={e => setPin(e.target.value)} /></label>}
          <button className="btn primary big" onClick={go}>{t('continue')}</button>
          {err && <div className="notice bad" style={{ marginTop: '.8rem' }}>{err}</div>}
        </div>
        <button className="btn ghost" style={{ marginTop: '1rem' }} onClick={onBack}>← {t('back')}</button>
      </div>
    </div>
  )
}
