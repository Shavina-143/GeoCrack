import { useEffect, useState } from 'react'
import { get, store } from './api'
import Chat from './Chat'
import Officer from './Officer'
import { useWhere } from './Resident'
import { ResidentScreen } from './Home'
import { LanguageScreen, OfficerLogin, RoleScreen, SignupScreen } from './Start'
import { LabelsProvider, useT } from './i18n'

const LANGS = [['si', 'සිං'], ['ta', 'த'], ['en', 'EN']]

function TopBar({ lang, setLang, account, onHome }) {
  return (
    <header className="topbar">
      <button className="brand" onClick={onHome}><img src="/logo.svg" alt="" />GeoCrack</button>
      <span className="spacer" />
      <div className="lang-switch" role="group" aria-label="Language">
        {LANGS.map(([c, n]) => <button key={c} lang={c} aria-pressed={lang === c} onClick={() => setLang(c)}>{n}</button>)}
      </div>
      {account}
    </header>
  )
}

function AccountMenu({ user, officer, demo, setDemo, onChangeRole, onSignOut }) {
  const { t } = useT()
  const [open, setOpen] = useState(false)
  if (!user && !officer) return null
  return (
    <div className="account">
      <button aria-expanded={open} onClick={() => setOpen(!open)}>{officer ? '🛡️' : '🏠'} <span className="hide-sm">{(officer || user).name}</span> ▾</button>
      {open && (
        <div className="menu">
          <div className="who">{t('signed_in_as')}
            <b>{(officer || user).name}</b>
            {officer ? (officer.gn === '__all__' ? t('all_divisions') : officer.gn) : <>{user.home_gn}<br />{user.nic_masked} · {user.phone}</>}
          </div>
          <button className="link" onClick={() => { setOpen(false); onChangeRole() }}>{t('change_role')}</button>
          <button className="link" onClick={() => { setOpen(false); onSignOut() }}>{t('sign_out')}</button>
          <label className="switch" title={t('demo_help')}><input type="checkbox" checked={demo} onChange={e => setDemo(e.target.checked)} />{t('demo_mode')}</label>
          <p className="small muted" style={{ margin: '.4rem 0 0' }}>{t('demo_help')}</p>
        </div>
      )}
    </div>
  )
}

/* Reminds the resident when an update photo is due (one notification per report). */
function useDueReminders(user) {
  const { t, lang } = useT()
  useEffect(() => {
    if (!user?.id || !window.Notification) return
    const check = () => get('/api/my_reports', { lang }).then(items => {
      if (Notification.permission !== 'granted') return
      items.filter(r => r.next_photo_at && new Date(r.next_photo_at) <= new Date()).forEach(r => {
        const key = `geocrack_due_${r.id}`
        if (store.get(key)) return
        store.set(key, true)
        try { new Notification('GeoCrack', { body: `${t('next_photo_due')}: ${r.place}`, icon: '/logo.svg', tag: key }) } catch {}
      })
    }).catch(() => {})
    check()
    const id = setInterval(check, 60000)
    return () => clearInterval(id)
  }, [user?.id, lang])
}

function ResidentApp({ user, demo, meta }) {
  const { t, lang } = useT()
  const [screen, setScreen] = useState('home')
  const w = useWhere(lang)
  useDueReminders(user)
  const go = s => { setScreen(s); window.scrollTo(0, 0) }
  const tab = ['map', 'reports'].includes(screen) ? screen : 'home'
  return (
    <>
      <ResidentScreen screen={screen} user={user} w={w} demo={demo} go={go} />
      <nav className="tabbar" aria-label="GeoCrack">
        {[['home', '🏠', t('web_tab_home')], ['map', '🗺️', t('web_map_tab')], ['reports', '📋', t('my_reports')]].map(([k, i, label]) => (
          <button key={k} aria-current={tab === k ? 'page' : undefined} onClick={() => go(k)}><span className="i">{i}</span>{label}</button>
        ))}
        <button className="tab-sos" onClick={() => go('sos')} aria-label={t('tile_sos')}><span className="i">🆘</span>{t('tile_sos')}</button>
      </nav>
      <Chat role="resident" where={w.where} mainQuestions={meta?.main_questions?.resident || ['R1', 'R3', 'R5']}
        allQuestions={meta?.resident_questions} />
    </>
  )
}

function Screens({ lang, setLang }) {
  const [role, setRole] = useState(() => store.get('bimsanna_role', null))
  const [user, setUser] = useState(() => store.get('bimsanna_user', null))
  const [officer, setOfficer] = useState(() => store.get('bimsanna_officer', null))
  const [demo, setDemoState] = useState(() => store.get('bimsanna_demo', false))
  const [meta, setMeta] = useState(null)
  const [tab, setTab] = useState('today')
  const setDemo = v => { setDemoState(v); store.set('bimsanna_demo', v) }

  useEffect(() => { get('/api/meta').then(setMeta).catch(() => {}) }, [])
  // A saved resident token is checked once; if the server no longer knows it, sign up again.
  useEffect(() => { if (user?.token) get('/api/me').then(u => { setUser(u); store.set('bimsanna_user', u) }).catch(e => { if (e.status === 401) signOut() }) }, [])

  const pickRole = r => { setRole(r); store.set('bimsanna_role', r) }
  const changeRole = () => { pickRole(null); setOfficer(null); store.set('bimsanna_officer', null) }
  const signOut = () => { setUser(null); setOfficer(null); pickRole(null); store.set('bimsanna_user', null); store.set('bimsanna_officer', null) }
  const home = () => { if (!role) setLang(null) }

  const account = <AccountMenu user={role === 'resident' ? user : null} officer={role === 'officer' ? officer : null}
    demo={demo} setDemo={setDemo} onChangeRole={changeRole} onSignOut={signOut} />

  let body
  if (!role) body = <RoleScreen onResident={() => pickRole('resident')} onOfficer={() => pickRole('officer_login')} />
  else if (role === 'officer_login' || (role === 'officer' && !officer))
    body = <OfficerLogin pinRequired={meta?.officer_pin_required} onBack={() => pickRole(null)}
      onDone={o => { setOfficer(o); store.set('bimsanna_officer', o); pickRole('officer') }} />
  else if (role === 'officer')
    body = <><Officer officer={officer} demo={demo} meta={meta} tab={tab} setTab={setTab} />
      <Chat role="officer" mainQuestions={meta?.main_questions?.officer || ['G1', 'G2', 'G4']} allQuestions={meta?.officer_questions} /></>
  else if (!user) body = <SignupScreen onBack={() => pickRole(null)} onDone={u => { setUser(u); store.set('bimsanna_user', u) }} />
  else body = <ResidentApp user={user} demo={demo} meta={meta} />

  return <>
    <TopBar lang={lang} setLang={setLang} account={account} onHome={home} />
    {body}
  </>
}

export default function App() {
  const [lang, setLangState] = useState(() => store.get('bimsanna_lang', null))
  const setLang = l => { setLangState(l); store.set('bimsanna_lang', l) }
  return (
    <LabelsProvider lang={lang || 'si'}>
      {!lang ? <LanguageScreen onPick={setLang} /> : <Screens lang={lang} setLang={setLang} />}
    </LabelsProvider>
  )
}
