import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { net } from './api'

/* Is the phone connected? back goes up each time the connection returns: put it in a list of things to watch to load again. */
export function useNet() {
  const [s, setS] = useState({ ...net })
  useEffect(() => {
    const on = () => setS({ ...net })
    on()
    window.addEventListener('geocrack-net', on)
    return () => window.removeEventListener('geocrack-net', on)
  }, [])
  return s
}

export const calm = () => !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

/* ---------- Terrain: a satellite ground-movement map (InSAR) ----------
   Real landslide teams read slopes from radar "fringes": each colour band is a small change in ground
   height. This draws that picture live, with a crack where one side has slipped, and the ground lifts
   a little under the pointer.
   mode "fringe": full colour, for the start screens.  mode "lines": contour lines in one colour, for
   cards inside the app; that one is drawn once and then costs nothing. */
const VERT = `#version 300 es
in vec2 p; void main(){ gl_Position=vec4(p,0.,1.); }`
const FRAG = `#version 300 es
precision highp float;
uniform vec2 R; uniform float T,O,CX,TY,A,M,DEN; uniform vec2 P; uniform vec3 TINT;
out vec4 o;
float h2(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float n(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*f*(f*(f*6.-15.)+10.);
  return mix(mix(h2(i),h2(i+vec2(1,0)),f.x),mix(h2(i+vec2(0,1)),h2(i+vec2(1,1)),f.x),f.y); }
float fbm(vec2 p){ float s=0.,a=.55; for(int i=0;i<5;i++){ s+=a*n(p); p=mat2(1.6,1.2,-1.2,1.6)*p; a*=.45; } return s; }
float jag(float y){ return (n(vec2(y*4.,3.))-.5)*.16+(n(vec2(y*17.,9.))-.5)*.05+(n(vec2(y*60.,1.))-.5)*.012; }
vec3 pal(float t){ t=fract(t)*5.;
  vec3 a=vec3(.60,.82,.83),b=vec3(.78,.91,.90),c=vec3(.96,.98,.95),d=vec3(.99,.86,.72),e=vec3(.90,.76,.83);      // the radar colours as pale ink on paper
  float f=smoothstep(0.,1.,fract(t));
  if(t<1.) return mix(a,b,f); if(t<2.) return mix(b,c,f); if(t<3.) return mix(c,d,f); if(t<4.) return mix(d,e,f); return mix(e,a,f); }
void main(){
  vec2 uv=gl_FragCoord.xy/R; float asp=R.x/R.y;
  float cx=CX+jag(uv.y)-jag(TY); float d=uv.x-cx; float side=step(0.,d);
  vec2 q=vec2(uv.x*asp,uv.y); q.y+=side*O*.09;
  vec2 w=q*1.15+vec2(T*.012,T*.006);
  float h=fbm(w+.55*vec2(n(w*1.3+4.),n(w*1.3+9.)));
  vec2 pd=(uv-P)*vec2(asp,1.); h+=A*.10*exp(-dot(pd,pd)*14.);
  float ph=h*DEN+side*O*.45+T*.015;
  float f=fract(ph), wd=fwidth(ph);
  float near=min(f,1.-f);
  if(M<.5){
    vec3 c=pal(ph);
    // light from the north-west, so the hills stand up
    float e=.012; vec2 g=vec2(fbm(w+.55*vec2(n(w*1.3+4.),n(w*1.3+9.))+vec2(e,0.)),fbm(w+.55*vec2(n(w*1.3+4.),n(w*1.3+9.))+vec2(0.,e)))-(h-A*.10*exp(-dot(pd,pd)*14.));
    c*=clamp(1.+dot(g,vec2(1.,-1.))*4.,.86,1.10);
    float k=ph*5., kw=fwidth(k), kn=min(fract(k),1.-fract(k));      // contour lines, five to a colour band
    float bold=step(near*5.,.5);
    c=mix(c,vec3(.04,.36,.38),smoothstep(kw*mix(1.,1.7,bold),0.,kn)*mix(.22,.46,bold));
    float sh=smoothstep(.10,0.,d)*side; c*=1.-.16*sh*O;
    float gap=O*(.0035+.010*n(vec2(uv.y*9.,2.)));
    c=mix(c,vec3(.04,.36,.38),smoothstep(gap+.002,gap,abs(d))*O);
    c=mix(vec3(1.),c,mix(.35,1.,smoothstep(.0,.8,uv.y)));      // paler at the bottom, where the name is
    c+= (h2(gl_FragCoord.xy)-.5)*.02;
    o=vec4(c,1.);
  } else {
    float major=step(abs(mod(floor(ph+.5),4.)),.5);
    float l=smoothstep(wd*mix(1.1,1.7,major),0.,near)*mix(.42,.95,major);
    float gap=O*(.003+.006*n(vec2(uv.y*9.,2.)));
    l*=smoothstep(gap,gap+.004,abs(d));
    o=vec4(TINT*l,l);
  }
}`

const hex = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255)

export function Terrain({ mode = 'fringe', tint = '#7FB7B4', split = .52, splitY = .5, open = 1, density = 9, className = '' }) {
  const box = useRef()
  const live = useRef({})
  live.current = { split, splitY, open, tint, density }
  const redraw = useRef(null)
  useEffect(() => {
    const cv = document.createElement('canvas')
    const gl = cv.getContext('webgl2', { alpha: true, antialias: false, premultipliedAlpha: true, preserveDrawingBuffer: true, powerPreference: 'low-power' })
    if (!gl) return undefined                       // old phone: the CSS gradient under the canvas stays
    const sh = (t, s) => { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); gl.attachShader(pr, x) }
    const pr = gl.createProgram(); sh(gl.VERTEX_SHADER, VERT); sh(gl.FRAGMENT_SHADER, FRAG); gl.linkProgram(pr)
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return undefined
    gl.useProgram(pr)
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer())
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
    const loc = gl.getAttribLocation(pr, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0)
    const U = Object.fromEntries(['R', 'T', 'O', 'CX', 'TY', 'A', 'M', 'DEN', 'P', 'TINT'].map(k => [k, gl.getUniformLocation(pr, k)]))
    const el = box.current
    el.appendChild(cv)
    const still = mode === 'lines' || calm()
    const t0 = performance.now()
    let raf = 0, last = 0, amp = 0, want = 0, p = [.5, .5], seen = true
    const draw = now => {
      const v = live.current, t = still ? 8 : 8 + (now - t0) / 1000
      amp += (want - amp) * .08
      gl.viewport(0, 0, cv.width, cv.height)
      gl.uniform2f(U.R, cv.width, cv.height); gl.uniform1f(U.T, t)
      gl.uniform1f(U.O, v.open * (still ? 1 : Math.min(1, Math.max(0, 1 - Math.pow(1 - Math.min(1, (now - t0 - 350) / 1100), 3)))))
      gl.uniform1f(U.CX, v.split); gl.uniform1f(U.TY, v.splitY); gl.uniform1f(U.A, amp); gl.uniform1f(U.M, mode === 'lines' ? 1 : 0)
      gl.uniform1f(U.DEN, v.density); gl.uniform2f(U.P, p[0], p[1]); gl.uniform3fv(U.TINT, hex(v.tint))
      gl.drawArrays(gl.TRIANGLES, 0, 3)
    }
    const loop = now => {                            // about 30 frames a second, and none when off screen
      raf = requestAnimationFrame(loop)
      if (!seen || document.hidden || now - last < 31) return
      last = now; draw(now)
    }
    const size = () => {
      const r = el.getBoundingClientRect(), k = Math.min(window.devicePixelRatio || 1, mode === 'lines' ? 2 : 1.25)
      cv.width = Math.max(2, r.width * k); cv.height = Math.max(2, r.height * k)
      draw(performance.now())
    }
    redraw.current = () => still && draw(performance.now())
    const ro = new ResizeObserver(size); ro.observe(el)
    const io = new IntersectionObserver(e => { seen = e[0].isIntersecting }); io.observe(el)
    const move = e => { const r = el.getBoundingClientRect(); p = [(e.clientX - r.left) / r.width, 1 - (e.clientY - r.top) / r.height]; want = p[0] >= 0 && p[0] <= 1 && p[1] >= 0 && p[1] <= 1 ? 1 : 0 }
    if (!still) { window.addEventListener('pointermove', move, { passive: true }); raf = requestAnimationFrame(loop) }
    return () => { cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); window.removeEventListener('pointermove', move); cv.remove(); redraw.current = null }
  }, [mode])
  useEffect(() => { redraw.current?.() }, [tint, split, splitY, open, density])
  return <div ref={box} className={`terrain terrain-${mode} ${className}`} aria-hidden="true" />
}

/* Soft light that follows the pointer over any element with the class "spot" (one listener for all). */
export function useSpotlight() {
  useEffect(() => {
    if (!window.matchMedia?.('(hover: hover)').matches) return undefined
    const move = e => {
      const el = e.target.closest?.('.spot')
      if (!el) return
      const r = el.getBoundingClientRect()
      el.style.setProperty('--mx', `${e.clientX - r.left}px`); el.style.setProperty('--my', `${e.clientY - r.top}px`)
    }
    window.addEventListener('pointermove', move, { passive: true })
    return () => window.removeEventListener('pointermove', move)
  }, [])
}

/* The phone's Back button should go back one screen, not leave the app. Each screen is one step in the
   browser history; `top` is the first one, and going there unwinds the steps instead of adding another. */
if (history.state?.panel) history.replaceState({ ...history.state, panel: undefined }, '')      // refreshed with a panel open: it is closed now
export function useScreenHistory(key, top) {
  const [now, setNow] = useState(() => history.state?.[key] || top)
  useEffect(() => {
    const pop = e => {
      const next = e.state?.[key] || top
      setNow(old => { if (old !== next) window.scrollTo(0, 0); return next })
    }
    window.addEventListener('popstate', pop)
    return () => window.removeEventListener('popstate', pop)
  }, [key, top])
  const go = next => {
    const depth = history.state?.depth || 0
    if (next === now) { window.scrollTo(0, 0); return }
    if (next === top && depth > 0) { history.go(-depth); return }
    history.pushState({ [key]: next, depth: depth + 1 }, '')
    setNow(next); window.scrollTo(0, 0)
  }
  return [now, go]
}

export function useEscape(fn) {
  const last = useRef(fn)
  last.current = fn
  useEffect(() => {
    const k = e => e.key === 'Escape' && last.current?.()
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [])
}

/* Highlight that slides from the old tab to the new one. */
export function Pill({ id }) {
  return <motion.span layoutId={id} className="pill" transition={{ type: 'spring', stiffness: 480, damping: 38 }} />
}

/* Side panel on the right (a sheet from the bottom on phones). Escape closes it. */
export function SidePanel({ onClose, label, children }) {
  const [open, setOpen] = useState(true)
  const ref = useRef()
  // Back on a phone closes the panel; closing it another way takes that step out of the history again.
  const shut = () => (history.state?.panel ? history.back() : setOpen(false))
  useEffect(() => {
    if (!history.state?.panel) history.pushState({ ...history.state, panel: true }, '')
    const pop = () => { if (!history.state?.panel) setOpen(false) }
    window.addEventListener('popstate', pop)
    const before = document.activeElement
    ref.current?.focus()
    const k = e => {
      if (e.key === 'Escape') return shut()
      if (e.key !== 'Tab' || !ref.current?.contains(document.activeElement)) return       // Tab stays inside the open panel
      const f = [...ref.current.querySelectorAll('a[href],button,input,select,textarea,summary')].filter(x => !x.disabled && x.offsetParent)
      const first = f[0], last = f[f.length - 1], at = document.activeElement
      if (e.shiftKey ? at === first || at === ref.current : at === last) { e.preventDefault(); (e.shiftKey ? last : first)?.focus() }
    }
    window.addEventListener('keydown', k)
    document.body.style.overflow = 'hidden'
    return () => { window.removeEventListener('popstate', pop); window.removeEventListener('keydown', k); document.body.style.overflow = ''; before?.focus?.() }
  }, [])
  const phone = window.innerWidth < 700
  const off = phone ? { y: '100%' } : { x: '100%' }
  return createPortal(
    <AnimatePresence onExitComplete={onClose}>
      {open && (
        <motion.div className="side-wrap" onClick={shut} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: .2 }}>
          <motion.aside ref={ref} tabIndex={-1} className="side" onClick={e => e.stopPropagation()} role="dialog" aria-modal="true" aria-label={label}
            initial={off} animate={{ x: 0, y: 0 }} exit={off} transition={{ type: 'spring', stiffness: 380, damping: 40 }}>
            {children(shut)}
          </motion.aside>
        </motion.div>)}
    </AnimatePresence>, document.body)
}
