import { Ic } from './icons'
import 'leaflet/dist/leaflet.css'
import { useEffect, useMemo, useState } from 'react'
import { CircleMarker, MapContainer, TileLayer, useMapEvents } from 'react-leaflet'
import { audioUrl, get, photoUrl, post } from './api'
import { SecureAudio, SecureImg } from './Secure'
import { Checked, Dot, RainBar, Toast } from './common'
import { useT } from './i18n'
import { Pill, SidePanel } from './ui'
import { GnPicker } from './Start'
import { CopyLink } from './Roads'

const fill = (text, v) => text.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '')
const STAGES = ['new', 'verification', 'action', 'monitoring', 'resolved']
const KIND_ICON = { report: <Ic n="slope" />, sos: <Ic n="sos" />, assist: <Ic n="assist" /> }
const ACT = a => (a.startsWith('moved:') ? 'act_moved' : `act_${a}`)
const next = s => STAGES[STAGES.indexOf(s) + 1]

/* ---------- Incident Response Board (Kanban) ---------- */
export function Board({ toast, onNotice }) {
  const { t, lang } = useT()
  const [data, setData] = useState(null)
  const [q, setQ] = useState('')
  const [level, setLevel] = useState('')
  const [kind, setKind] = useState('')
  const [district, setDistrict] = useState('')
  const [manual, setManual] = useState(false)
  const [view, setView] = useState('kanban')
  const [open, setOpen] = useState(null)          // {id, moveTo?}
  const [drag, setDrag] = useState(null)
  const [warn, setWarn] = useState('')
  const [group, setGroup] = useState('')
  const [enter, setEnter] = useState(false)
  const load = () => get('/api/officer/board', { lang }).then(setData).catch(() => setData(d => d || { cards: [] }))
  useEffect(() => { load(); const id = setInterval(load, 30000); return () => clearInterval(id) }, [lang])
  const cards = useMemo(() => (data?.cards || []).filter(c =>
    (!q || `${c.ref} ${c.place} ${c.title} ${c.gn}`.toLowerCase().includes(q.toLowerCase())) &&
    (!level || c.level === level) && (!kind || c.kind === kind) && (!district || c.district === district) && (!manual || c.manual_needed)
    && (!group || c.group_id === group)), [data, q, level, kind, district, manual, group])
  const districts = [...new Set((data?.cards || []).map(c => c.district).filter(Boolean))].sort()
  if (!data) return <p className="muted">{t('web_loading')}</p>
  const drop = (stage, id) => {
    const c = data.cards.find(x => x.id === id)
    if (!c || c.stage === stage) return
    if (stage !== 'resolved' && stage !== next(c.stage)) { setWarn(t('board_bad_move')); return }
    setOpen({ id, moveTo: stage })
  }
  return (
    <div className="board-wrap">
      <div className="board-tools">
        <input className="input" value={q} onChange={e => setQ(e.target.value)} placeholder={`${t('board_search')}`} aria-label={t('board_search')} />
        <select className="input" value={level} onChange={e => setLevel(e.target.value)} aria-label={t('board_all_levels')}>
          <option value="">{t('board_all_levels')}</option>{['red', 'amber', 'yellow', 'green'].map(l => <option key={l} value={l}>{t(`level_${l}`)}</option>)}
        </select>
        <select className="input" value={kind} onChange={e => setKind(e.target.value)} aria-label={t('board_all_types')}>
          <option value="">{t('board_all_types')}</option>{['report', 'sos', 'assist'].map(k => <option key={k} value={k}>{t({ report: 'cat_crack', sos: 'cat_sos', assist: 'cat_assist' }[k])}</option>)}
        </select>
        {districts.length > 1 && <select className="input" value={district} onChange={e => setDistrict(e.target.value)} aria-label={t('area_district')}>
          <option value="">{t('area_district')}</option>{districts.map(d => <option key={d}>{d}</option>)}</select>}
        <button className={`chip-toggle${manual ? ' on' : ''}`} aria-pressed={manual} onClick={() => setManual(m => !m)}>
          <Ic n="warn" /> {t('as_filter_manual')} ({(data?.cards || []).filter(c => c.manual_needed).length})</button>
        <button className="btn small enter-btn" onClick={() => setEnter(true)}><Ic n="callin" /> {t('enter_btn')}</button>
        <div className="seg small-seg" role="group">
          <button aria-pressed={view === 'kanban'} onClick={() => setView('kanban')}>{view === 'kanban' && <Pill id="bview" />}<Ic n="board" /> {t('board_view_kanban')}</button>
          <button aria-pressed={view === 'list'} onClick={() => setView('list')}>{view === 'list' && <Pill id="bview" />}<Ic n="list" /> {t('board_view_list')}</button>
        </div>
      </div>
      {(data.tremors || []).map(g => (
        <div key={g.ids[0]} className="tremor-banner" role="status">
          <span className="ico" aria-hidden="true"><Ic n="tremor" /></span>
          <div className="grow"><h4 aria-level="2">{fill(t('tg_banner'), { n: g.count, gn: g.gn || g.ds })} · {g.at_text}</h4>
            <div className="small">{fill(t('tg_detail'), { s: g.strong, d: g.damage })}</div>
            <div className="small muted" style={{ marginTop: '.3rem' }}>{t('tg_hint')}</div></div>
          {onNotice && <button className="btn small" onClick={onNotice}><Ic n="notice" /> {t('tg_notice_btn')}</button>}
        </div>))}
      {(data.groups || []).map(g => (
        <div key={g.id} className={`group-banner lv-${g.worst}`} role="status">
          <span className="ico" aria-hidden="true"><Ic n="people" /></span>
          <div className="grow"><h4 aria-level="2">{fill(t('grp_banner'), { n: g.count, gn: g.place || g.gn })} · {g.at_text}</h4>
            <div className="small">{fill(t('grp_detail'), { p: g.people, ph: g.photos })} · {t('grp_worst')}: {t(`level_${g.worst}`).split(' - ')[0]}</div>
            <div className="small muted" style={{ marginTop: '.3rem' }}>{t('grp_hint')}</div></div>
          <button className="btn small" aria-pressed={group === g.id} onClick={() => setGroup(group === g.id ? '' : g.id)}>
            <Ic n={group === g.id ? 'close' : 'list'} /> {group === g.id ? t('grp_show_all') : t('grp_show')}</button>
        </div>))}
      <p className="small muted" style={{ margin: '.2rem 0 .7rem' }}>{t('board_drag_hint')}</p>
      {view === 'kanban' ? (
        <div className="kanban">
          {STAGES.map(st => {
            const col = cards.filter(c => c.stage === st)
            return (
              <section key={st} className={`kcol${drag ? ' droppable' : ''}`} onDragOver={e => e.preventDefault()}
                onDrop={e => { e.preventDefault(); drop(st, e.dataTransfer.getData('text/plain')); setDrag(null) }}>
                <header><span>{t(`st_${st}`)}</span><span className="count">{col.length}</span></header>
                <div className="kcards">
                  {!col.length && <div className="kempty">{t('board_empty')}</div>}
                  {col.map(c => <Card key={c.id} c={c} onOpen={() => setOpen({ id: c.id })}
                    onDrag={() => setDrag(c.id)} onDragEnd={() => setDrag(null)} />)}
                </div>
              </section>)
          })}
        </div>
      ) : (
        <table className="table"><tbody>
          {cards.map(c => <tr key={c.id} className={`lv-${c.level}`} onClick={() => setOpen({ id: c.id })} style={{ cursor: 'pointer' }}>
            <td><b>{c.ref}</b> · {KIND_ICON[c.kind]} {c.title}<div className="small muted">{c.place} · {c.at}</div></td>
            <td>{t(`st_${c.stage}`)}</td><td>{c.assigned || '–'}</td></tr>)}
        </tbody></table>
      )}
      {open && <IncidentPanel id={open.id} moveTo={open.moveTo} card={data.cards.find(c => c.id === open.id)} onClose={() => setOpen(null)}
        onChanged={() => { load() }} toast={toast}
        onMoved={(id, to) => setData(d => ({ ...d, cards: d.cards.map(c => (c.id === id ? { ...c, stage: to } : c)) }))} />}
      {enter && <EnterReport onClose={() => setEnter(false)} cards={data.cards} toast={toast} onDone={() => { setEnter(false); load() }} />}
      <Toast text={warn} onDone={() => setWarn('')} />
    </div>
  )
}

/* Small signs on a card: how many people report the same thing, and anything the GN may want to check. */
function TrustChips({ c }) {
  const { t } = useT()
  const tr = c.trust || {}
  const chips = []
  if (c.group_size > 1) chips.push(['people', fill(t('grp_n_of'), { n: c.group_size }), 'ok'])
  if (tr.entered_by) chips.push(['callin', t('ts_entered_short'), ''])
  else if (tr.anonymous) chips.push(['anon', t('ts_no_account'), ''])
  if (tr.same_photo_as) chips.push(['sameimg', fill(t('ts_same_photo'), { ref: tr.same_photo_as }), 'bad'])
  if (tr.web_found) chips.push(['web', t('ts_web'), 'bad'])
  if (tr.maybe_automated) chips.push(['bot', t('ts_bot'), 'bad'])
  if (tr.earlier_dismissed > 0) chips.push(['warn', fill(t('ts_dismissed_short'), { n: tr.earlier_dismissed }), 'bad'])
  if (!chips.length) return null
  return <div className="trust-chips">{chips.map(([i, text, tone]) => <span key={text} className={`tchip ${tone}`}><Ic n={i} /> {text}</span>)}</div>
}

/* In the incident panel: who sent it and what we know about the photo. Signals only: the GN decides. */
function TrustBox({ d }) {
  const { t } = useT()
  const tr = d.trust || {}
  const rows = []
  if (tr.entered_by) rows.push(['callin', fill(t('ts_entered'), { name: tr.entered_by }) + (tr.caller ? ` · ${tr.caller}` : '')])
  else rows.push(tr.anonymous ? ['anon', t('ts_no_account_long')] : ['person', t('ts_account')])
  if (d.group_size > 1) rows.push(['people', fill(t('ts_corrob'), { n: d.corroborated_by || 0, total: d.group_size })])
  if (tr.same_photo_as) rows.push(['sameimg', fill(t('ts_same_photo_long'), { ref: tr.same_photo_as })])
  if (tr.web_found) rows.push(['web', fill(t('ts_web_long'), { n: tr.web_full + tr.web_partial })])
  else if (tr.web_checked) rows.push(['web', t('ts_web_clear')])
  if (tr.maybe_automated) rows.push(['bot', fill(t('ts_bot_long'), { s: tr.recaptcha_score })])
  if (tr.earlier > 0) rows.push(['clock', fill(t('ts_history'), { n: tr.earlier, d: tr.earlier_dismissed })])
  return (
    <div className="trust-box">
      <h3 className="side-h"><Ic n="shieldok" /> {t('ts_title')}</h3>
      <ul>{rows.map(([i, text]) => <li key={text}><Ic n={i} /> {text}</li>)}</ul>
      {tr.web_pages?.length > 0 && <div className="small">{tr.web_pages.map(u => <div key={u}><a href={u} target="_blank" rel="noreferrer">{u.replace(/^https?:\/\//, '').slice(0, 60)} <Ic n="out" /></a></div>)}</div>}
      {tr.contact_phone && <a className="btn small" href={`tel:${tr.contact_phone}`}><Ic n="phone" /> {t('ts_call_back')} {tr.contact_phone}</a>}
      <p className="small muted">{t('ts_note')}</p>
    </div>)
}

/* A report from a phone call: for people without a smartphone or internet. */
const ENTER_TYPES = ['emergency', 'sign_seen', 'missing', 'medical', 'transport', 'food_water', 'shelter', 'other']
function EnterReport({ onClose, onDone, cards, toast }) {
  const { t } = useT()
  const [f, setF] = useState({ type: 'sign_seen', note: '', caller_name: '', caller_phone: '', address: '', people: 1 })
  const [pt, setPt] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const centre = cards.find(c => c.lat != null) || { lat: 7.0, lng: 80.7 }
  const save = async () => {
    setBusy(true); setErr('')
    try { const r = await post('/api/officer/enter_report', { ...f, lat: pt[0], lng: pt[1] }); toast?.(fill(t('enter_done'), { ref: r.ref })); onDone() }
    catch (e) { setErr(e.code === 'not_your_area' ? t('enter_not_area') : t('web_offline')) }
    setBusy(false)
  }
  return (
    <SidePanel onClose={onClose} label={t('enter_title')}>{shut => <>
      <header className="side-head"><div className="grow"><h2><Ic n="callin" /> {t('enter_title')}</h2>
        <div className="small" style={{ opacity: .8 }}>{t('enter_sub')}</div></div>
        <button className="btn glass icon-btn" onClick={shut} aria-label={t('web_close')}><Ic n="close" /></button></header>
      <div className="side-body">
        <label className="field"><span>{t('enter_type')}</span>
          <select className="input" value={f.type} onChange={e => setF({ ...f, type: e.target.value })}>
            {ENTER_TYPES.map(k => <option key={k} value={k}>{t(`as_${k}`)}</option>)}</select></label>
        <label className="field"><span>{t('enter_note')}</span>
          <textarea className="input" value={f.note} onChange={e => setF({ ...f, note: e.target.value })} /></label>
        <div className="row" style={{ gap: '.6rem' }}>
          <label className="field grow"><span>{t('enter_caller')}</span><input className="input" value={f.caller_name} onChange={e => setF({ ...f, caller_name: e.target.value })} /></label>
          <label className="field grow"><span>{t('enter_phone')}</span><input className="input" type="tel" value={f.caller_phone} onChange={e => setF({ ...f, caller_phone: e.target.value })} /></label>
        </div>
        <label className="field"><span>{t('addr_given')}</span><input className="input" value={f.address} onChange={e => setF({ ...f, address: e.target.value })} /></label>
        <p className="small" style={{ margin: '0 0 .4rem', fontWeight: 600 }}>{t('enter_where')}</p>
        <div className="mini-map tall"><MapContainer center={[centre.lat, centre.lng]} zoom={13}>
          <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          <PickPoint onPick={setPt} />{pt && <CircleMarker center={pt} radius={10} pathOptions={{ color: '#fff', weight: 3, fillColor: '#C62828', fillOpacity: 1 }} />}
        </MapContainer></div>
        {err && <div className="notice bad" style={{ marginTop: '.6rem' }}>{err}</div>}
        <button className="btn primary" style={{ marginTop: '.7rem' }} disabled={busy || !pt || !f.note.trim()} onClick={save}><Ic n="send" /> {t('enter_save')}</button>
        <p className="small muted" style={{ marginTop: '.5rem' }}>{t('enter_hint')}</p>
      </div></>}
    </SidePanel>)
}

function Card({ c, onOpen, onDrag, onDragEnd }) {
  const { t } = useT()
  return (
    <button className={`kcard lv-${c.level}`} draggable onDragStart={e => { e.dataTransfer.setData('text/plain', c.id); onDrag() }}
      onDragEnd={onDragEnd} onClick={onOpen}>
      <div className="kc-top"><span className="kc-ref">{c.ref}</span><span className={`kc-lv lv-${c.level}`}>{t(`level_${c.level}`).split(' - ')[0]}</span></div>
      <div className="kc-title">{KIND_ICON[c.kind]} {c.title}</div>
      {c.manual_needed && <div className="kc-manual"><Ic n="warn" /> {t('as_ver_PENDING_MANUAL_REVIEW')} · {t('as_temp')}</div>}
      <TrustChips c={c} />
      {c.assessment_status === 'PENDING' && <div className="kc-meta"><Ic n="wait" /> {t('as_src_PENDING')}</div>}
      <div className="kc-meta"><Ic n="pin" /> {c.place}</div>
      <div className="kc-foot">
        <span><Ic n="clock" /> {c.at.slice(5)}</span>
        {c.households != null && <span><Ic n="home" /> {c.households}</span>}
        {c.has_photo && <span title={t('board_evidence')}><Ic n="camera" /></span>}
        {c.info_pending && <span className="kc-wait"><Ic n="wait" /> {t('board_info_pending')}</span>}
        {c.assigned && <span className="kc-who"><Ic n="person" /> {c.assigned}</span>}
      </div>
    </button>
  )
}

function MiniMap({ lat, lng }) {
  if (lat == null) return null
  return (
    <div className="mini-map"><MapContainer center={[lat, lng]} zoom={13} zoomControl={false} scrollWheelZoom={false}>
      <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <CircleMarker center={[lat, lng]} radius={10} pathOptions={{ color: '#fff', weight: 3, fillColor: '#C62828', fillOpacity: 1 }} />
    </MapContainer></div>
  )
}

/* Where the level came from. A fallback is shown loudly, so it is never taken for an AI result. */
export function Assessment({ a, level }) {
  const { t } = useT()
  if (!a?.source) return null
  if (a.manual_needed) return (
    <div className="manual-box" role="status">
      <b><Ic n="warn" /> {t('as_new_manual')}</b>
      <p>{t('as_status_text')}.</p>
      <p>{t('as_officer_box')}</p>
    </div>)
  return (
    <p className="small" style={{ margin: '.5rem 0 0' }}>
      {t('as_src')}: <b>{t(`as_src_${a.source}`)}</b> · {t('as_ver')}: <b>{t(`as_ver_${a.verification}`)}</b>
      {a.reviewed_by && ` · ${a.reviewed_by}, ${a.reviewed_at}`}
    </p>)
}

export function IncidentPanel({ id, moveTo, card, onClose, onChanged, onMoved, toast }) {
  const { t, lang } = useT()
  const [d, setD] = useState(null)
  const [to, setTo] = useState(moveTo || '')
  const [note, setNote] = useState('')
  const [ask, setAsk] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [safe, setSafe] = useState('')
  const [ret, setRet] = useState({ note: '', sure: false })
  const [rv, setRv] = useState({ level: '', note: '' })
  const load = () => get(`/api/officer/incident/${id}`, { lang }).then(x => { setD(x); setTo(t0 => t0 && x.next.includes(t0) ? t0 : (moveTo && x.next.includes(moveTo) ? moveTo : x.next.find(s => s !== 'resolved') || '')); setSafe(s0 => s0 || x.alert?.safe_places?.[0] || '') }).catch(() => setD(d0 => d0 || { error: true }))
  useEffect(() => { load() }, [id, lang])
  // Move at once on screen; the server records it in the background (undo if it refuses).
  const move = async (toStage, body) => {
    const before = d.stage
    onMoved(id, toStage)
    setD(x => ({ ...x, stage: toStage, next: [] , history: [...x.history, { at: new Date().toISOString(), by: '…', action: `moved:${before}->${toStage}`, note: body.note }] }))
    setNote('')
    toast?.(fill(t('board_moved'), { s: t(`st_${toStage}`) }))
    try { await post(`/api/officer/incident/${id}/move`, body) } catch (e) { onMoved(id, before); setErr(t(e.code) !== e.code ? t(e.code) : e.code) }
    load(); onChanged()
  }
  const act = async (fn, okMsg) => {
    setBusy(true); setErr('')
    let done = false
    try { await fn(); toast?.(okMsg || '✓'); onChanged(); await load(); setNote(''); setAsk(''); done = true } catch (e) { setErr(t(e.code) !== e.code ? t(e.code) : e.code) }
    setBusy(false)
    return done
  }
  return (
    <SidePanel onClose={onClose} label={d?.ref}>{shut => <>
        <header className="side-head">
          <div className="grow"><div className="small muted">{d?.ref || card?.ref}, {t(`st_${d?.stage || card?.stage || 'new'}`)}</div>
            <h2>{d && !d.error ? <>{KIND_ICON[d.kind]} {d.title}</> : card ? <>{KIND_ICON[card.kind]} {card.title}</> : '…'}</h2></div>
          <CopyLink refId={d?.ref || card?.ref} />
          <button className="btn glass icon-btn" onClick={shut} aria-label={t('web_close')}><Ic n="close" /></button>
        </header>
        {!d ? <p className="muted" style={{ padding: '1rem' }}>{t('web_loading')}</p> : d.error ? <p style={{ padding: '1rem' }}>{t('web_offline')}</p> : (
          <div className="side-body">
            <div className="row" style={{ gap: '.4rem' }}>
              <span className={`kc-lv lv-${d.level}`}>{t(`level_${d.level}`)}{d.assessment?.manual_needed ? ` · ${t('as_temp')}` : ''}</span>
              <span className="badge">{d.category}</span>
              {d.households != null && <span className="badge"><Ic n="home" /> {d.households} {t('board_households')}</span>}
              {d.assigned ? <span className="badge"><Ic n="person" /> {t('board_assigned')}: {d.assigned}</span>
                : <button className="btn small-btn" onClick={() => { setD(x => ({ ...x, assigned: '✓' })); act(() => post(`/api/officer/incident/${id}/assign`)) }}><Ic n="person" /> {t('board_assign_me')}</button>}
            </div>
            <Assessment a={d.assessment} level={d.level} />
            <p className="small muted" style={{ margin: '.4rem 0' }}><Ic n="pin" /> {d.place} · <Ic n="clock" /> {d.at}{d.visitor_from ? ` · ${t('reported_by_visitor')}: ${d.visitor_from}` : ''}</p>
            {d.address && <p className="small" style={{ margin: '0 0 .4rem' }}><Ic n="home" /> {t('addr_given')}: <b>{d.address}</b></p>}
            <MiniMap lat={d.lat} lng={d.lng} />
            <TrustBox d={{ ...d, group_size: card?.group_size, corroborated_by: card?.corroborated_by }} />

            {d.alert?.status === 'awaiting_gn' && (
              <div className="decide">
                <b><Ic n="warn" /> {t('board_alert_pending')}</b>
                <label className="field" style={{ marginTop: '.5rem' }}><span>{t('safe_place')}</span>
                  {d.alert.safe_places.length > 0
                    ? <select className="input" value={safe} onChange={e => setSafe(e.target.value)}>{d.alert.safe_places.map(p => <option key={p}>{p}</option>)}</select>
                    : <input className="input" value={safe} placeholder={t('no_centre_type')} onChange={e => setSafe(e.target.value)} />}</label>
                <div className="row">
                  <button className="btn danger" disabled={busy} onClick={() => act(() => post(`/api/officer/alerts/${d.alert.id}/confirm`, { safe_place: safe }), t('web_sent'))}>{t('confirm_alert')} ({d.alert.households})</button>
                  <button className="btn" disabled={busy || !note.trim()} onClick={() => act(() => post(`/api/officer/alerts/${d.alert.id}/dismiss`, { reason: note }))}>{t('dismiss_alert')}</button>
                </div>
                <p className="small muted">{t('dismiss_reason')}: ↓ {t('board_note')}</p>
              </div>)}

            <h3 className="side-h">{t('as_resident_sent')}</h3>
            {d.said_signs && <p><Ic n="slope" /> <b>{t('of_said')}:</b> {d.said_signs}</p>}
            {d.note_text ? <p><Ic n="note" /> {typeof d.note_text === 'object' ? d.note_text.text : d.note_text}</p> : null}
            {d.assessment?.has_audio && <SecureAudio src={audioUrl('report', id)} transcript={d.assessment.voice_text} />}
            {!d.assessment?.has_audio && d.assessment?.voice_text && <p className="small"><Ic n="mic" /> “{d.assessment.voice_text}”</p>}
            {d.assessment?.submitted_at && <p className="small muted">{t('as_submitted')}: {d.assessment.submitted_at}{d.gn ? ` · ${d.gn}` : ''}</p>}
            {d.kind === 'assist' && d.assist_type !== 'tremor' && <p><Ic n="assist" /> {t(`as_${d.assist_type}`)} · {d.people} <Ic n="person" /></p>}
            {d.assist_type === 'tremor' && d.tremor && <ul className="tremor-answers">
              <li><Ic n="tremor" /> {t('tr_strength')} <b>{t(`tr_s_${d.tremor.strength}`)}</b></li>
              <li><Ic n="home" /> {t('tr_damage')} <b>{t(`tr_d_${d.tremor.damage}`)}</b></li>
              <li><Ic n="walk" /> {t('tr_action')} <b>{t(`tr_a_${d.tremor.action}`)}</b></li></ul>}
            {(d.has_photo || d.previous) && <div className="photos">
              {d.has_photo && <figure><SecureImg src={photoUrl('report', id)} alt="" /><figcaption>{t('latest_photo')} · {d.at}</figcaption></figure>}
              {d.previous && <figure><SecureImg src={photoUrl('report', d.previous.id)} alt="" /><figcaption>{t('previous_photo')} · {d.previous.at}</figcaption></figure>}
            </div>}
            {d.info_request?.answered && <div className="answer"><b>{t('board_answer')}:</b> {d.info_request.answer || '—'}
              {d.answer_photo_index != null && <SecureImg src={photoUrl('history', id, `/${d.answer_photo_index}`)} alt="" />}</div>}

            {(d.ai || d.reasons?.length > 0) && <>
              <h3 className="side-h"><Ic n="bot" /> {t('board_ai')}</h3>
              <div className="ai-box">
                {d.ai?.off && <p style={{ margin: 0 }}><b><Ic n="warn" /> {t('ai_off')}</b></p>}
                {d.ai && !d.ai.off && <p style={{ margin: 0 }}>{d.ai.signs || '—'} · {t('board_ai_conf')}: <b>{Math.round((d.ai.confidence || 0) * 100)}%</b>
                  {d.ai.quality && d.ai.quality !== 'none' ? ` · ${d.ai.quality}` : ''}</p>}
                {d.summary?.text && <p style={{ margin: '.4rem 0 0' }}>{d.summary.text}</p>}
                {d.reasons?.length > 0 && <ul>{d.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>}
                {d.rain_24h != null && <RainBar mm={d.rain_24h} />}
              </div></>}

            {d.kind !== 'assist' && <>
              <h3 className="side-h"><Ic n="level" /> {t('as_review_title')}</h3>
              <div className={`move-box${d.assessment?.manual_needed ? ' review-needed' : ''}`}>
                <div className="lv-pick" role="radiogroup" aria-label={t('as_review_title')}>
                  {['red', 'amber', 'yellow', 'green'].map(l => <label key={l} className={`lv-opt lv-${l}${(rv.level || d.level) === l ? ' on' : ''}`}>
                    <input type="radio" name={`rv-${id}`} value={l} checked={(rv.level || d.level) === l} onChange={() => setRv({ ...rv, level: l })} />{t(`level_${l}`)}</label>)}
                </div>
                <textarea className="input" value={rv.note} onChange={e => setRv({ ...rv, note: e.target.value })} placeholder={t('as_review_note_ph')} aria-label={t('as_review_note_ph')} />
                <button className="btn primary" disabled={busy || !rv.note.trim()}
                  onClick={() => act(() => post(`/api/officer/reports/${id}/review`, { level: rv.level || d.level, note: rv.note }), t('as_review_saved')).then(ok => ok && setRv({ level: '', note: '' }))}>
                  {t('as_review_save')}</button>
              </div></>}

            <h3 className="side-h"><Ic n="ok" /> {t('board_move_to')}</h3>
            <div className="move-box">
              <select className="input" value={to} onChange={e => setTo(e.target.value)} aria-label={t('board_move_to')}>
                {d.next.filter(s => s !== 'resolved').map(s => <option key={s} value={s}>{t(`st_${s}`)}</option>)}
                {d.next.includes('resolved') && <option value="resolved">{t('st_resolved')}</option>}
              </select>
              <textarea className="input" value={note} onChange={e => setNote(e.target.value)} placeholder={t('board_note_ph')} aria-label={t('board_note')} />
              <div className="row">
                <button className="btn primary" disabled={!to || !note.trim()} onClick={() => move(to, { to, note })}>{t('board_move_to')}: {to && t(`st_${to}`)}</button>
                {d.stage !== 'resolved' && <button className="btn" disabled={!note.trim()} onClick={() => move('resolved', { to: 'resolved', note, dismissed: true })}>{t('board_close')}</button>}
              </div>
            </div>

            {d.kind !== 'assist' && d.stage !== 'resolved' && <>
              <h3 className="side-h"><Ic n="ask" /> {t('board_ask')}</h3>
              <div className="row"><input className="input grow" value={ask} onChange={e => setAsk(e.target.value)} placeholder={t('board_ask_ph')} />
                <button className="btn" aria-label={t('board_ask')} disabled={busy || !ask.trim()} onClick={() => act(() => post(`/api/officer/incident/${id}/ask`, { question: ask }))}><Ic n="send" /></button></div>
              {d.info_request && !d.info_request.answered && <p className="small muted"><Ic n="wait" /> {t('board_info_pending')}: “{d.info_request.question}”</p>}
            </>}

            {d.level === 'red' && ['monitoring', 'action'].includes(d.stage) && !d.return_allowed && d.kind !== 'assist' && <>
              <h3 className="side-h"><Ic n="home" /> {t('allow_return')}</h3>
              <div className="move-box">
                <p className="small muted" style={{ margin: 0 }}>{t('allow_return_help')}</p>
                <textarea className="input" value={ret.note} onChange={e => setRet({ ...ret, note: e.target.value })} placeholder={t('return_note_eg')} />
                <label className="switch"><input type="checkbox" checked={ret.sure} onChange={e => setRet({ ...ret, sure: e.target.checked })} />{t('return_confirm')}</label>
                <button className="btn primary" disabled={busy || !ret.note.trim() || !ret.sure} onClick={() => act(() => post(`/api/officer/reports/${id}/allow_return`, ret), t('web_sent'))}>{t('allow_return')}</button>
              </div></>}
            {err && <div className="notice bad small" style={{ marginTop: '.6rem' }}>{err}</div>}

            {d.assessment?.level_history?.length > 0 && <>
              <h3 className="side-h"><Ic n="level" /> {t('as_level_history')}</h3>
              <ol className="hist">
                {d.assessment.level_history.map((h, i) => <li key={i}><span className="tl-at">{h.at}</span>{' '}
                  {h.from_level && <>{t(`level_${h.from_level}`)} → </>}<b>{t(`level_${h.to_level}`)}</b>
                  {' · '}{t(`as_src_${h.to_source}`)} · {h.by === 'system' ? t('as_system') : h.by}{h.note ? ` — ${h.note}` : ''}</li>)}
              </ol></>}

            <h3 className="side-h"><Ic n="clock" /> {t('board_history')}</h3>
            <ol className="hist">
              <li><span className="tl-at">{d.at}</span> {t('act_submitted')}</li>
              {d.history.map((h, i) => <li key={i}><span className="tl-at">{h.at.replace('T', ' ').slice(0, 16)}</span> <b>{t(ACT(h.action))}</b>
                {h.action.startsWith('moved:') && ` (${h.action.slice(6).split('->').map(s => t(`st_${s}`)).join(' → ')})`} · {h.by}{h.note ? ` — ${h.note}` : ''}</li>)}
            </ol>
          </div>)}
      </>}</SidePanel>
  )
}

/* ---------- GN notices to residents ---------- */
export function NoticesTab({ toast }) {
  const { t, lang } = useT()
  const [list, setList] = useState([])
  const [f, setF] = useState({ kind: 'evacuate', level: 'red', areaLevel: 'gn', title: '', message: '' })
  const [place, setPlace] = useState(null)
  const load = () => get('/api/officer/notices', { lang }).then(setList).catch(() => setList(l => l || []))
  useEffect(() => { load() }, [lang])
  // Start on the officer's own division; a supervisor (all divisions) picks it by hand.
  useEffect(() => {
    get('/api/officer/home_area').then(h => setPlace(h?.gn ? h : { province: '', district: '', ds: '', gn: '' }))
      .catch(() => setPlace({ province: '', district: '', ds: '', gn: '' }))
  }, [])
  const publish = async () => {
    if (!place) return
    const name = { gn: place.gn, ds: place.ds, district: place.district }[f.areaLevel]
    await post('/api/officer/notices', { kind: f.kind, level: f.level, title: f.title, message: f.message, area: { level: f.areaLevel, name } })
    setF({ ...f, title: '', message: '' }); toast(t('web_sent')); load()
  }
  const set = k => e => setF({ ...f, [k]: e.target.value })
  return (
    <div className="two-col-gn">
      <div className="panel">
        <h3 aria-level="2" style={{ marginBottom: '.7rem' }}><Ic n="notice" /> {t('nt_new')}</h3>
        <div className="picker-grid">
          <label className="field"><span>{t('nt_kind')}</span><select className="input" value={f.kind} onChange={set('kind')}>
            {['evacuate', 'tremor', 'landslide', 'flood', 'road', 'weather', 'general'].map(k => <option key={k} value={k}>{t(`nk_${k}`)}</option>)}</select></label>
          <label className="field"><span>{t('nt_level')}</span><select className="input" value={f.level} onChange={set('level')}>
            {['red', 'amber', 'yellow', 'advisory'].map(k => <option key={k} value={k}>{t(`lvl_${k}`)}</option>)}</select></label>
        </div>
        {place ? <GnPicker value={place} onChange={setPlace} home={false} /> : <p className="muted">{t('web_loading')}</p>}
        <label className="field"><span>{t('nt_area_level')}</span><select className="input" value={f.areaLevel} onChange={set('areaLevel')}>
          <option value="gn">{t('area_gn')}: {place?.gn}</option><option value="ds">{t('area_ds')}: {place?.ds}</option>
          <option value="district">{t('area_district')}: {place?.district}</option></select></label>
        <label className="field"><span>{t('nt_title')}</span><input className="input" value={f.title} onChange={set('title')} /></label>
        <label className="field"><span>{t('nt_message')}</span><textarea className="input" value={f.message} onChange={set('message')} /></label>
        <p className="small muted">{t('nt_note')}</p>
        <button className="btn primary" disabled={!f.title.trim() || !f.message.trim()} onClick={publish}>{t('nt_publish')}</button>
      </div>
      <div>
        <h3 aria-level="2" style={{ marginBottom: '.7rem' }}>{t('nt_active')}</h3>
        {!list.length && <div className="empty">{t('notices_none')}</div>}
        {list.map(n => <div key={n.id} className={`item lv-${{ red: 'red', amber: 'amber', yellow: 'yellow', advisory: 'green' }[n.level]}`} style={{ opacity: n.active ? 1 : .55 }}>
          <Dot level={{ red: 'red', amber: 'amber', yellow: 'yellow', advisory: 'green' }[n.level]} icon="notice" />
          <div className="grow"><h4 aria-level="3">{n.title}</h4><div className="sub">{t(`nk_${n.kind}`)} · {n.area_text} · {n.by} · {n.at_text}</div><div className="lines">{n.message}</div></div>
          {n.active ? <button className="btn" onClick={async () => { await post(`/api/officer/notices/${n.id}/end`); load() }}>{t('nt_end')}</button> : <span className="badge">{t('nt_ended')}</span>}
        </div>)}
      </div>
    </div>
  )
}

/* ---------- safety centres ---------- */
function PickPoint({ onPick }) { useMapEvents({ click: e => onPick([e.latlng.lat, e.latlng.lng]) }); return null }

export function SheltersTab({ toast }) {
  const { t } = useT()
  const [list, setList] = useState([])
  const [f, setF] = useState({ name: '', capacity: '' })
  const [pt, setPt] = useState(null)
  const [home, setHome] = useState(null)
  const load = () => get('/api/officer/shelters').then(setList).catch(() => setList(l => l || []))
  useEffect(() => { load(); get('/api/officer/home_area').then(setHome).catch(() => {}) }, [])
  const act = async fn => { try { await fn(); toast('✓') } catch (e) { toast(t(e.code) !== e.code ? t(e.code) : t('web_offline')) } load() }
  const save = () => act(async () => { await post('/api/officer/shelters', { name: f.name, capacity: Number(f.capacity) || 0, lat: pt[0], lng: pt[1] }); setF({ name: '', capacity: '' }); setPt(null) })
  return (
    <div className="two-col-gn">
      <div className="panel">
        <h3 aria-level="2" style={{ marginBottom: '.7rem' }}><Ic n="school" /> {t('sh_add')}</h3>
        {home?.ds && <p className="small muted">{t('sh_area_rule').replace('{ds}', home.ds)}</p>}
        <label className="field"><span>{t('sh_name')}</span><input className="input" value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /></label>
        <label className="field"><span>{t('sh_capacity')}</span><input className="input" type="number" value={f.capacity} onChange={e => setF({ ...f, capacity: e.target.value })} style={{ maxWidth: 140 }} /></label>
        <p className="small" style={{ margin: '0 0 .4rem', fontWeight: 600 }}>{t('sh_pick')}</p>
        <div className="mini-map tall"><MapContainer center={[7.0, 80.7]} zoom={8}>
          <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          <PickPoint onPick={setPt} />{pt && <CircleMarker center={pt} radius={10} pathOptions={{ color: '#fff', weight: 3, fillColor: 'var(--reef)', fillOpacity: 1 }} />}
        </MapContainer></div>
        <button className="btn primary" style={{ marginTop: '.7rem' }} disabled={!f.name.trim() || !pt} onClick={save}>{t('sh_save')}</button>
      </div>
      <div>
        {list.map(s => <div key={s.id} className={`item lv-${s.open ? 'green' : 'none'}`}>
          <Dot level={s.open ? 'green' : 'none'} icon="school" />
          <div className="grow"><h4 aria-level="3">{s.name} {s.demo && <span className="badge mt">demo</span>}</h4>
            <div className="sub">{s.gn}, {s.ds}, {s.district} · {t('sh_capacity')} {s.capacity} · {s.open ? t('sh_open') : t('sh_closed')}{!s.demo && <> · <Ic n="ok" /> {s.verified_by}</>}</div>
            {s.open && <Checked s={s} officer />}
            {s.demo && <div className="sub"><Ic n="warn" /> {t('sh_example_of')}</div>}
            {!s.mine && <div className="sub"><Ic n="lock" /> {t('sh_other_area')}</div>}</div>
          {s.mine && <div className="item-acts">{s.open && !s.demo && <button className={`btn${s.check_old ? ' primary' : ''}`} onClick={() => act(() => post(`/api/officer/shelters/${s.id}/checked`))}><Ic n="check" /> {t('sh_still')}</button>}
            <button className="btn" onClick={() => act(() => post(`/api/officer/shelters/${s.id}/${s.open ? 'closed' : 'open'}`))}>{s.open ? t('sh_close_btn') : t('sh_open_btn')}</button></div>}
        </div>)}
      </div>
    </div>
  )
}

/* ---------- analytics ---------- */
function Bars({ rows }) {
  const max = Math.max(1, ...rows.map(r => r[1]))
  return <div className="hbars">{rows.map(([k, v, c]) => <div key={k} className="hbar"><span className="hb-k">{k}</span>
    <span className="hb-track"><span className="hb-fill" style={{ width: `${(v / max) * 100}%`, background: c || 'var(--reef)' }} /></span><span className="hb-v">{v}</span></div>)}</div>
}

export function Analytics({ onOpen }) {
  const { t, lang } = useT()
  const [a, setA] = useState(null)
  useEffect(() => { get('/api/officer/analytics', { lang }).then(setA).catch(() => setA(null)) }, [lang])
  if (!a) return <p className="muted">{t('web_loading')}</p>
  const lvCol = { red: 'var(--red)', amber: 'var(--amber)', yellow: 'var(--yellow)', green: 'var(--green)' }
  const maxDay = Math.max(1, ...a.per_day.map(d => d.n))
  return (
    <div className="analytics">
      <div className="stat-row four">
        <div className="stat"><div className="v">{a.total}</div><div className="k">{t('an_total')}</div></div>
        <div className="stat"><div className="v">{a.by_kind.sos || 0}</div><div className="k">{t('cat_sos')}</div></div>
        <div className="stat"><div className="v">{a.by_kind.assist || 0}</div><div className="k">{t('cat_assist')}</div></div>
        <div className="stat"><div className="v">{a.avg_first_action_h ?? '–'} <small>{t('an_hours')}</small></div><div className="k">{t('an_first_action')}</div></div>
      </div>
      <div className="an-grid">
        <div className="panel"><h3 aria-level="2">{t('an_per_day')}</h3>
          <div className="bars" style={{ height: 140 }}>{a.per_day.map(d => <span key={d.day} title={`${d.day}: ${d.n}`} style={{ height: `${(d.n / maxDay) * 100}%`, background: 'var(--reef)' }} />)}</div>
          <div className="bars-axis small muted"><span>{a.per_day[0].day}</span><span>{a.per_day[a.per_day.length - 1].day}</span></div></div>
        <div className="panel"><h3 aria-level="2">{t('an_by_stage')}</h3><Bars rows={Object.entries(a.by_stage).map(([k, v]) => [t(`st_${k}`), v, 'var(--reef)'])} /></div>
        <div className="panel"><h3 aria-level="2">{t('an_by_level')}</h3><Bars rows={Object.entries(a.by_level).map(([k, v]) => [t(`level_${k}`).split(' - ')[0], v, lvCol[k]])} /></div>
        <div className="panel"><h3 aria-level="2">{t('an_by_district')}</h3><Bars rows={a.by_district.map(([k, v]) => [k, v, 'var(--reef)'])} /></div>
      </div>
      <div className="panel" style={{ marginTop: '1rem' }}><h3 aria-level="2">{t('an_activity')}</h3>
        {!a.activity.length ? <p className="muted">—</p> : <ol className="hist">{a.activity.map((h, i) => <li key={i}><span className="tl-at">{h.at_text}</span> <button className="linkish" onClick={() => onOpen?.({ kind: h.kind, id: h.id })}>{h.ref}</button> · {t(ACT(h.action))} · {h.by}{h.note ? ` — ${h.note}` : ''}</li>)}</ol>}
      </div>
    </div>
  )
}
