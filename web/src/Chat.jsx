import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { post } from './api'
import { AnimatePresence, motion } from 'motion/react'
import { useT } from './i18n'
import { Ic } from './icons'
import { useEscape } from './ui'

/* The GeoCrack assistant (Google ADK agent on the server; plain Gemini if ADK is not installed).
   Its button is in the top bar, so it never covers a form or the map; it never opens by itself. */
export default function Chat({ role, where, mainQuestions, allQuestions }) {
  const { t, lang } = useT()
  const [open, setOpen] = useState(false)
  const [slot, setSlot] = useState(null)
  useEffect(() => setSlot(document.getElementById('ask-slot')), [])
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
      setLog(l => [...l, { role: 'model', text: t('web_offline') }])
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
            <div><b>{title}</b><small>{t('assistant_hint')}</small></div>
            <button aria-label={t('web_close')} onClick={() => setOpen(false)}><Ic n="close" /></button>
          </header>
          <div className="log">
            <div className="bubble bot">{t(role === 'officer' ? 'chat_welcome_gn' : 'chat_welcome')}</div>
            {log.map((m, i) => <div key={i} className={`bubble ${m.role === 'user' ? 'me' : 'bot'}`}>{m.text}</div>)}
            {busy && <div className="bubble bot typing">{t('thinking')}…</div>}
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
      {slot && createPortal(<button className="acc-btn" aria-label={t('bl_menu')} aria-expanded={open} onClick={() => setOpen(o => !o)}><Ic n={open ? 'close' : 'chat'} /><span className="hide-md">{t('bl_menu')}</span></button>, slot)}
    </>
  )
}
