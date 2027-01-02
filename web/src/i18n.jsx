import { createContext, useContext, useEffect, useState } from 'react'
import { get, store } from './api'

const LabelsContext = createContext({ t: k => k, lang: 'si' })

export function LabelsProvider({ lang, children }) {
  const [labels, setLabels] = useState(() => store.get(`bimsanna_labels_${lang}`, {}))
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let live = true, again
    const saved = store.get(`bimsanna_labels_${lang}`)
    if (saved) setLabels(saved)                    // else the words on screen stay until the new ones are here
    const load = () => get('/api/labels', { lang })
      .then(l => { if (live) { setLabels(l); setFailed(false); store.set(`bimsanna_labels_${lang}`, l) } })
      .catch(() => { if (live) { setFailed(true); again = setTimeout(load, saved ? 30000 : 5000) } })
    load()
    document.documentElement.lang = lang
    return () => { live = false; clearTimeout(again) }
  }, [lang])
  const t = key => labels[key] || key.replace(/^web_/, '').replace(/_/g, ' ')
  if (!Object.keys(labels).length) return (        // the very first visit, before any words have arrived
    <main className="boot" role="status"><img src="/logo-full.webp" alt="GeoCrack" />
      {failed && <><p>සංඥා නැත · சிக்னல் இல்லை · No signal</p><a className="btn" href="tel:117">117</a></>}</main>)
  return <LabelsContext.Provider value={{ t, lang, ready: Object.keys(labels).length > 0 }}>{children}</LabelsContext.Provider>
}

export const useT = () => useContext(LabelsContext)
