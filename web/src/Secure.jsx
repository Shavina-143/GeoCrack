import { Ic } from './icons'
import { useEffect, useState } from 'react'
import { authHeader } from './api'
import { useT } from './i18n'

/* Private files (photos, voice notes) are fetched with the normal sign-in header and shown from
   a temporary in-memory link (blob:). No token ever goes into a URL, nothing reusable is created,
   and the memory link is released when the picture or player leaves the screen. */
function useSecureFile(url) {
  const [state, setState] = useState({ src: null, error: false })
  useEffect(() => {
    if (!url) return undefined
    let alive = true
    let made = null
    setState({ src: null, error: false })
    fetch(url, { headers: authHeader() })
      .then(r => { if (!r.ok) throw new Error(String(r.status)); return r.blob() })
      .then(b => { if (!alive) return; made = URL.createObjectURL(b); setState({ src: made, error: false }) })
      .catch(() => alive && setState({ src: null, error: true }))
    return () => { alive = false; if (made) URL.revokeObjectURL(made) }
  }, [url])
  return state
}

export function SecureImg({ src, alt = '', hideOnError = true, ...rest }) {
  const { src: blob, error } = useSecureFile(src)
  if (error) return hideOnError ? null : <span className="small muted">—</span>
  if (!blob) return <span className="img-wait" aria-busy="true" />
  return <img src={blob} alt={alt} {...rest} />
}

export function SecureAudio({ src, transcript }) {
  const { t } = useT()
  const { src: blob, error } = useSecureFile(src)
  return (
    <div className="voice-box">
      <div className="small"><b><Ic n="mic" /> {t('as_voice')}</b></div>
      {error ? <p className="small muted" role="status">{t('audio_missing')}</p>
        : blob ? <audio controls preload="metadata" src={blob} style={{ width: '100%' }} />
          : <p className="small muted">{t('web_loading')}</p>}
      {transcript && <p className="small" style={{ margin: '.3rem 0 0' }}>“{transcript}”</p>}
    </div>
  )
}

/* Open a private photo in a new tab without putting a token in the address. */
export async function openSecure(url) {
  const w = window.open('', '_blank')
  try {
    const r = await fetch(url, { headers: authHeader() })
    if (!r.ok) throw new Error()
    const u = URL.createObjectURL(await r.blob())
    if (w) w.location.href = u; else window.location.href = u
    setTimeout(() => URL.revokeObjectURL(u), 60000)
  } catch { if (w) w.close() }
}
