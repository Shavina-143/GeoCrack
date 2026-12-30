import { useEffect } from 'react'
import { get, store } from './api'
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

export default function ResidentApp({ user, demo, meta, onSignUp }) {
  const { t, lang } = useT()
  const [screen, go] = useScreenHistory('screen', 'home')
  const w = useWhere(lang)
  useDueReminders(user)
  useEffect(() => { if (meta) listenWhileOpen() }, [meta])
  const tab = ['map', 'reports', 'sos'].includes(screen) ? screen : 'home'
  return (
    <>
      <ResidentScreen screen={screen} user={user} w={w} demo={demo} go={go} onSignUp={onSignUp} />
      <nav className="dock" aria-label="GeoCrack">
        {[['home', 'home', t('web_tab_home')], ['map', 'map', t('web_map_tab')], ['reports', 'reports', t('my_reports')]].map(([k, i, label]) => (
          <button key={k} aria-current={tab === k ? 'page' : undefined} onClick={() => go(k)}>
            {tab === k && <Pill id="dock" />}<Ic n={i} size={22} /><span>{label}</span></button>
        ))}
        <button className="dock-sos" aria-current={screen === 'sos' ? 'page' : undefined} onClick={() => go('sos')}><Ic n="sos" size={22} /><span>{t('tile_sos')}</span></button>
      </nav>
      <Chat role="resident" where={w.where} mainQuestions={meta?.main_questions?.resident || ['R1', 'R3', 'R5']}
        allQuestions={meta?.resident_questions} />
    </>
  )
}

