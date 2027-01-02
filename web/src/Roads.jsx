import { Ic } from './icons'
import { useEffect, useMemo, useState } from 'react'
import { audioUrl, get, photoUrl, post } from './api'
import { SecureAudio, SecureImg } from './Secure'
import { Toast, when } from './common'
import { useT } from './i18n'
import { Checks } from './Queue'
import { SidePanel } from './ui'

const COLS = ['reported', 'verified', 'clearing', 'closed']
const BLK = ['completely_blocked', 'one_lane_blocked', 'passable_with_caution']
const blkLevel = b => (b === 'completely_blocked' ? 'red' : b === 'one_lane_blocked' ? 'amber' : 'yellow')

export const linkFor = ref => `${location.origin}${location.pathname}#${ref}`

export function CopyLink({ refId }) {
  const { t } = useT()
  const [done, setDone] = useState(false)
  if (!refId) return null
  const copy = async () => {
    try { await navigator.clipboard.writeText(linkFor(refId)) } catch { /* old browser: the hash still works */ }
    setDone(true); setTimeout(() => setDone(false), 1500)
  }
  return <button className="btn glass small-btn" onClick={copy} aria-label={t('web_copy_link')}><Ic n={done ? 'check' : 'link'} /> <span className="hide-sm">{done ? t('web_copied') : t('web_copy_link')}</span></button>
}

/* ---------- Road hazards board ---------- */
export function RoadBoard({ toast }) {
  const { t, lang } = useT()
  const [data, setData] = useState(null)
  const [q, setQ] = useState('')
  const [open, setOpen] = useState(null)     // hazard id
  const load = () => get('/api/officer/road_board', { lang }).then(setData).catch(() => setData(d => d || { cards: [] }))
  useEffect(() => { load(); const id = setInterval(() => !document.hidden && load(), 8000); return () => clearInterval(id) }, [lang])
  const cards = useMemo(() => (data?.cards || []).filter(c => !q || `${c.ref} ${c.title} ${c.place}`.toLowerCase().includes(q.toLowerCase())), [data, q])
  if (!data) return <p className="muted">{t('web_loading')}</p>
  // Show the change at once; the server confirms in the background.
  const moved = (id, col) => setData(d => ({ ...d, cards: d.cards.map(c => (c.id === id ? { ...c, col } : c)) }))
  return (
    <div className="board-wrap">
      <div className="board-tools">
        <input className="input" value={q} onChange={e => setQ(e.target.value)} placeholder={`${t('board_search')}`} aria-label={t('board_search')} />
      </div>
      <p className="small muted" style={{ margin: '.2rem 0 .7rem' }}>{t('rb_hint')}</p>
      <div className="kanban">
        {COLS.map(col => {
          const list = cards.filter(c => c.col === col)
          return (
            <section key={col} className="kcol">
              <header><span>{t(`rb_${col}`)}</span><span className="count">{list.length}</span></header>
              <div className="kcards">
                {!list.length && <div className="kempty">{t('board_empty')}</div>}
                {list.map(c => <RoadCard key={c.id} c={c} onOpen={() => setOpen(c.id)} />)}
              </div>
            </section>)
        })}
      </div>
      {open && <HazardPanel id={open} card={data.cards.find(c => c.id === open)} onClose={() => setOpen(null)} onChanged={load} onMoved={moved} toast={toast} />}
    </div>
  )
}

function RoadCard({ c, onOpen }) {
  const { t, lang } = useT()
  const lv = c.col === 'closed' ? 'green' : blkLevel(c.blockage)
  return (
    <button className={`kcard lv-${lv}`} onClick={onOpen}>
      <div className="kc-top"><span className="kc-ref">{c.ref}</span><span className={`kc-lv lv-${lv}`}>{c.col === 'closed' ? c.status_text : c.blockage_text}</span></div>
      <div className="kc-title"><Ic n="road" /> {c.title}</div>
      {c.manual_needed && c.col === 'reported' && <div className="kc-manual"><Ic n="warn" /> {t('as_ver_PENDING_MANUAL_REVIEW')}</div>}
      <div className="kc-meta"><Ic n="pin" /> {c.place}</div>
      <div className="kc-foot">
        <span><Ic n="clock" /> {when(c.at, lang)}</span>
        {c.has_photo && <span><Ic n="camera" /></span>}
        {c.from_news && <span><Ic n="news" /> {t('rb_from_news')}</span>}
        {c.said && <span><Ic n="person" /> {t('web_resident_said')}</span>}
      </div>
    </button>)
}

export function HazardPanel({ id, card, onClose, onChanged, onMoved, toast }) {
  const { t, lang } = useT()
  const [h, setH] = useState(null)
  const [blk, setBlk] = useState('')
  const [text, setText] = useState('')
  const [team, setTeam] = useState('')
  const [err, setErr] = useState('')
  const load = () => get(`/api/officer/hazard/${id}`, { lang }).then(x => { setH(x); setBlk(b => b || x.blockage || 'completely_blocked') }).catch(() => setH(h0 => h0 || { error: true }))
  useEffect(() => { load() }, [id, lang])
  const act = async (action, body, col, status) => {
    setErr('')
    const before = h.col
    onMoved?.(id, col)
    setH(x => ({ ...x, col, status, status_text: t(`hz_${status}`) }))
    setText('')
    toast?.(t(`hz_${status}`))
    try { await post(`/api/officer/hazards/${id}/${action}`, body) } catch (e) { onMoved?.(id, before); setErr(t(e.code) !== e.code ? t(e.code) : t('web_offline')) }
    load(); onChanged?.()
  }
  const c = h && !h.error ? h : card
  return (
    <SidePanel onClose={onClose} label={c?.ref}>{shut => <>
        <header className="side-head">
          <div className="grow"><div className="small muted">{c?.ref}, {c?.status_text}</div>
            <h2><Ic n="road" /> {c?.title || '…'}</h2></div>
          <CopyLink refId={c?.ref} />
          <button className="btn glass icon-btn" onClick={shut} aria-label={t('web_close')}><Ic n="close" /></button>
        </header>
        {!h ? <p className="muted" style={{ padding: '1rem' }}>{t('web_loading')}</p> : h.error ? <p style={{ padding: '1rem' }}>{t('web_offline')}</p> : (
          <div className="side-body">
            <div className="row" style={{ gap: '.4rem' }}>
              <span className={`kc-lv lv-${blkLevel(h.blockage)}`}>{h.blockage_text}</span>
              <span className="badge">{h.status_text}</span>
              {h.from_news && <span className="badge"><Ic n="news" /> {t('rb_from_news')}</span>}
            </div>
            <p className="muted" style={{ margin: '.5rem 0' }}><Ic n="pin" /> {h.place}<br /><Ic n="clock" /> {when(h.created, lang)}</p>
            {h.maps && <a className="btn" href={h.maps} target="_blank" rel="noreferrer"><Ic n="map" /> {t('open_maps')}</a>}
            {h.has_photo && <figure className="hz-photo"><SecureImg src={photoUrl('hazard', h.id)} alt={t('rb_photo')} /><figcaption>{t('rb_photo')}</figcaption></figure>}
            {(h.said_type || h.said_blockage) && <p><Ic n="person" /> <b>{t('web_resident_said')}:</b> {[h.said_type, h.said_blockage].filter(Boolean).join(', ')}</p>}
            {h.ai_off && <div className="manual-box"><b><Ic n="warn" /> {t('as_status_text')}</b><p>{t('ai_off')}</p></div>}
            {h.ai_pending && <p className="small muted"><Ic n="wait" /> {t('as_src_PENDING')}</p>}
            {h.has_audio && <SecureAudio src={audioUrl('hazard', h.id)} transcript={h.voice_text} />}
            {!h.has_audio && h.voice_text && <p className="small"><Ic n="mic" /> {t('as_voice')}: “{h.voice_text}”</p>}
            {!h.from_news && <Checks c={h.checks} />}
            {h.note && <p><Ic n="note" /> {h.note}</p>}
            {h.source_url && <p><a href={h.source_url} target="_blank" rel="noreferrer">{t('roads_source')} <Ic n="out" /></a></p>}
            {h.gn_note && <p><Ic n="ok" /> {h.gn_note}</p>}
            {h.dismiss_reason && <p><Ic n="close" /> <b>{t('rb_reason')}:</b> {h.dismiss_reason}</p>}

            {h.status === 'reported' && <>
              <h3 className="side-h">{t('rb_decide')}</h3>
              <div className="move-box">
                <label className="field"><span><Ic n="road" /></span>
                  <select className="input" value={blk} onChange={e => setBlk(e.target.value)}>
                    {BLK.map(b => <option key={b} value={b}>{t(`blk_${b}`)}</option>)}
                  </select></label>
                <button className="btn primary" onClick={() => act('verify', { blockage: blk }, 'verified', 'verified')}>{t('verify_hazard')}</button>
                <textarea className="input" value={text} onChange={e => setText(e.target.value)} placeholder={t('rb_reason_ph')} aria-label={t('dismiss_reason')} />
                <button className="btn" disabled={!text.trim()} onClick={() => act('dismiss', { reason: text }, 'closed', 'dismissed')}>{t('dismiss_alert')}</button>
              </div></>}
            {['verified', 'clearing'].includes(h.status) && <>
              <h3 className="side-h">{t('rb_decide')}</h3>
              <div className="move-box">
                {h.status === 'verified' && <>
                  <label className="field"><span>{t('of_team')}</span><input className="input" value={team} onChange={e => setTeam(e.target.value)} placeholder={t('of_team_ph')} /></label>
                  <button className="btn" disabled={!team.trim()} onClick={() => act('clearing', { team }, 'clearing', 'clearing')}><Ic n="car" /> {t('rb_start_clearing')}</button></>}
                <textarea className="input" value={text} onChange={e => setText(e.target.value)} placeholder={t('rb_cleared_ph')} aria-label={t('clear_note')} />
                <button className="btn primary" onClick={() => act('cleared', { note: text }, 'closed', 'cleared')}>{t('mark_cleared')}</button>
              </div></>}
            {err && <div className="notice bad small" style={{ marginTop: '.6rem' }}>{err}</div>}

            <h3 className="side-h"><Ic n="clock" /> {t('board_history')}</h3>
            <ol className="hist">
              {(h.history || []).map((x, i) => <li key={i}><span className="tl-at">{when(x.at, lang)}</span> <b>{t(`hz_${x.status}`)}</b>{x.status === 'clearing' && h.team ? ` (${h.team})` : ''}, {x.by === 'resident' ? t('web_resident') : x.by}
                {x.gn_note ? ` — ${x.gn_note}` : x.dismiss_reason ? ` — ${x.dismiss_reason}` : ''}</li>)}
            </ol>
          </div>)}
      </>}</SidePanel>
  )
}

/* ---------- Go to ID (top of the GN pages) ---------- */
export function GotoId({ onOpen }) {
  const { t, lang } = useT()
  const [q, setQ] = useState('')
  const [hits, setHits] = useState(null)
  const [busy, setBusy] = useState(false)
  const go = async e => {
    e?.preventDefault()
    if (q.replace(/[^a-z0-9]/gi, '').length < 3) return
    setBusy(true)
    try {
      const r = await get('/api/officer/find', { q, lang })
      if (r.length === 1) { onOpen(r[0]); setHits(null); setQ('') } else setHits(r)
    } catch { setHits([]) }
    setBusy(false)
  }
  return (
    <form className="goto" onSubmit={go} role="search">
      <input className="input" value={q} onChange={e => { setQ(e.target.value); setHits(null) }} placeholder={`# ${t('goto_ph')}`}
        aria-label={t('goto_id')} title={t('goto_hint')} />
      <button className="btn glass" disabled={busy} aria-label={t('goto_id')}><span className="only-sm"><Ic n="search" /></span><span className="hide-md">{t('goto_id')}</span></button>
      {hits && <div className="goto-hits">
        {!hits.length ? <p className="small" style={{ margin: '.4rem .6rem' }}>{t('goto_none')}</p>
          : hits.map(x => <button type="button" key={x.id} onClick={() => { onOpen(x); setHits(null); setQ('') }}>
            <b>{x.ref}</b> {x.kind === 'hazard' ? <Ic n="road" /> : ''} {x.title}<span className="small muted"> · {x.place}</span></button>)}
      </div>}
    </form>
  )
}

/* Opens #GC-XXXXXX links (from a copied link or a typed address). */
export function useHashOpen(onOpen) {
  const { lang } = useT()
  useEffect(() => {
    const check = () => {
      const m = decodeURIComponent(location.hash || '').match(/^#(GC-?[A-Z0-9]{3,})$/i)
      if (!m) return
      get('/api/officer/find', { q: m[1], lang }).then(r => { if (r[0]) onOpen(r[0]) }).catch(() => {})
    }
    check()
    window.addEventListener('hashchange', check)
    return () => window.removeEventListener('hashchange', check)
  }, [])
}
