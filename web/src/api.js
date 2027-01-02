// Talks to the Python API (api.py). The Gemini key never reaches the browser.
//
// Where the API is:
//   same address as the app (uvicorn serves web/dist)      -> ""   (default)
//   Firebase Hosting + laptop tunnel                       -> open the app once with ?api=https://xxxx.trycloudflare.com
//   or build with VITE_API_URL=https://...  npm run build
const fromQuery = new URLSearchParams(location.search).get('api')
if (fromQuery) localStorage.setItem('bimsanna_api', fromQuery.replace(/\/$/, ''))
export const API_BASE = localStorage.getItem('bimsanna_api') || import.meta.env.VITE_API_URL || ''

export const store = {
  get: (k, d = null) => { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v) } catch { return d } },
  set: (k, v) => { try { v === null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)) } catch {} },
}

// A random id for this browser, so the GN can see several reports came from one phone and the server can
// limit floods. Only a salted hash of it is stored on the server.
export function deviceId() {
  let id = store.get('geocrack_device')
  if (!id) { id = (crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`).replace(/[^a-z0-9-]/gi, ''); store.set('geocrack_device', id) }
  return id
}

// Who this tab is for. Kept in memory, so an officer tab and a citizen tab can be open in one browser
// and each sends its own session.
export const tab = { role: null }

export function authHeader() {
  const token = store.get(tab.role === 'officer' ? 'bimsanna_officer' : 'bimsanna_user')?.token
  return { ...(token ? { Authorization: `Bearer ${token}` } : {}), 'X-Device': deviceId() }
}

// The area named in the link that opened the app (an SMS for one GN or DS division), if any.
export const linkArea = { at: '', at_ds: '' }

// Not signed in (an emergency or a report without an account)?
export const isGuest = () => !authHeader().Authorization

// Google services switched on for this server (filled from /api/meta by App.jsx).
export const google = { recaptcha: '', push: { on: false } }

// Google reCAPTCHA (invisible): only for reports sent without an account. Returns '' when it is off or
// cannot load (no internet to Google): the report is still sent and the GN still gets it.
let recaptchaLoad = null
export async function captcha(action) {
  if (!google.recaptcha || !isGuest()) return ''
  try {
    recaptchaLoad ||= new Promise((ok, bad) => {
      const s = document.createElement('script')
      s.src = `https://www.google.com/recaptcha/api.js?render=${encodeURIComponent(google.recaptcha)}`
      s.async = true; s.onload = ok; s.onerror = bad
      document.head.appendChild(s)
    })
    await recaptchaLoad
    await new Promise(r => window.grecaptcha.ready(r))
    return await Promise.race([window.grecaptcha.execute(google.recaptcha, { action }), new Promise(r => setTimeout(() => r(''), 4000))])
  } catch { return '' }
}

export class ApiError extends Error {
  constructor(code, status, info) { super(code); this.code = code; this.status = status; this.info = info || {} }
}

// Is there a connection? The bar at the top of every screen says so (App.jsx), and a screen that could not load its
// list must never say "none". back: goes up by one each time the connection returns, so those lists load again.
export const net = { off: navigator.onLine === false, back: 0 }
function setNet(off) {
  if (off === net.off) return
  net.off = off
  if (!off) net.back++
  window.dispatchEvent(new Event('geocrack-net'))
}
window.addEventListener('offline', () => setNet(true))
window.addEventListener('online', () => setNet(false))
export async function reach(url, options) {
  try { const res = await fetch(url, options); setNet(false); return res } catch (e) { if (e.name !== 'AbortError') setNet(true); throw e }
}

async function handle(res, path = '') {
  let body = null
  try { body = await res.json() } catch {}
  // An officer session that has ended (12 hours, or the account changed): back to the sign-in screen.
  if (res.status === 401 && path.startsWith('/api/officer/') && store.get('bimsanna_officer')) {
    store.set('bimsanna_officer', null)
    location.reload()
  }
  if (!res.ok) throw new ApiError(body?.error || `http_${res.status}`, res.status, body)
  return body
}

export async function get(path, params = {}) {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''))
  const res = await reach(`${API_BASE}${path}${q.toString() ? `?${q}` : ''}`, { headers: authHeader() })
  return handle(res, path)
}

export async function post(path, body = {}) {
  const res = await reach(`${API_BASE}${path}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeader() }, body: JSON.stringify(body),
  })
  return handle(res, path)
}

export async function postForm(path, form) {
  const res = await reach(`${API_BASE}${path}`, { method: 'POST', headers: authHeader(), body: form })
  return handle(res, path)
}

// Private files: plain URL; Secure.jsx fetches it with the sign-in header (no token in the link).
export const photoUrl = (kind, id, extra = '') => `${API_BASE}/api/photo/${kind}/${id}${extra}`
export const audioUrl = (kind, id) => `${API_BASE}/api/audio/${kind}/${id}`

// Poll a background job (a photo check takes 3-6 s, at most 45); onUpdate gets each new state.
// A weak signal may drop some of the questions: the check goes on, so it only gives up after 20 in a row.
export async function waitForJob(job, onUpdate) {
  for (let lost = 0; ;) {
    let s
    try { s = await get(`/api/jobs/${job}`); lost = 0 } catch (e) {
      if (e.status || ++lost >= 20) throw e
      await new Promise(r => setTimeout(r, 1500))
      continue
    }
    onUpdate(s)
    if (s.state !== 'running') return s
    await new Promise(r => setTimeout(r, 900))
  }
}
