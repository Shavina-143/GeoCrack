import { useCallback, useEffect, useState } from 'react'
import { get } from './api'
import { when } from './common'
import { Ic } from './icons'
import { useT } from './i18n'

const STEPS = [['submitted', 'send'], ['assigned', 'person'], ['dispatched', 'car'], ['resolved', 'ok']]

/* The four steps every report goes through. A step the officer skipped stays empty instead of being ticked. */
export function Tracker({ track }) {
  const { t, lang } = useT()
  const { step, closed, at = {}, note, who } = track
  const say = closed ? t('trk_s_closed') : t(`trk_s${step}`)
  return (
    <div className="track">
      <ol className="tracker">
        {STEPS.map(([k, icon], i) => {
          const skipped = i < step && i > 0 && !at[k]
          const last = i === 3 && closed
          return (
            <li key={k} className={`${i < step && !skipped ? 'done' : ''}${i === step ? ' now' : ''}${skipped ? ' skipped' : ''}`} aria-current={i === step ? 'step' : undefined}>
              <span className="tk-dot"><Ic n={last ? 'close' : i < step && !skipped ? 'check' : icon} /></span>
              <b>{t(last ? 'trk_not_confirmed' : `trk_${k}`)}</b>
              {at[k] && <small>{when(at[k], lang)}</small>}
            </li>)
        })}
      </ol>
      <p className="tk-say">{note && who ? `${note}: ${who}` : `${say}${note ? ` ${note}` : ''}`}</p>
    </div>
  )
}

export function useMyTrack(refresh) {
  const { lang } = useT()
  const [items, setItems] = useState(null)
  const load = useCallback(() => get('/api/my_track', { lang }).then(setItems).catch(() => setItems(x => x || [])), [lang])
  useEffect(() => {
    load()
    const id = setInterval(() => !document.hidden && load(), 20000)       // the officer's decision shows up without a refresh
    return () => clearInterval(id)
  }, [load, refresh])
  return items
}

export function TrackCard({ r, children }) {
  const { t, lang } = useT()
  return (
    <article className="track-card">
      <header><h3 aria-level="2"><Ic n={r.kind === 'sos' ? 'sos' : r.kind === 'road' ? 'road' : 'slope'} /> {r.what}</h3><span className="badge ref">{r.ref}</span></header>
      <p className="muted"><Ic n="pin" /> {r.place}<br /><Ic n="clock" /> {when(r.sent, lang)}</p>
      <Tracker track={r.track} />
      {r.joined && <p className="small muted"><Ic n="people" /> {t('rp_joined')}</p>}
      {r.reason && <p className="small"><Ic n="note" /> {r.reason}</p>}
      {r.gn_note && <p className="small"><Ic n="note" /> {r.gn_note}</p>}
      {children}
    </article>
  )
}
