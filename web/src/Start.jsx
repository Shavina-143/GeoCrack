import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { get, post } from './api'
import { Ic } from './icons'
import { useT } from './i18n'
import { calm, Terrain, Wordmark } from './ui'

const LANGS = [['si', 'සිංහල'], ['ta', 'தமிழ்'], ['en', 'English']]

/* Start screens share one frame: the living ground map stays in place while the forms change beside it. */
export function StartFrame({ step, lang, setLang, children }) {
  const { t } = useT()
  const art = useRef(), word = useRef()
  const [cut, setCut] = useState({ x: .6, y: .3 })
  useLayoutEffect(() => {                             // line the crack in the ground up with the crack in the name
    const fit = () => {
      const a = art.current?.getBoundingClientRect(), w = word.current?.getBoundingClientRect()
      if (a?.width && w?.width) setCut({ x: (w.left + w.width * .505 - a.left) / a.width, y: 1 - (w.top + w.height * .5 - a.top) / a.height })
    }
    fit()
    const ro = new ResizeObserver(fit); ro.observe(art.current); ro.observe(word.current)
    document.fonts?.ready.then(fit)
    return () => ro.disconnect()
  }, [step])
  return (
    <div className={`start start-${step}`}>
      <section className="start-art" ref={art}>
        <Terrain split={cut.x} splitY={cut.y} />
        <div className="start-name">
          <h1><Wordmark innerRef={word} /></h1>
          {step === 'lang'
            ? <p className="start-tag tri"><span lang="si">නායයෑමේ අනතුරු ලකුණු</span><span lang="ta">மண்சரிவு எச்சரிக்கை அறிகுறிகள்</span><span lang="en">Landslide warning signs</span></p>
            : <p className="start-tag">{t('app_subtitle')}</p>}
        </div>
      </section>
      <section className="start-side">
        {lang && <div className="start-top"><LangSwitch lang={lang} setLang={setLang} /></div>}
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={step} className="start-body" initial={calm() ? false : { opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }}
            exit={calm() ? undefined : { opacity: 0, x: -16 }} transition={{ duration: .22, ease: [.2, .7, .2, 1] }}>
            {children}
          </motion.div>
        </AnimatePresence>
      </section>
    </div>
  )
}

const SHORT = [['si', 'සිං'], ['ta', 'த'], ['en', 'EN']]
export function LangSwitch({ lang, setLang }) {
  return (
    <div className="lang-switch" role="group" aria-label="Language">
      {SHORT.map(([c, n]) => <button key={c} lang={c} aria-pressed={lang === c} onClick={() => setLang(c)}>{n}</button>)}
    </div>
  )
}

export function LanguageScreen({ onPick, onEmergency }) {
  return (
    <>
      <h2 className="start-h tri"><span lang="si">භාෂාව තෝරන්න</span><span lang="ta">மொழியைத் தேர்ந்தெடுக்கவும்</span><span lang="en">Choose your language</span></h2>
      <div className="choices">
        {LANGS.map(([code, name]) => (
          <button key={code} className="choice lang spot" onClick={() => onPick(code)} lang={code}>
            <span className="big">{name}</span><Ic n="next" size={24} />
          </button>
        ))}
      </div>
      {/* Emergency before anything else: no language, no sign-in. */}
      <div className="start-sos">
        <button className="btn sos-btn tri" onClick={onEmergency}><Ic n="sos" size={22} />
          <span><span lang="si">හදිසි අවස්ථාව</span> · <span lang="ta">அவசரம்</span> · <span lang="en">Emergency</span></span></button>
        <a className="btn call" href="tel:117"><Ic n="phone" /> 117</a>
      </div>
    </>
  )
}

export function RoleScreen({ onResident, onOfficer, onGuest }) {
  const { t } = useT()
  return (
    <>
      {/* No sign-in needed for an emergency or a crack report: an account only follows your reports and brings alerts. */}
      <div className="guest-choices">
        <button className="choice guest-sos spot" onClick={() => onGuest('sos')}>
          <Ic n="sos" size={30} /><span className="grow"><b>{t('start_sos')}</b><span className="sub">{t('start_sos_sub')}</span></span><Ic n="next" size={24} /></button>
        <button className="choice guest-crack spot" onClick={() => onGuest('crack')}>
          <Ic n="camera" size={30} /><span className="grow"><b>{t('start_crack')}</b><span className="sub">{t('start_crack_sub')}</span></span><Ic n="next" size={24} /></button>
        <a className="call-117" href="tel:117"><Ic n="phone" /> {t('start_call')}</a>
      </div>
      <h2 className="start-h">{t('web_choose_role')}</h2>
      <p className="small muted start-why">{t('start_account_why')}</p>
      <div className="choices">
        {[['home', 'role_resident', onResident], ['shield', 'role_officer', onOfficer]].map(([icon, k, go]) => (
          <button key={k} className="choice role spot" onClick={go}>
            <Ic n={icon} size={30} />
            <span className="grow"><b>{t(k)}</b><span className="sub">{t(`${k}_sub`)}</span></span>
            <Ic n="next" size={24} />
          </button>))}
      </div>
    </>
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
    <>
      <BackBtn onBack={onBack} />
      <h2 className="start-h">{t('signup_title')}</h2>
      <p className="start-sub">{t('privacy_note')}</p>
      <div className="start-form">
        <label className="field"><span>{t('full_name')}</span><input className="input spot" value={f.name} onChange={set('name')} autoComplete="name" /></label>
        <div className="picker-grid">
          <label className="field"><span>{t('nic')}</span><input className="input spot" value={f.nic} onChange={set('nic')} placeholder="123456789V / 200012345678" /></label>
          <label className="field"><span>{t('phone')}</span><input className="input spot" value={f.phone} onChange={set('phone')} placeholder="07XXXXXXXX" inputMode="tel" autoComplete="tel" /></label>
        </div>
        <GnPicker value={place} onChange={setPlace} />
        <label className="switch"><input type="checkbox" checked={f.agree} onChange={set('agree')} /><span>{t('consent')}</span></label>
        {problems.map(p => <p key={p} className="field-err"><Ic n="warn" /> {p}</p>)}
        {!shown ? (
          <button className="btn primary big" disabled={!ready} onClick={sendCode}>{t('send_code')}</button>
        ) : (
          <div className="stack">
            <div className="notice info"><span className="ico"><Ic n="note" /></span><div>{t('code_sent_sim')}: <b className="code">{shown}</b></div></div>
            <label className="field"><span>{t('enter_code')}</span>
              <input className="input spot code-in" value={f.code} onChange={set('code')} maxLength={6} inputMode="numeric" autoComplete="one-time-code" /></label>
            <button className="btn primary big" disabled={busy} onClick={create}>{t('create_account')}</button>
          </div>
        )}
        {err && <div className="notice bad" role="alert">{err}</div>}
        <button className="btn big" onClick={demo} disabled={busy}><Ic n="demo" /> {t('demo_signin')}</button>
      </div>
    </>
  )
}

function BackBtn({ onBack }) {
  const { t } = useT()
  return <button className="btn ghost back" onClick={onBack}><Ic n="back" /> {t('back')}</button>
}

export function OfficerLogin({ onDone, onBack }) {
  const { t } = useT()
  const [oid, setOid] = useState('')
  const [pin, setPin] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [see, setSee] = useState(false)
  const go = async e => {
    e?.preventDefault()
    setErr('')
    if (!pin.trim()) return setErr(`${t('officer_pin')} ?`)
    setBusy(true)
    try { onDone(await post('/api/officer/login', { officer_id: oid.trim(), pin: pin.trim() })) }
    catch (x) { setErr(t(x.code) || x.message) }
    finally { setBusy(false) }
  }
  return (
    <>
      <BackBtn onBack={onBack} />
      <h2 className="start-h">{t('role_officer')}</h2>
      <p className="start-sub">{t('role_officer_sub')}</p>
      <form className="start-form" onSubmit={go}>
        <label className="field"><span>{t('officer_id')}</span>
          <input className="input spot" value={oid} onChange={e => setOid(e.target.value)} autoComplete="username" autoCapitalize="none" />
          <small className="muted">{t('officer_id_hint')}</small></label>
        <div className="field"><label htmlFor="officer-pin"><span>{t('officer_pin')}</span></label>
          <span className="with-btn">
            <input id="officer-pin" className="input spot code-in" type={see ? 'text' : 'password'} inputMode="numeric" value={pin} onChange={e => setPin(e.target.value)} autoComplete="current-password" />
            <button type="button" aria-label={t('officer_pin')} aria-pressed={see} onClick={() => setSee(s => !s)}><Ic n={see ? 'eyeoff' : 'eye'} /></button>
          </span></div>
        <p className="small muted with-ic"><Ic n="pin" /> {t('officer_area_fixed')}</p>
        {err && <div className="notice bad" role="alert">{err}</div>}
        <button className="btn primary big" type="submit" disabled={busy}>{busy ? t('web_checking') : <>{t('continue')} <Ic n="next" /></>}</button>
      </form>
    </>
  )
}
