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

export function authHeader() {
  const officer = store.get('bimsanna_officer')
  const user = store.get('bimsanna_user')
  const token = officer?.token || user?.token
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export class ApiError extends Error {
  constructor(code, status) { super(code); this.code = code; this.status = status }
}

async function handle(res, path = '') {
  let body = null
  try { body = await res.json() } catch {}
  // An officer session that has ended (12 hours, or the account changed): back to the sign-in screen.
  if (res.status === 401 && path.startsWith('/api/officer/') && store.get('bimsanna_officer')) {
    store.set('bimsanna_officer', null)
    location.reload()
  }
  if (!res.ok) throw new ApiError(body?.error || `http_${res.status}`, res.status)
  return body
}

export async function get(path, params = {}) {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''))
  const res = await fetch(`${API_BASE}${path}${q.toString() ? `?${q}` : ''}`, { headers: authHeader() })
  return handle(res, path)
}

export async function post(path, body = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeader() }, body: JSON.stringify(body),
  })
  return handle(res, path)
}

export async function postForm(path, form) {
  const res = await fetch(`${API_BASE}${path}`, { method: 'POST', headers: authHeader(), body: form })
  return handle(res, path)
}

// Private files: plain URL; Secure.jsx fetches it with the sign-in header (no token in the link).
export const photoUrl = (kind, id, extra = '') => `${API_BASE}/api/photo/${kind}/${id}${extra}`
export const audioUrl = (kind, id) => `${API_BASE}/api/audio/${kind}/${id}`

// Poll a background job (a report takes 30-70 s); onUpdate gets each new state.
export async function waitForJob(job, onUpdate) {
  for (;;) {
    const s = await get(`/api/jobs/${job}`)
    onUpdate(s)
    if (s.state !== 'running') return s
    await new Promise(r => setTimeout(r, 900))
  }
}
