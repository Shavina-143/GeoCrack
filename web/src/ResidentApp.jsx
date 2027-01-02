import { useEffect } from 'react'
import { get, post, store } from './api'
import Chat from './Chat'
import { ResidentScreen } from './Home'
import { useT } from './i18n'
import { Ic } from './icons'
import { useWhere } from './Resident'
import { Pill, useScreenHistory } from './ui'
import { listenWhileOpen } from './Stay'

/* Reminds the resident when an update photo is due (one notification per report). */
function useDueReminders(user) {
  const { t, lang } = useT()
  useEffect(() => {
    if (!user?.token || !window.Notification) return
    const check = () => get('/api/my_reports', { lang }).then(items => {
      if (Notification.permission !== 'granted') return
      items.filter(r => r.next_photo_at && new Date(r.next_photo_at) <= new Date()).forEach(r => {
        const key = `geocrack_due_${r.id}`
        if (store.get(key)) return
        store.set(key, true)
        try { new Notification('GeoCrack', { body: `${t('next_photo_due')}: ${r.place}`, icon: '/icon-192.png?v=3', tag: key }) } catch {}
      })
    }).catch(() => {})
    check()
    const id = setInterval(check, 60000)
    return () => clearInterval(id)
  }, [user?.token, lang])
}

export default function ResidentApp({ user, demo, meta, onSignUp }) {
  const { t, lang } = useT()
  const [screen, go] = useScreenHistory('screen', 'home')
  const w = useWhere(lang)
  useDueReminders(user)
  useEffect(() => { if (meta) listenWhileOpen() }, [meta])
  // The person's own area comes from the phone's location, not from a form: warnings go to the right division.
  useEffect(() => {
    if (!user?.token || !w.where || w.where.src === 'demo') return
    const at = `${w.where.lat.toFixed(2)},${w.where.lng.toFixed(2)}`
    if (store.get('geocrack_area_sent') === at) return
    post('/api/me/area', { lat: w.where.lat, lng: w.where.lng }).then(() => store.set('geocrack_area_sent', at)).catch(() => {})
  }, [user?.token, w.where?.key])
  const reporting = screen.startsWith('report') && screen !== 'reports'
  const tab = ['map', 'reports'].includes(screen) ? screen : reporting ? 'report' : 'home'
  return (
    <>
      <main><ResidentScreen screen={screen} user={user} w={w} demo={demo} meta={meta} go={go} onSignUp={onSignUp} /></main>
      <nav className="dock" aria-label="GeoCrack">
        {[['home', 'home', 'web_tab_home'], ['map', 'map', 'web_map_tab'], ['report', 'camera', 'nav_report'], ['reports', 'reports', 'nav_mine_s'], ['sos', 'sos', 'nav_sos']].map(([k, i, label]) => {
          const on = k === 'sos' ? screen === 'sos' : tab === k && screen !== 'sos'
          return (
            <button key={k} className={`d-${k}`} aria-current={on ? 'page' : undefined} onClick={() => go(k)}>
              {on && k !== 'sos' && <Pill id="dock" />}<Ic n={i} size={24} /><span>{t(label)}</span></button>)
        })}
      </nav>
      <Chat role="resident" where={w.where} go={go} hidden={reporting || ['sos', 'drive'].includes(screen)} mainQuestions={meta?.main_questions?.resident || ['R1', 'R3', 'R5']}
        allQuestions={meta?.resident_questions} />
    </>
  )
}
