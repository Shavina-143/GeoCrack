import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import { get, post, store } from './api'
import { Ic } from './icons'
import { useT } from './i18n'
import { smsSend, smsToken } from './sms'
import { Pill, Terrain } from './ui'

const LANGS = [['si', 'සිංහල', 'සිං'], ['ta', 'தமிழ்', 'த'], ['en', 'English', 'EN']]

/* full: whole names (login page); otherwise the short form for the top bar */
export function LangSwitch({ lang, setLang, full }) {
  return (
    <div className={`lang-switch${full ? ' full' : ''}`} role="group" aria-label="භාෂාව, மொழி, Language">
      {LANGS.map(([c, name, short]) => <button key={c} lang={c} aria-label={name} aria-pressed={lang === c} onClick={() => setLang(c)}>{full ? name : short}</button>)}
    </div>
  )
}

/* One page for everyone. An emergency never waits for a login: it is the first and largest button.
   Below it, one form at a time: citizen (once per phone) or government officer. */
export function LoginPage({ lang, setLang, meta, saved, onContinue, onEmergency, onCitizen, onOfficer }) {
  const { t } = useT()
  const art = useRef(), word = useRef(), id = useId()
  const [cut, setCut] = useState({ x: .6, y: .3 })
  const [tab, setTab] = useState('citizen')
  useLayoutEffect(() => {                             // the crack in the ground runs down to the cracked C of the logo
    const fit = () => {
      const a = art.current?.getBoundingClientRect(), w = word.current?.getBoundingClientRect()
      if (a?.width && w?.width) setCut({ x: (w.left + w.width * .615 - a.left) / a.width, y: 1 - (w.top + w.height * .5 - a.top) / a.height })
    }
    fit()
    const ro = new ResizeObserver(fit); ro.observe(art.current); ro.observe(word.current)
    document.fonts?.ready.then(fit)
    return () => ro.disconnect()
  }, [])
  const keys = e => { if (['ArrowLeft', 'ArrowRight'].includes(e.key)) { const n = tab === 'citizen' ? 'officer' : 'citizen'; setTab(n); document.getElementById(`${id}-${n}`)?.focus() } }
  return (
    <main className="login">
      <header className="login-art" ref={art}>
        <Terrain split={cut.x} splitY={cut.y} />
        <div className="login-name"><h1><img ref={word} src="/logo-full.webp" width="760" height="327" alt="GeoCrack: Report, Monitor, Stay Safe" /></h1><p>{t('lg_title')}</p></div>
      </header>
      <div className="login-side">
        <LangSwitch lang={lang} setLang={setLang} full />
        <section className="login-now">
          <button className="emergency" onClick={onEmergency}>
            <Ic n="sos" size={34} /><span><strong>{t('lg_emergency')}</strong><span>{t('lg_emergency_sub')}</span></span></button>
          <a className="login-call" href="tel:117"><Ic n="phone" /> {t('lg_call')}</a>
        </section>
        <section className="login-card">
          <div className="login-tabs" role="tablist" onKeyDown={keys}>
            {[['citizen', 'person', 'lg_tab_citizen'], ['officer', 'shield', 'lg_tab_officer']].map(([k, icon, label]) => (
              <button key={k} id={`${id}-${k}`} role="tab" aria-selected={tab === k} aria-controls={`${id}-panel`} tabIndex={tab === k ? 0 : -1} onClick={() => setTab(k)}>
                {tab === k && <Pill id="login" />}<Ic n={icon} /> {t(label)}</button>))}
          </div>
          <div id={`${id}-panel`} role="tabpanel" aria-labelledby={`${id}-${tab}`} className="login-form">
            {tab === 'citizen' && saved?.token ? <><h2>{t('lg_citizen_h')}</h2><button className="btn primary big" onClick={onContinue}><Ic n="person" /> {t('lg_continue').replace('{p}', saved.name)}</button></>
              : tab === 'citizen' ? <CitizenLogin sms={meta?.sms} off={meta?.signup_on === false} onDone={onCitizen} /> : <OfficerLogin onDone={onOfficer} />}
          </div>
        </section>
      </div>
    </main>
  )
}

const NIC_OK = s => /^(\d{9}[vVxX]|\d{12})$/.test(s.trim())
const PHONE_OK = s => /^(\+94|0)7\d{8}$/.test(s.replace(/[\s-]/g, ''))

/* Three fields, once. The code proves the phone number; after that the phone keeps only a session token. */
function CitizenLogin({ sms, off, onDone }) {
  const { t, lang } = useT()
  const [f, setF] = useState({ name: '', nic: '', phone: '', agree: false })
  const [code, setCode] = useState('')
  const [sent, setSent] = useState(null)              // {demo: '123456'} or {sms: confirmation}
  const [errs, setErrs] = useState({})
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const box = useRef(), codeBox = useRef()
  const set = k => e => { setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }); setErrs({ ...errs, [k]: '' }) }
  useEffect(() => { if (sent) codeBox.current?.focus() }, [sent])

  const sendCode = async e => {
    e.preventDefault(); setErr('')
    const bad = { name: !f.name.trim() && 'bad_name', nic: !NIC_OK(f.nic) && 'bad_nic', phone: !PHONE_OK(f.phone) && 'bad_phone', agree: !f.agree && 'need_consent' }
    setErrs(bad)
    const first = Object.keys(bad).find(k => bad[k])
    if (first) return box.current?.querySelector(`[name=${first}]`)?.focus()
    setBusy(true)
    try {
      const r = await post('/api/signup/code', { name: f.name, nic: f.nic, phone: f.phone })
      setSent(r.sms ? { sms: await smsSend(f.phone, sms?.config, lang) } : { demo: r.code })
    } catch (x) { setErr(x.status ? (t(x.code) !== x.code ? t(x.code) : x.message) : t('lg_sms_failed')) }
    setBusy(false)
  }
  const verify = async e => {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      const proof = sent.sms ? { id_token: await smsToken(sent.sms, code) } : { code }
      const here = store.get('geocrack_loc')
      onDone(await post('/api/signup', { ...f, ...proof, lang, ...(here ? { lat: here.lat, lng: here.lng } : {}) }))
    } catch (x) { setErr(x.status ? (t(x.code) !== x.code ? t(x.code) : x.message) : t('bad_code')); setBusy(false) }
  }
  const demo = async () => { setBusy(true); setErr(''); try { onDone(await post('/api/demo_signin', { lang })) } catch { setErr(t('web_offline')); setBusy(false) } }
  const field = (k, label, extra) => (
    <label className="field"><span>{t(label)}</span>
      <input className="input" name={k} value={f[k]} onChange={set(k)} aria-invalid={!!errs[k]} aria-describedby={errs[k] ? `err-${k}` : undefined} {...extra} />
      {errs[k] && <span className="field-err" id={`err-${k}`}><Ic n="warn" /> {t(errs[k])}</span>}</label>)

  if (off) return (                                  // the server has no secret key for NIC numbers: never ask for one
    <div className="login-off">
      <h2>{t('lg_citizen_h')}</h2>
      <p className="notice" role="status"><Ic n="lock" /> {t('signup_off')}</p>
      {err && <p className="notice bad" role="alert"><Ic n="warn" /> {err}</p>}
      <button type="button" className="btn ghost" onClick={demo} disabled={busy}><Ic n="demo" /> {t('lg_demo')}</button>
    </div>)
  if (sent) return (
    <form onSubmit={verify}>
      <h2>{t('lg_code_h')}</h2>
      {sent.demo
        ? <p className="demo-code"><Ic n="demo" /> <span>{t('lg_code_demo')}: <b className="code">{sent.demo}</b></span></p>
        : <p className="muted">{t('lg_code_sent').replace('{p}', f.phone)}</p>}
      <label className="field"><span>{t('lg_code')}</span>
        <input ref={codeBox} className="input code-in" value={code} onChange={e => setCode(e.target.value.replace(/\D/g, ''))} maxLength={6} inputMode="numeric" autoComplete="one-time-code" /></label>
      {err && <p className="notice bad" role="alert"><Ic n="warn" /> {err}</p>}
      <button className="btn primary big" disabled={busy || code.length < 6}>{busy ? t('web_checking') : t('lg_verify')}</button>
      <button type="button" className="btn ghost" onClick={() => { setSent(null); setCode(''); setErr('') }}><Ic n="back" /> {t('lg_change')}</button>
    </form>)
  return (
    <form onSubmit={sendCode} ref={box} noValidate>
      <div><h2>{t('lg_citizen_h')}</h2><p className="muted">{t('lg_citizen_sub')}</p></div>
      {field('name', 'lg_name', { autoComplete: 'name' })}
      {field('nic', 'lg_nic', { placeholder: '123456789V', autoComplete: 'off', autoCapitalize: 'characters' })}
      {field('phone', 'lg_phone', { placeholder: '07XXXXXXXX', type: 'tel', inputMode: 'tel', autoComplete: 'tel' })}
      <label className="switch consent"><input type="checkbox" name="agree" checked={f.agree} onChange={set('agree')} aria-invalid={!!errs.agree} /><span>{t('lg_consent')}
        {errs.agree && <span className="field-err"><Ic n="warn" /> {t(errs.agree)}</span>}</span></label>
      {err && <p className="notice bad" role="alert"><Ic n="warn" /> {err}</p>}
      <button className="btn primary big" disabled={busy}>{busy ? t('web_sending') : t('lg_send_code')}</button>
      <button type="button" className="btn ghost" onClick={demo} disabled={busy}><Ic n="demo" /> {t('lg_demo')}</button>
      <div id="sms-check" />
    </form>
  )
}

function OfficerLogin({ onDone }) {
  const { t } = useT()
  // This phone remembers the last officer ID and one key per ID, so wrong PINs typed elsewhere do not lock it out. Never the PIN.
  const [phone] = useState(() => store.get('geocrack_officer_phone', null) || { last: '', keys: {} })
  const [oid, setOid] = useState(phone.last)
  const [pin, setPin] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [see, setSee] = useState(false)
  const pinId = useId()
  const go = async e => {
    e.preventDefault(); setErr('')
    if (!pin.trim()) return document.getElementById(pinId)?.focus()
    setBusy(true)
    try {
      const { device, ...officer } = await post('/api/officer/login', { officer_id: oid.trim(), pin: pin.trim(), device: phone.keys[oid.trim()] })
      store.set('geocrack_officer_phone', { last: officer.officer_id, keys: { ...phone.keys, [officer.officer_id]: device } })
      onDone(officer)
    } catch (x) { setErr(x.status ? (t(x.code) !== x.code ? t(x.code).replace('{m}', Math.ceil((x.info.wait_s || 60) / 60)) : x.message) : t('web_offline')); setBusy(false) }
  }
  return (
    <form onSubmit={go}>
      <div><h2>{t('lg_officer_h')}</h2><p className="muted">{t('lg_officer_sub')}</p></div>
      <label className="field"><span>{t('officer_id')}</span>
        <input className="input" value={oid} onChange={e => setOid(e.target.value)} autoComplete="username" autoCapitalize="none" spellCheck={false} />
        <small className="muted">{t('officer_id_hint')}</small></label>
      <div className="field"><label htmlFor={pinId}><span>{t('lg_pin')}</span></label>
        <span className="with-btn">
          <input id={pinId} className="input code-in" type={see ? 'text' : 'password'} inputMode="numeric" value={pin} onChange={e => setPin(e.target.value)} autoComplete="current-password" />
          <button type="button" aria-label={t('lg_show_pin')} aria-pressed={see} onClick={() => setSee(s => !s)}><Ic n={see ? 'eyeoff' : 'eye'} /></button>
        </span></div>
      {err && <p className="notice bad" role="alert"><Ic n="warn" /> {err}</p>}
      <button className="btn primary big" disabled={busy}>{busy ? t('web_checking') : t('lg_officer_go')}</button>
    </form>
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
