import { useEffect, useMemo, useState } from 'react'
import { get, post } from './api'
import { Hero } from './common'
import { useT } from './i18n'

const LANGS = [['si', 'සිංහල'], ['ta', 'தமிழ்'], ['en', 'English']]

export function LanguageScreen({ onPick }) {
  return (
    <div className="page">
      <Hero size="lg" kicker="ආයුබෝවන් · வணக்கம் · Welcome" title="BimSanna"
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
      <Hero size="lg" title="BimSanna" sub={t('app_subtitle')} />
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

/* District -> DS -> GN dropdowns from the Survey Department boundaries. */
export function GnPicker({ value, onChange, homeLabels = true }) {
  const { t } = useT()
  const [tree, setTree] = useState(null)
  useEffect(() => { get('/api/gn_tree').then(setTree).catch(() => setTree({})) }, [])
  const districts = useMemo(() => Object.keys(tree || {}), [tree])
  useEffect(() => {
    if (!tree || value.district) return
    const d = districts.includes('Badulla') ? 'Badulla' : districts[0]
    const ds = Object.keys(tree[d] || {})[0] || ''
    onChange({ district: d, ds, gn: (tree[d]?.[ds] || [])[0] || '' })
  }, [tree])
  if (!tree) return <p className="muted">{t('web_loading')}</p>
  const dsList = Object.keys(tree[value.district] || {})
  const gnList = tree[value.district]?.[value.ds] || []
  return (
    <>
      <label className="field"><span>{t(homeLabels ? 'home_district' : 'nbri_districts')}</span>
        <select className="input" value={value.district} onChange={e => {
          const d = e.target.value, ds = Object.keys(tree[d] || {})[0] || ''
          onChange({ district: d, ds, gn: (tree[d]?.[ds] || [])[0] || '' })
        }}>{districts.map(d => <option key={d}>{d}</option>)}</select>
      </label>
      <label className="field"><span>{t('home_ds')}</span>
        <select className="input" value={value.ds} onChange={e => {
          const ds = e.target.value
          onChange({ ...value, ds, gn: (tree[value.district]?.[ds] || [])[0] || '' })
        }}>{dsList.map(d => <option key={d}>{d}</option>)}</select>
      </label>
      <label className="field"><span>{t('home_gn')}</span>
        <select className="input" value={value.gn} onChange={e => onChange({ ...value, gn: e.target.value })}>
          {gnList.map(g => <option key={g}>{g}</option>)}
        </select>
      </label>
    </>
  )
}

const NIC_OK = s => /^(\d{9}[vVxX]|\d{12})$/.test(s.trim())
const PHONE_OK = s => /^(\+94|0)7\d{8}$/.test(s.replace(/[\s-]/g, ''))

export function SignupScreen({ onDone, onBack }) {
  const { t, lang } = useT()
  const [f, setF] = useState({ name: '', nic: '', phone: '', agree: false, code: '' })
  const [place, setPlace] = useState({ district: '', ds: '', gn: '' })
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
  const [place, setPlace] = useState({ district: '', ds: '', gn: '' })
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
          {!all && <GnPicker value={place} onChange={setPlace} homeLabels={false} />}
          {pinRequired && <label className="field"><span>{t('officer_pin')}</span><input className="input" type="password" value={pin} onChange={e => setPin(e.target.value)} /></label>}
          <button className="btn primary big" onClick={go}>{t('continue')}</button>
          {err && <div className="notice bad" style={{ marginTop: '.8rem' }}>{err}</div>}
        </div>
        <button className="btn ghost" style={{ marginTop: '1rem' }} onClick={onBack}>← {t('back')}</button>
      </div>
    </div>
  )
}
