import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { get, google, store } from './api'
import Chat from './Chat'
import { AnimatePresence, motion } from 'motion/react'
import { LangSwitch, LanguageScreen, OfficerLogin, RoleScreen, SignupScreen, StartFrame } from './Start'
import { LabelsProvider, useT } from './i18n'
import { Ic } from './icons'
import { useScreenHistory, useSpotlight } from './ui'

// The resident and the officer side load separately, so a phone never downloads the other one.
const Officer = lazy(() => import('./Officer'))
const ResidentApp = lazy(() => import('./ResidentApp'))

function TopBar({ lang, setLang, account }) {
  return (
    <header className="topbar">
      <a className="brand" href="/" onClick={e => { e.preventDefault(); window.scrollTo({ top: 0, behavior: 'smooth' }) }}><img src="/logo.svg" alt="" />GeoCrack</a>
      <span className="spacer" />
      <LangSwitch lang={lang} setLang={setLang} />
      {account}
    </header>
  )
}

function AccountMenu({ user, officer, demo, setDemo, onChangeRole, onSignOut }) {
  const { t } = useT()
  const [open, setOpen] = useState(false)
  const box = useRef()
  useEffect(() => {
    if (!open) return undefined
    const out = e => { if (e.key === 'Escape' || (e.type === 'pointerdown' && !box.current?.contains(e.target))) setOpen(false) }
    window.addEventListener('pointerdown', out); window.addEventListener('keydown', out)
    return () => { window.removeEventListener('pointerdown', out); window.removeEventListener('keydown', out) }
  }, [open])
  if (!user && !officer) return null
  const who = officer || user
  return (
    <div className="account" ref={box}>
      <button className="acc-btn" aria-expanded={open} aria-label={who.name} onClick={() => setOpen(!open)}>
        <Ic n={officer ? 'shield' : 'person'} /><span className="hide-sm">{who.name}</span><Ic n="down" /></button>
      <AnimatePresence>
        {open && (
          <motion.div className="menu" initial={{ opacity: 0, y: -8, scale: .97 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8, scale: .97 }} transition={{ duration: .16 }}>
            <div className="who">{t('signed_in_as')}
              <b>{who.name}</b>
              {officer ? (officer.gn === '__all__' ? t('all_divisions') : officer.gn) : <>{user.home_gn}<br />{user.nic_masked}, {user.phone}</>}
            </div>
            <label className="switch"><input type="checkbox" checked={demo} onChange={e => setDemo(e.target.checked)} /><span>{t('demo_mode')}</span></label>
            <p className="small muted">{t('demo_help')}</p>
            <button className="link" onClick={() => { setOpen(false); onChangeRole() }}><Ic n="swap" /> {t('change_role')}</button>
            <button className="link" onClick={() => { setOpen(false); onSignOut() }}><Ic n="signout" /> {t('sign_out')}</button>
          </motion.div>)}
      </AnimatePresence>
    </div>
  )
}

function Screens({ lang, setLang }) {
  const { t } = useT()
  const [role, setRole] = useState(() => store.get('bimsanna_role', null))
  const [user, setUser] = useState(() => store.get('bimsanna_user', null))
  const [officer, setOfficer] = useState(() => store.get('bimsanna_officer', null))
  const [demo, setDemoState] = useState(() => store.get('bimsanna_demo', true))
  const [meta, setMeta] = useState(null)
  const [tab, setTab] = useScreenHistory('tab', 'today')
  const setDemo = v => { setDemoState(v); store.set('bimsanna_demo', v) }

  useEffect(() => { get('/api/meta').then(m => { google.recaptcha = m.recaptcha_site_key || ''; google.push = m.push || { on: false }; setMeta(m) }).catch(() => {}) }, [])
  // A saved resident token is checked once; if the server no longer knows it, sign up again.
  // Only on the resident side: an officer's token is not a resident token, and the check would sign them out.
  useEffect(() => { if (role === 'resident' && user?.token) get('/api/me').then(u => { setUser(u); store.set('bimsanna_user', u) }).catch(e => { if (e.status === 401) signOut() }) }, [])

  const fresh = () => history.replaceState(null, '', location.pathname + location.search)      // the next person starts on the first screen
  const pickRole = r => { setRole(r); store.set('bimsanna_role', r) }
  // No sign-in: straight to the emergency or the crack report. Back goes to the guest home page.
  const startGuest = screen => { history.replaceState({ screen: 'home', depth: 0 }, ''); history.pushState({ screen, depth: 1 }, ''); pickRole('guest'); window.scrollTo(0, 0) }
  const signUp = () => { fresh(); pickRole('resident') }
  const changeRole = () => { fresh(); pickRole(null); setOfficer(null); store.set('bimsanna_officer', null) }
  const signOut = () => { fresh(); setUser(null); setOfficer(null); pickRole(null); store.set('bimsanna_user', null); store.set('bimsanna_officer', null) }
  const account = <AccountMenu user={role === 'resident' ? user : null} officer={role === 'officer' ? officer : null}
    demo={demo} setDemo={setDemo} onChangeRole={changeRole} onSignOut={signOut} />

  const officerIn = role === 'officer' && officer
  // The officer side is dark and denser. Set on <html>, so panels and dialogs outside the page follow too.
  useLayoutEffect(() => { document.documentElement.dataset.app = lang && officerIn ? 'officer' : 'public' }, [lang, officerIn])
  if (lang && officerIn) return (
    <div className="officer-app">
      <TopBar lang={lang} setLang={setLang} account={account} />
      <Suspense fallback={null}><Officer officer={officer} demo={demo} meta={meta} tab={tab} setTab={setTab} /></Suspense>
      <Chat role="officer" mainQuestions={meta?.main_questions?.officer || ['G1', 'G2', 'G4']} allQuestions={meta?.officer_questions} />
    </div>)
  if (lang && role === 'guest') return (
    <div className="resident-app guest">
      <TopBar lang={lang} setLang={setLang} account={<button className="btn small acc-signup" onClick={signUp}><Ic n="person" /> {t('guest_signup')}</button>} />
      <Suspense fallback={null}><ResidentApp user={null} demo={demo} meta={meta} onSignUp={signUp} /></Suspense>
    </div>)
  if (lang && role === 'resident' && user) return (
    <div className="resident-app">
      <TopBar lang={lang} setLang={setLang} account={account} />
      <Suspense fallback={null}><ResidentApp user={user} demo={demo} meta={meta} /></Suspense>
    </div>)

  const step = !lang ? 'lang' : !role ? 'role' : role === 'resident' ? 'signup' : 'login'
  return (
    <StartFrame step={step} lang={lang} setLang={setLang}>
      {step === 'lang' && <LanguageScreen onPick={setLang} onEmergency={() => { setLang(guessLang()); startGuest('sos') }} />}
      {step === 'role' && <RoleScreen onResident={() => pickRole('resident')} onOfficer={() => pickRole('officer_login')} onGuest={startGuest} />}
      {step === 'signup' && <SignupScreen onBack={() => pickRole(null)} onDone={u => { setUser(u); store.set('bimsanna_user', u); window.scrollTo(0, 0) }} />}
      {step === 'login' && <OfficerLogin onBack={() => pickRole(null)}
        onDone={o => { setOfficer(o); store.set('bimsanna_officer', o); pickRole('officer'); window.scrollTo(0, 0) }} />}
    </StartFrame>
  )
}

// Before a language is chosen, an emergency starts in the phone's language (Tamil or Sinhala; English otherwise).
const guessLang = () => { const l = (navigator.language || '').slice(0, 2); return l === 'ta' ? 'ta' : l === 'en' ? 'en' : 'si' }

export default function App() {
  const [lang, setLangState] = useState(() => store.get('bimsanna_lang', null))
  const setLang = l => { setLangState(l); store.set('bimsanna_lang', l) }
  useSpotlight()
  return (
    <LabelsProvider lang={lang || 'si'}>
      <Screens lang={lang} setLang={setLang} />
    </LabelsProvider>
  )
}
