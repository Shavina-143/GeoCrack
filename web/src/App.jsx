import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { get, google, linkArea, net, reach, store, tab as thisTab } from './api'
import Chat from './Chat'
import { AnimatePresence, motion } from 'motion/react'
import { LangSwitch, LoginPage } from './Start'
import { LabelsProvider, useT } from './i18n'
import { Ic } from './icons'
import { useNet, useScreenHistory, useSpotlight } from './ui'

// The resident and the officer side load separately, so a phone never downloads the other one.
const Officer = lazy(() => import('./Officer'))
const ResidentApp = lazy(() => import('./ResidentApp'))

function TopBar({ lang, setLang, account }) {
  return (
    <header className="topbar">
      <a className="brand" href="/" aria-label="GeoCrack" onClick={e => { e.preventDefault(); window.scrollTo({ top: 0, behavior: 'smooth' }) }}><img className="brand-mark" src="/logo-mark.webp" alt="" /><img className="brand-name hide-sm" src="/logo-name.webp" alt="" /></a>
      <span className="spacer" />
      <LangSwitch lang={lang} setLang={setLang} />
      {account}
    </header>
  )
}

/* No connection: said at the top of every screen, until the phone reaches the server again. */
function NetBar() {
  const { t } = useT()
  const { off } = useNet()
  useEffect(() => {
    if (!off) return
    const id = setInterval(() => { reach('/api/health').catch(() => {}) }, 8000)
    return () => clearInterval(id)
  }, [off])
  return off || net.off ? <div className="net-off" role="alert"><Ic n="signal" /> <span>{t('net_off')}</span><a className="btn small" href="tel:117"><Ic n="phone" /> 117</a></div> : null
}

function AccountMenu({ user, officer, demo, setDemo, onChangeRole, onSignOut }) {
  const { t } = useT()
  const [open, setOpen] = useState(false)
  const [me, setMe] = useState(null)              // read from the server when the menu opens; never kept on the phone
  const box = useRef()
  useEffect(() => { if (open && user) get('/api/me').then(setMe).catch(() => {}) }, [open])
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
              {officer ? (officer.gn === '__all__' ? t('all_divisions') : officer.gn) : me && <>{me.home_gn}{me.home_gn && <br />}{me.nic_masked}, {me.phone}</>}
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

// Links from an SMS, a poster or a shared message: /report opens the report form, /centres the open safety centres,
// both at once and with no sign-in. Back goes to the home page.
const SRC = new URLSearchParams(location.search).get('src') || ''          // read first: the address is cleaned below
const OPEN = { '/report': 'report', '/centres': 'help' }[location.pathname]
if (OPEN) {
  const q = new URLSearchParams(location.search)
  linkArea.at = q.get('at') || ''; linkArea.at_ds = q.get('at_ds') || ''
  const resident = store.get('bimsanna_role', null) === 'resident' && store.get('bimsanna_user', null)?.token
  try { sessionStorage.setItem('geocrack_tab_role', resident ? 'resident' : 'guest') } catch { /* private window */ }
  history.replaceState({ screen: 'home', depth: 0 }, '', '/')
  history.pushState({ screen: OPEN, depth: 1 }, '')
}

// SRC = opened from a poster, a shared message or an SMS: one is added to that day's count, once a day for this phone.
if (/^(qr|wa|sms)-LK\d{7}$/.test(SRC)) {
  const key = `${new Date().toDateString()} ${SRC}`
  if (store.get('geocrack_counted', '') !== key) { store.set('geocrack_counted', key); fetch('/api/visit', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ src: SRC }) }).catch(() => {}) }
  if (!OPEN) history.replaceState(history.state, '', location.pathname)
}

function Screens({ lang, setLang }) {
  const { t } = useT()
  const [role, setRole] = useState(() => { try { const r = sessionStorage.getItem('geocrack_tab_role'); if (r !== null) return r || null } catch { /* private window */ } return store.get('bimsanna_role', null) })
  thisTab.role = role                              // before any request of this screen is sent
  const [user, setUser] = useState(() => store.get('bimsanna_user', null))
  const [officer, setOfficer] = useState(() => store.get('bimsanna_officer', null))
  const [demo, setDemoState] = useState(() => store.get('bimsanna_demo', false))
  const [meta, setMeta] = useState(null)
  const [tab, setTab] = useScreenHistory('tab', 'today')
  const setDemo = v => { setDemoState(v); store.set('bimsanna_demo', v) }

  useEffect(() => { get('/api/meta').then(m => { google.recaptcha = m.recaptcha_site_key || ''; google.push = m.push || { on: false }; setMeta(m) }).catch(() => {}) }, [])
  // The saved session is checked once. Only the token and the name are kept on the phone (older versions kept more: dropped here).
  useEffect(() => { if (role === 'resident' && user?.token) get('/api/me').then(u => keepUser({ token: user.token, name: u.name })).catch(e => { if (e.status === 401) signOut() }) }, [])
  const keepUser = ({ token, name }) => { const u = { token, name }; setUser(u); store.set('bimsanna_user', u) }

  const fresh = () => history.replaceState(null, '', location.pathname + location.search)      // the next person starts on the first screen
  // Kept for the phone, and for this tab alone: a refresh stays on the same side.
  const pickRole = r => { setRole(r); store.set('bimsanna_role', r); try { sessionStorage.setItem('geocrack_tab_role', r || '') } catch { /* private window */ } }
  // No sign-in: straight to the emergency or the crack report. Back goes to the guest home page.
  const startGuest = screen => { history.replaceState({ screen: 'home', depth: 0 }, ''); history.pushState({ screen, depth: 1 }, ''); pickRole('guest'); window.scrollTo(0, 0) }
  const signUp = () => { fresh(); pickRole(null); window.scrollTo(0, 0) }
  const changeRole = () => { fresh(); pickRole(null); setOfficer(null); store.set('bimsanna_officer', null) }
  // Signing out ends this person's session only: a citizen tab does not sign out the officer tab beside it.
  const signOut = () => {
    if (role === 'officer') { setOfficer(null); store.set('bimsanna_officer', null) } else { setUser(null); store.set('bimsanna_user', null); store.set('geocrack_area_sent', null) }
    fresh(); pickRole(null)
  }
  const account = <AccountMenu user={role === 'resident' ? user : null} officer={role === 'officer' ? officer : null}
    demo={demo} setDemo={setDemo} onChangeRole={changeRole} onSignOut={signOut} />

  const officerIn = role === 'officer' && officer
  useLayoutEffect(() => { document.documentElement.dataset.app = officerIn ? 'officer' : 'public' }, [officerIn])
  if (officerIn) return (
    <div className="officer-app">
      <TopBar lang={lang} setLang={setLang} account={account} />
      <Suspense fallback={null}><Officer officer={officer} demo={demo} meta={meta} tab={tab} setTab={setTab} /></Suspense>
      <Chat role="officer" mainQuestions={meta?.main_questions?.officer || ['G1', 'G2', 'G4']} allQuestions={meta?.officer_questions} />
    </div>)
  if (role === 'guest') return (
    <div className="resident-app guest">
      <TopBar lang={lang} setLang={setLang} account={<button className="btn small" onClick={signUp}><Ic n="person" /> <span className="hide-xs">{t('guest_signup')}</span></button>} />
      <Suspense fallback={null}><ResidentApp user={null} demo={demo} meta={meta} onSignUp={signUp} /></Suspense>
    </div>)
  if (role === 'resident' && user) return (
    <div className="resident-app">
      <TopBar lang={lang} setLang={setLang} account={account} />
      <Suspense fallback={null}><ResidentApp user={user} demo={demo} meta={meta} /></Suspense>
    </div>)

  return <LoginPage lang={lang} setLang={setLang} meta={meta} saved={user} onContinue={() => { fresh(); pickRole('resident') }} onEmergency={() => startGuest('sos')}
    onCitizen={u => { keepUser(u); fresh(); pickRole('resident'); window.scrollTo(0, 0) }}
    onOfficer={o => { setOfficer(o); store.set('bimsanna_officer', o); fresh(); pickRole('officer'); window.scrollTo(0, 0) }} />
}

// The app opens in the phone's own language; the switch at the top changes it.
const guessLang = () => { const l = (navigator.language || '').slice(0, 2); return l === 'ta' ? 'ta' : l === 'en' ? 'en' : 'si' }

export default function App() {
  const [lang, setLangState] = useState(() => store.get('bimsanna_lang', null) || guessLang())
  const setLang = l => { setLangState(l); store.set('bimsanna_lang', l) }
  useSpotlight()
  return (
    <LabelsProvider lang={lang}>
      <NetBar />
      <Screens lang={lang} setLang={setLang} />
    </LabelsProvider>
  )
}
