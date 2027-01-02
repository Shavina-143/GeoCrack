import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { startOutbox } from './outbox'
import '@fontsource-variable/yaldevi'
import '@fontsource-variable/noto-sans-tamil'
import './styles.css'
import './theme.css'

// After a new version goes live, a page that was left open asks for files that no longer exist: reload it, once a minute at most.
window.addEventListener('vite:preloadError', e => {
  const last = Number(sessionStorage.getItem('geocrack_reload') || 0)
  if (Date.now() - last < 60000) return
  sessionStorage.setItem('geocrack_reload', String(Date.now()))
  e.preventDefault(); location.reload()
})

// Installable app: the service worker (public/sw.js) and Chrome's "Add to home screen" offer, kept for our own button.
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {}))
}
window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); window.__gcInstall = e; window.dispatchEvent(new Event('gc-installable')) })

startOutbox()

createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>)
