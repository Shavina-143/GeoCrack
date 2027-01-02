/* Reports written without a signal. They wait in this phone's own storage (photo included) and are sent when the
   signal returns. The server knows each report by its client_ref, so sending one twice never makes two. */
import { useEffect, useState } from 'react'
import { postForm } from './api'

const STORE = 'outbox'
const db = () => new Promise((ok, bad) => {
  const r = indexedDB.open('geocrack', 1)
  r.onupgradeneeded = () => r.result.createObjectStore(STORE, { keyPath: 'ref' })
  r.onsuccess = () => ok(r.result); r.onerror = () => bad(r.error)
})
const run = async (mode, fn) => {
  const d = await db()
  try {
    return await new Promise((ok, bad) => {
      const tx = d.transaction(STORE, mode), q = fn(tx.objectStore(STORE))
      tx.oncomplete = () => ok(q?.result); tx.onerror = () => bad(tx.error); tx.onabort = () => bad(tx.error)
    })
  } finally { d.close() }
}
export const waiting = () => run('readonly', s => s.getAll()).catch(() => [])
const tell = detail => window.dispatchEvent(new CustomEvent('gc-outbox', { detail }))

/* item: {ref, path, fields: {...}, photo: File, audio: Blob|null, at} */
export function toForm(item) {
  const f = new FormData()
  if (item.photo) f.append('photo', item.photo, item.photo.name || 'photo.jpg')
  if (item.audio) f.append('audio', item.audio, 'note.wav')
  Object.entries({ ...item.fields, client_ref: item.ref }).forEach(([k, v]) => v !== null && v !== undefined && f.append(k, v))
  return f
}
export async function keep(item) { await run('readwrite', s => s.put(item)); tell({}) }

/* Runs once for the whole app (main.jsx), on every screen: waiting reports go out as soon as the signal is back. */
export function startOutbox() {
  const later = () => waiting().then(w => w.some(i => !i.refused) && flush())
  later(); setInterval(later, 15000)
  window.addEventListener('online', later)
  document.addEventListener('visibilitychange', () => !document.hidden && later())
}

let busy = false
export async function flush() {
  if (busy) return
  busy = true
  let sent = 0
  try {
    for (const item of await waiting()) {
      try {
        await postForm(item.path, toForm(item))
        await run('readwrite', s => s.delete(item.ref)); sent++
      } catch (e) {
        if (!e.status || e.status === 429 || e.status >= 500) break        // still no signal, or the server is busy: try again later
        await run('readwrite', s => s.put({ ...item, refused: e.code }))   // refused: keep it, so the person can see it was not sent
      }
    }
  } finally { busy = false; tell({ sent }) }
}

export function useOutbox() {
  const [items, setItems] = useState([])
  const [sent, setSent] = useState(0)
  useEffect(() => {
    const load = e => { waiting().then(setItems); if (e?.detail?.sent) setSent(n => n + e.detail.sent) }
    load()
    window.addEventListener('gc-outbox', load)
    return () => window.removeEventListener('gc-outbox', load)
  }, [])
  return { items, sent }
}
