import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import '@fontsource-variable/yaldevi'
import '@fontsource-variable/noto-sans-tamil'
import './styles.css'

// After a new version goes live, a page that was left open asks for files that no longer exist: reload it, once a minute at most.
window.addEventListener('vite:preloadError', e => {
  const last = Number(sessionStorage.getItem('geocrack_reload') || 0)
  if (Date.now() - last < 60000) return
  sessionStorage.setItem('geocrack_reload', String(Date.now()))
  e.preventDefault(); location.reload()
})

createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>)
