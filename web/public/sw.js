/* GeoCrack service worker.
   1. Makes the app installable ("Add to home screen").
   2. Keeps the last start page and the app's files, so the app still opens when the network drops
      (sending a report still needs a connection; the app then offers SMS and 117).
   3. Shows warnings the GN officer has CONFIRMED, sent with Firebase Cloud Messaging (core/push.py).
   Nothing from /api is ever stored here. */
const SHELL = 'geocrack-shell-v4'

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SHELL).then(c => c.addAll(['/', '/logo-mark.webp', '/logo-name.webp', '/logo-full.webp', '/manifest.webmanifest', '/icon-192.png?v=3'])).catch(() => {}))
  self.skipWaiting()
})

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== SHELL).map(k => caches.delete(k))))
    .then(() => self.clients.claim()))
})

self.addEventListener('fetch', e => {
  const req = e.request
  const url = new URL(req.url)
  if (req.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return
  if (req.mode === 'navigate') {            // the page: newest from the network, the saved copy when offline
    e.respondWith(fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(SHELL).then(c => c.put('/', copy)) }
      return res
    }).catch(() => caches.match('/')))
    return
  }
  if (url.pathname.startsWith('/assets/')) { // file names change with every build, so a saved copy is never stale
    e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(SHELL).then(c => c.put(req, copy)) }
      return res
    })))
  }
})

/* ---- Firebase Cloud Messaging: only when the server has it switched on ---- */
try { importScripts('/api/push/sw-config.js') } catch (err) { self.GEOCRACK_FIREBASE = null }

const show = d => self.registration.showNotification(d.title || 'GeoCrack', {
  body: d.body || '', icon: '/icon-192.png?v=3', badge: '/icon-192.png?v=3', tag: 'geocrack-alert', renotify: true,
  requireInteraction: true, data: { url: d.url || '/' },
})

if (self.GEOCRACK_FIREBASE) {
  try {
    importScripts('https://www.gstatic.com/firebasejs/11.10.0/firebase-app-compat.js',
      'https://www.gstatic.com/firebasejs/11.10.0/firebase-messaging-compat.js')
    firebase.initializeApp(self.GEOCRACK_FIREBASE)
    firebase.messaging().onBackgroundMessage(p => show(p.data || {}))
  } catch (err) { /* Firebase could not load: the page still works */ }
}

self.addEventListener('notificationclick', e => {
  e.notification.close()
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(wins => {
    const w = wins.find(x => 'focus' in x), url = e.notification.data?.url || '/'
    return w ? w.focus().then(x => (url === '/' ? x : x.navigate(url))).catch(() => self.clients.openWindow(url)) : self.clients.openWindow(url)
  }))
})
