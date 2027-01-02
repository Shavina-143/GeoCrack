import { useCallback, useEffect, useRef, useState } from 'react'
import { API_BASE, get, postForm } from './api'
import { PageHead, when } from './common'
import { Ic } from './icons'
import { useT } from './i18n'

const ICON = b => (b === 'completely_blocked' ? 'closed' : b === 'one_lane_blocked' ? 'road' : 'warn')
const LEVEL = b => (b === 'completely_blocked' ? 'red' : b === 'one_lane_blocked' ? 'amber' : 'yellow')
const GLANCE_MS = 10000, DRIVING = 2.5                   // the picture closes itself after 10 s; 2.5 m/s (9 km/h) and faster is driving
const FAR = 2000, NEAR = 400                             // metres: warn once when it comes into range, once more close to it

/* Direction of travel from two positions, for phones that do not report a heading. */
function bearing(a, b) {
  const r = Math.PI / 180, y = Math.sin((b.lng - a.lng) * r) * Math.cos(b.lat * r)
  const x = Math.cos(a.lat * r) * Math.sin(b.lat * r) - Math.sin(a.lat * r) * Math.cos(b.lat * r) * Math.cos((b.lng - a.lng) * r)
  return (Math.atan2(y, x) / r + 360) % 360
}
const metres = (a, b) => Math.hypot((b.lat - a.lat) * 111320, (b.lng - a.lng) * 111320 * Math.cos(a.lat * Math.PI / 180))

/* Sound: a short tone, then the sentence. The recorded Gemini voice when the server has it, otherwise the phone's own voice. */
function useVoice(lang) {
  const ctx = useRef(null), playing = useRef(null)
  const wake = () => { ctx.current ||= new (window.AudioContext || window.webkitAudioContext)(); ctx.current.resume?.(); window.speechSynthesis?.getVoices() }
  const stop = () => { try { playing.current?.stop() } catch {} playing.current = null; window.speechSynthesis?.cancel() }
  const say = async h => {
    stop()
    const c = ctx.current
    if (c) [0, .22].forEach(at => {
      const o = c.createOscillator(), g = c.createGain()
      o.frequency.value = at ? 990 : 740; o.connect(g).connect(c.destination)
      g.gain.setValueAtTime(.0001, c.currentTime + at); g.gain.exponentialRampToValueAtTime(.5, c.currentTime + at + .02); g.gain.exponentialRampToValueAtTime(.0001, c.currentTime + at + .18)
      o.start(c.currentTime + at); o.stop(c.currentTime + at + .2)
    })
    try {
      const r = await fetch(`${API_BASE}${h.voice}`)
      if (!r.ok || !c) throw new Error('no voice')
      const src = c.createBufferSource()
      src.buffer = await c.decodeAudioData(await r.arrayBuffer())
      src.connect(c.destination); src.start(c.currentTime + .5); playing.current = src
    } catch {
      if (!window.speechSynthesis) return
      const u = new SpeechSynthesisUtterance(`${h.what} ${h.do}`)
      u.lang = { si: 'si-LK', ta: 'ta-LK', en: 'en-GB' }[lang]; u.rate = .95
      const v = speechSynthesis.getVoices().find(x => x.lang?.toLowerCase().startsWith(lang)); if (v) u.voice = v
      setTimeout(() => speechSynthesis.speak(u), 500)
    }
  }
  return { wake, say, stop }
}

export default function Drive({ meta, onBack }) {
  const { t, lang } = useT()
  const [on, setOn] = useState(false)
  const [source, setSource] = useState('camera')          // camera | file (a video used to test on a table)
  const [msg, setMsg] = useState('')                      // problem to show: dr_no_cam, dr_no_gps, dr_offline, ...
  const [gps, setGps] = useState('')                      // '' waiting | ok | off
  const [count, setCount] = useState(0)
  const [last, setLast] = useState(null)                  // {state, type, ref, at}
  const [warn, setWarn] = useState(null)                  // the full-screen picture: spoken first, seen in a glance, closes itself
  const [shown, setShown] = useState(0)                   // when it opened (or was said again)
  const [moving, setMoving] = useState(false)             // no buttons on a warning while the vehicle moves
  const [ahead, setAhead] = useState([])
  const video = useRef(), stream = useRef(null), pos = useRef(null), heading = useRef(null), said = useRef({}), sending = useRef(false), rest = useRef(0), testUrl = useRef(''), fix = useRef(null)
  const voice = useVoice(lang)
  const every = (meta?.drive?.every_s || 4) * 1000

  const seen = useCallback(list => {
    setAhead(list || [])
    for (const h of list || []) {
      const stage = h.metres <= NEAR ? 2 : h.metres <= FAR ? 1 : 0
      if (stage > (said.current[h.id] || 0)) { said.current[h.id] = stage; voice.say(h); setWarn(h); setShown(Date.now()); navigator.vibrate?.([300, 120, 300]); break }
    }
  }, [lang])
  useEffect(() => {                                       // the distance on an open warning keeps counting down
    if (warn) { const now = ahead.find(h => h.id === warn.id); if (now && now.metres !== warn.metres) setWarn(now) }
  }, [ahead])
  const quiet = () => { voice.stop(); setWarn(null) }
  useEffect(() => {
    if (!warn) return undefined
    const id = setTimeout(() => setWarn(null), GLANCE_MS), key = e => e.key === 'Escape' && quiet()
    window.addEventListener('keydown', key)
    return () => { clearTimeout(id); window.removeEventListener('keydown', key) }
  }, [warn?.id, shown])

  // Position: from the phone's GPS. In a video test the place is the phone's own place.
  useEffect(() => {
    if (!on) return undefined
    if (!navigator.geolocation) { setGps('off'); return undefined }
    const id = navigator.geolocation.watchPosition(p => {
      const here = { lat: p.coords.latitude, lng: p.coords.longitude }
      if (Number.isFinite(p.coords.heading) && p.coords.speed > 1.5) heading.current = p.coords.heading
      else if (pos.current && metres(pos.current, here) > 15) heading.current = bearing(pos.current, here)
      if (!pos.current || metres(pos.current, here) > 5) pos.current = here
      const s = fix.current && (p.timestamp - fix.current.at) / 1000        // some phones give no speed: then from the last two places
      const v = Number.isFinite(p.coords.speed) ? p.coords.speed : s > 0 ? metres(fix.current.here, here) / s : 0
      fix.current = { here, at: p.timestamp }
      if (v >= DRIVING) setMoving(true); else if (v < 1) setMoving(false)
      setGps('ok')
    }, () => { if (!pos.current) setGps('off') }, { enableHighAccuracy: true, maximumAge: 2000, timeout: 20000 })
    return () => navigator.geolocation.clearWatch(id)
  }, [on])

  // Keep the screen on while driving.
  useEffect(() => {
    if (!on) return undefined
    let lock = null
    const ask = () => navigator.wakeLock?.request('screen').then(l => { lock = l }).catch(() => {})
    const back = () => document.visibilityState === 'visible' && ask()
    ask(); document.addEventListener('visibilitychange', back)
    return () => { document.removeEventListener('visibilitychange', back); lock?.release().catch(() => {}) }
  }, [on])

  // Every few seconds: one small photo to the server. When the camera has nothing to show, only ask what is ahead.
  useEffect(() => {
    if (!on) return undefined
    const shot = () => new Promise(ok => {
      const v = video.current
      if (!v?.videoWidth || v.paused) return ok(null)
      const k = Math.min(1, 960 / Math.max(v.videoWidth, v.videoHeight)), c = document.createElement('canvas')
      c.width = Math.round(v.videoWidth * k); c.height = Math.round(v.videoHeight * k)
      c.getContext('2d').drawImage(v, 0, 0, c.width, c.height)
      c.toBlob(ok, 'image/jpeg', .75)
    })
    let asked = 0                                                         // an older answer must not replace a newer one
    const here = () => ({ lat: pos.current.lat, lng: pos.current.lng, lang, ...(heading.current !== null && { heading: heading.current }) })
    const lookAhead = () => { const n = ++asked; return get('/api/drive/ahead', here()).then(r => n === asked && seen(r.ahead)).catch(() => {}) }
    const tick = async () => {
      if (!pos.current || document.hidden) return
      if (sending.current || Date.now() < rest.current) return lookAhead()     // never two photos at once on a slow line, but warnings do not wait for the AI
      sending.current = true
      try {
        const photo = await shot(), at = here(), n = ++asked
        if (!photo) seen((await get('/api/drive/ahead', at)).ahead)
        else {
          const f = new FormData(); f.append('photo', photo, 'road.jpg'); Object.entries(at).forEach(([k, v]) => f.append(k, v)); f.append('test', source === 'file')
          const r = await postForm('/api/drive/look', f)
          setMsg({ ai_busy: 'dr_busy', ai_rest: 'dr_rest' }[r.state] || '')
          if (r.state === 'ai_rest') rest.current = Date.now() + 300000           // no photos for 5 minutes; warnings go on
          if (!r.state.startsWith('ai_')) setCount(n => n + 1)
          if (['reported', 'joined'].includes(r.state)) setLast({ ...r, at: Date.now() })
          if (n === asked) seen(r.ahead)
        }
      } catch (e) {
        setMsg(!e.status ? 'dr_offline' : e.status === 429 ? 'dr_limit_hit' : 'dr_busy')
        if (e.status) lookAhead()
      }
      sending.current = false
    }
    tick(); const id = setInterval(tick, every)
    return () => clearInterval(id)
  }, [on, lang, source, every])

  useEffect(() => () => { stream.current?.getTracks().forEach(x => x.stop()); if (testUrl.current) URL.revokeObjectURL(testUrl.current); voice.stop() }, [])
  const reset = () => { said.current = {}; pos.current = null; heading.current = null; setCount(0); setLast(null); setMsg(''); setGps(''); setWarn(null); setAhead([]) }
  const start = async () => {
    voice.wake(); reset()
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 } }, audio: false })
      setSource('camera'); setOn(true)
      setTimeout(() => { if (video.current) { video.current.srcObject = stream.current; video.current.play().catch(() => {}) } }, 0)
    } catch { setMsg('dr_no_cam') }
  }
  const test = file => {
    if (!file) return
    voice.wake(); reset(); setSource('file'); setOn(true)
    testUrl.current = URL.createObjectURL(file)
    setTimeout(() => { const v = video.current; if (v) { v.srcObject = null; v.src = testUrl.current; v.loop = true; v.play().catch(() => {}) } }, 0)
  }
  const stop = () => {
    stream.current?.getTracks().forEach(x => x.stop()); stream.current = null; voice.stop(); setOn(false); setWarn(null)
    if (testUrl.current) { URL.revokeObjectURL(testUrl.current); testUrl.current = '' }
  }
  const far = m => (m < 30 ? t('dr_here') : m >= 1000 ? t('dr_ahead_km').replace('{m}', (m / 1000).toFixed(1)) : t('dr_ahead_m').replace('{m}', m))

  if (!on) return (
    <div className="page screen">
      <PageHead title={t('dr_title')} sub={t('dr_lead')} onBack={onBack} back={t('web_back')} />
      <div className="page-body stack">
        <ol className="drive-steps">
          {[['camera', 'dr_s1'], ['voice', 'dr_s2'], ['car', 'dr_s3']].map(([i, k]) => <li key={k}><Ic n={i} size={26} /><span>{t(k)}</span></li>)}
        </ol>
        {msg && <p className="notice bad" role="alert"><Ic n="warn" /> {t(msg)}</p>}
        <button className="btn primary big giant" onClick={start}><Ic n="car" size={26} /> {t('dr_start')}</button>
        <p className="notice warn"><Ic n="warn" /> <span>{t('dr_limit')}</span></p>
        <p className="muted">{t('dr_privacy').replace('{s}', every / 1000)}</p>
        <label className="btn"><Ic n="demo" /> {t('dr_test_video')}<input type="file" accept="video/*" className="sr" onChange={e => { test(e.target.files?.[0]); e.target.value = '' }} /></label>
      </div>
    </div>)
  const fresh = last && Date.now() - last.at < 12000 && !(ahead[0]?.metres <= NEAR)       // a hazard close by comes before "reported"
  return (
    <div className="drive" role="application" aria-label={t('dr_title')}>
      {!warn && <h1 className="sr">{t('dr_title')}</h1>}
      <video ref={video} playsInline muted />
      <div className="drive-top">
        <span className={`drive-state${gps === 'ok' && !msg ? ' ok' : ''}`} role="status"><Ic n={msg || gps === 'off' ? 'warn' : gps === 'ok' ? 'eye' : 'wait'} size={24} />
          {msg ? t(msg) : gps === 'off' ? t('dr_no_gps') : gps === 'ok' ? t('dr_watching') : t('dr_wait_gps')}</span>
        {source === 'file' && <span className="drive-test"><Ic n="demo" /> {t('dr_test_on')}</span>}
      </div>
      {!warn && <div className="drive-sheet">
        {fresh ? <p className="drive-found" role="status"><Ic n="ok" size={28} /><span><b>{t(last.state === 'joined' ? 'dr_joined' : 'dr_reported').replace('{k}', last.type)}</b>{t('dr_reported_sub')}</span></p>
          : ahead[0] ? <p className={`drive-found lv-${LEVEL(ahead[0].blockage)}`}><Ic n={ICON(ahead[0].blockage)} size={28} /><span><b>{ahead[0].type}</b>{far(ahead[0].metres)}</span></p>
            : <p className="drive-count">{t('dr_photos').replace('{n}', count)}</p>}
        <button className="btn danger big giant" onClick={stop}><Ic n="stop" size={26} /> {t('dr_stop')}</button>
      </div>}
      {warn && (
        <div className={`drive-warn lv-${LEVEL(warn.blockage)}${moving ? ' moving' : ''}`} role="alert" onClick={quiet}>
          <Ic n={ICON(warn.blockage)} />
          <p className="dw-far">{far(warn.metres)}</p>
          <h1>{warn.what}</h1>
          {warn.test && <p className="drive-test"><Ic n="demo" /> {t('of_test_run')}</p>}
          {!moving && <><p className="dw-do">{warn.do}</p>
            <p className="dw-by"><Ic n="shieldok" /> {t('dr_confirmed').replace('{t}', when(warn.confirmed_at, lang))}</p>
            <div className="dw-acts"><button className="btn big" onClick={e => { e.stopPropagation(); voice.say(warn); setShown(Date.now()) }}><Ic n="voice" /> {t('dr_repeat')}</button></div></>}
          <i className="dw-time" key={shown} style={{ animationDuration: `${GLANCE_MS}ms` }} aria-hidden="true" />
        </div>)}
    </div>)
}
