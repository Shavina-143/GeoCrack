import { useEffect, useState } from 'react'
import { google, post, store } from './api'
import { useT } from './i18n'
import { Ic } from './icons'

/* "Stay alerted" card on the resident home page:
   1. Add GeoCrack to the home screen (Android: Chrome's own install box; iPhone: Share -> Add to Home Screen).
   2. Get alerts on this phone (Firebase Cloud Messaging): only warnings the GN officer has confirmed and
      notices for the area. Shown only when the server has Firebase switched on. */

const standalone = () => window.matchMedia?.('(display-mode: standalone)').matches || navigator.standalone === true
const iphone = () => /iphone|ipad|ipod/i.test(navigator.userAgent)

async function firebaseMessaging() {
  const { initializeApp, getApps } = await import('firebase/app')
  const { getMessaging } = await import('firebase/messaging')
  const app = getApps()[0] || initializeApp(google.push.config)
  return getMessaging(app)
}

// While the app is open, a confirmed warning still shows as a notification.
export async function listenWhileOpen() {
  if (!google.push?.on || !store.get('geocrack_push') || window.Notification?.permission !== 'granted') return
  try {
    const { onMessage } = await import('firebase/messaging')
    const reg = await navigator.serviceWorker.ready
    onMessage(await firebaseMessaging(), p => {
      const d = p.data || {}
      reg.showNotification(d.title || 'GeoCrack', { body: d.body || '', icon: '/icon-192.png?v=2', tag: 'geocrack-alert', renotify: true })
    })
  } catch {}
}

async function turnOn(where, lang) {
  if (!('Notification' in window) || !('serviceWorker' in navigator)) throw new Error('unsupported')
  const perm = await Notification.requestPermission()
  if (perm !== 'granted') throw new Error('denied')
  const reg = await navigator.serviceWorker.register('/sw.js')
  await navigator.serviceWorker.ready
  const { getToken } = await import('firebase/messaging')
  const token = await getToken(await firebaseMessaging(), { vapidKey: google.push.vapid, serviceWorkerRegistration: reg })
  const r = await post('/api/push/subscribe', { token, lat: where?.lat, lng: where?.lng, lang })
  store.set('geocrack_push', { token, gn: r.gn })
  listenWhileOpen()
  return r.gn
}

export function StayAlerted({ where }) {
  const { t, lang } = useT()
  const [canInstall, setCanInstall] = useState(!!window.__gcInstall)
  const [installed, setInstalled] = useState(standalone())
  const [push, setPush] = useState(() => store.get('geocrack_push'))
  const [state, setState] = useState('')            // '' | busy | denied | failed
  useEffect(() => {
    const ok = () => setCanInstall(true)
    const done = () => { setInstalled(true); setCanInstall(false) }
    window.addEventListener('gc-installable', ok); window.addEventListener('appinstalled', done)
    return () => { window.removeEventListener('gc-installable', ok); window.removeEventListener('appinstalled', done) }
  }, [])
  const pushOn = google.push?.on
  const needInstallFirst = pushOn && iphone() && !installed          // iPhone notifications work only from the home screen
  if (installed && (!pushOn || push)) return push ? <p className="small muted stay-done"><Ic n="ok" /> {t('push_on').replace('{gn}', push.gn || '')}</p> : null
  const install = async () => { const e = window.__gcInstall; if (!e) return; e.prompt(); const c = await e.userChoice; if (c.outcome === 'accepted') setInstalled(true); window.__gcInstall = null; setCanInstall(false) }
  const alerts = async () => {
    setState('busy')
    try { const gn = await turnOn(where, lang); setPush({ gn }); setState('') }
    catch (e) { setState(e.message === 'denied' ? 'denied' : 'failed') }
  }
  return (
    <section className="stay panel">
      <h3 aria-level="2"><Ic n="bell" /> {t('stay_title')}</h3>
      {!installed && <div className="stay-row">
        <div className="grow"><b>{t('install_title')}</b><div className="small muted">{iphone() ? t('install_ios') : `${t('install_sub')}${canInstall ? '' : ` ${t('install_menu')}`}`}</div></div>
        {canInstall && <button className="btn" onClick={install}><Ic n="download" /> {t('install_btn')}</button>}
      </div>}
      {pushOn && <div className="stay-row">
        <div className="grow"><b>{t('push_title')}</b><div className="small muted">{needInstallFirst ? t('push_ios') : t('push_sub')}</div>
          {state === 'denied' && <div className="small bad-text">{t('push_denied')}</div>}
          {state === 'failed' && <div className="small bad-text">{t('push_failed')}</div>}
          {push && <div className="small ok-text"><Ic n="ok" /> {t('push_on').replace('{gn}', push.gn || '')}</div>}</div>
        {!push && !needInstallFirst && <button className="btn primary" disabled={state === 'busy' || !where} onClick={alerts}><Ic n="bell" /> {t('push_btn')}</button>}
      </div>}
    </section>
  )
}
