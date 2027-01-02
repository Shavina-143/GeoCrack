import { useEffect, useRef, useState } from 'react'
import { post } from './api'
import { AnimatePresence, motion } from 'motion/react'
import { useT } from './i18n'
import { Ic } from './icons'
import { useEscape } from './ui'

/* The GeoCrack assistant (Google ADK agent on the server; plain Gemini if ADK is not installed).
   Its round button floats above the tab bar, and says hello once per visit. `hidden` takes it away where it could cover a
   form, the road or the emergency button. The chat itself never opens by itself. */
const seenHint = () => { try { return !!sessionStorage.getItem('geocrack_chat_hint') } catch { return true } }
// On a phone the hello line would lie over Report Hazard when that button is low on the screen: then it stays away.
const overReport = () => { const r = innerWidth <= 960 && document.querySelector('.report-cta')?.getBoundingClientRect(); return !!r && r.bottom > innerHeight - 170 && r.top < innerHeight }
// Gemini marks words like **this** and lists like "* this": show bold words and dots instead of the signs.
const rich = s => String(s).replace(/^[ \t]*[*-][ \t]+/gm, '• ').split(/\*\*(.+?)\*\*/g).map((x, i) => (i % 2 ? <b key={i}>{x}</b> : x))

export default function Chat({ role, where, mainQuestions, allQuestions, hidden, go }) {
  const { t, lang } = useT()
  const [open, setOpen] = useState(false)
  const [hint, setHint] = useState(false)
  const noHint = () => { setHint(false); try { sessionStorage.setItem('geocrack_chat_hint', '1') } catch { /* private window */ } }
  useEffect(() => {
    if (hidden) { setOpen(false); setHint(false); return undefined }
    if (seenHint()) return undefined
    const show = setTimeout(() => !overReport() && setHint(true), 1500), hide = setTimeout(noHint, 14000)
    return () => { clearTimeout(show); clearTimeout(hide) }
  }, [hidden])
  const [log, setLog] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef()
  useEscape(() => setOpen(false))
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [log, busy])

  const ask = async ({ question, question_key }) => {
    const shown = question || t(`q_${question_key}`)
    setLog(l => [...l, { role: 'user', text: shown }])
    setBusy(true)
    try {
      const history = log.slice(-8)
      const r = await post('/api/chat', { role, lang, question, question_key, history, lat: where?.lat, lng: where?.lng })
      setLog(l => [...l, { role: 'model', text: r.answer }])
    } catch {
      setLog(l => [...l, { role: 'model', text: t('ch_offline') }])
    }
    setBusy(false)
  }
  const submit = e => { e.preventDefault(); const q = text.trim(); if (q && !busy) { setText(''); ask({ question: q }) } }
  const title = t(role === 'officer' ? 'assistant_gn_title' : 'assistant_title')

  return (
    <>
      <AnimatePresence>{open && (
        <motion.section className="chat" aria-label={title} initial={{ opacity: 0, y: 24, scale: .96 }} animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 24, scale: .96 }} transition={{ type: 'spring', stiffness: 420, damping: 34 }}>
          <header>
            <div><b>{title}</b>{!log.length && <small>{t('assistant_hint')}</small>}</div>
            <button aria-label={t('web_close')} onClick={() => setOpen(false)}><Ic n="close" /></button>
          </header>
          <div className="log">
            <div className="bubble bot">{t(role === 'officer' ? 'chat_welcome_gn' : 'chat_welcome')}</div>
            {log.map((m, i) => <div key={i} className={`bubble ${m.role === 'user' ? 'me' : 'bot'}`}>{m.role === 'user' ? m.text : rich(m.text)}</div>)}
            {go && !busy && log.at(-1)?.role === 'model' && <div className="chat-acts">
              <a className="btn call" href="tel:117"><Ic n="phone" /> {t('ch_call')}</a>
              <button className="btn" onClick={() => go('report')}><Ic n="camera" /> {t('nav_report')}</button>
              <button className="btn" onClick={() => { setOpen(false); go('map') }}><Ic n="map" /> {t('web_map_tab')}</button>
            </div>}
            {busy && <div className="bubble bot typing">{t('thinking')}…</div>}
            {busy && role !== 'officer' && <div className="bubble bot"><b>{t('ch_wait')}</b></div>}
            <div ref={end} />
          </div>
          <div className="chips" role="list" aria-label={t('web_more_questions')}>
            {[...(mainQuestions || []), ...(allQuestions || []).filter(k => !(mainQuestions || []).includes(k))]
              .map(k => <button key={k} disabled={busy} onClick={() => ask({ question_key: k })}>{t(`q_${k}`)}</button>)}
          </div>
          <form onSubmit={submit}>
            <input value={text} onChange={e => setText(e.target.value)} placeholder={t('ask_placeholder')} aria-label={t('ask_placeholder')} />
            <button type="submit" aria-label="Send" disabled={busy}><Ic n="send" /></button>
          </form>
        </motion.section>
      )}</AnimatePresence>
      {!hidden && !open && <>
        {hint && <div className="chat-hint" role="status"><p className="ch-long">{t('chat_hint')}</p><p className="ch-short">{t('bl_menu')}</p><button aria-label={t('web_close')} onClick={noHint}><Ic n="close" /></button></div>}
        <button className="chat-fab" aria-label={t('bl_menu')} title={t('bl_menu')} onClick={() => { noHint(); setOpen(true) }}><Ic n="chat" size={28} /></button>
      </>}
    </>
  )
}
