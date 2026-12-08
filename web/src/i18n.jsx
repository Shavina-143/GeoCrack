import { createContext, useContext, useEffect, useState } from 'react'
import { get, store } from './api'

const LabelsContext = createContext({ t: k => k, lang: 'si' })

export function LabelsProvider({ lang, children }) {
  const [labels, setLabels] = useState(() => store.get(`bimsanna_labels_${lang}`, {}))
  useEffect(() => {
    let live = true
    setLabels(store.get(`bimsanna_labels_${lang}`, {}))
    get('/api/labels', { lang }).then(l => { if (live) { setLabels(l); store.set(`bimsanna_labels_${lang}`, l) } })
      .catch(() => {})
    document.documentElement.lang = lang
    return () => { live = false }
  }, [lang])
  const t = key => labels[key] || key.replace(/^web_/, '').replace(/_/g, ' ')
  return <LabelsContext.Provider value={{ t, lang, ready: Object.keys(labels).length > 0 }}>{children}</LabelsContext.Provider>
}

export const useT = () => useContext(LabelsContext)
