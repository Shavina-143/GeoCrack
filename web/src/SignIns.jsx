import { useEffect, useState } from 'react'
import { get, post } from './api'
import { when } from './common'
import { useT } from './i18n'
import { Ic } from './icons'

/* Supervisor only: which officer accounts are waiting after wrong PINs, and one button to let an officer back in. */
export default function SignIns({ toast }) {
  const { t, lang } = useT()
  const [d, setD] = useState(null)
  useEffect(() => {
    const load = () => get('/api/officer/sign_ins').then(setD).catch(() => setD(x => x || { accounts: [], log: [] }))
    load(); const id = setInterval(load, 20000)
    return () => clearInterval(id)
  }, [])
  if (!d) return <p className="muted">{t('web_loading')}</p>
  const min = s => Math.ceil(s / 60)
  const unlock = async id => { try { setD(await post(`/api/officer/sign_ins/${encodeURIComponent(id)}/unlock`)); toast(t('si_unlocked')) } catch { toast(t('web_offline')) } }
  const rows = [...d.accounts, ...(d.pin_alone?.wait_s ? [{ ...d.pin_alone, name: t('si_alone') }] : [])].sort((a, b) => b.wait_s - a.wait_s)
  return (
    <section className="signins">
      <p className="muted">{t('si_sub')}</p>
      {rows.map(a => (
        <div key={a.officer_id} className={`item lv-${a.wait_s ? 'red' : 'none'}`}>
          <span className={`dot dot-ic lv-${a.wait_s ? 'red' : 'none'}`} aria-hidden="true"><Ic n={a.wait_s ? 'lock' : 'person'} /></span>
          <div className="grow"><h4 aria-level="2">{a.name}</h4>
            <div className="sub">{a.gn ? `${a.officer_id} · ${a.gn === '__all__' ? t('all_divisions') : a.gn} · ` : ''}<b>{a.wait_s ? t('si_locked').replace('{m}', min(a.wait_s)) : t('si_ok')}</b></div>
            {a.short_pin && <div className="sub"><Ic n="warn" /> {t('si_short')}</div>}</div>
          {a.wait_s > 0 && <button className="btn primary" onClick={() => unlock(a.officer_id)}><Ic n="key" /> {t('si_unlock')}</button>}
        </div>))}
      <h3 aria-level="2">{t('si_log')}</h3>
      {!d.log.length && <p className="muted">{t('si_log_none')}</p>}
      <ul className="plain-log">{d.log.map((e, i) => (
        <li key={i}><b>{e.officer_id === '*' ? t('si_alone') : e.officer_id}</b> {t(`si_log_${e.event}`).replace('{m}', e.minutes).replace('{by}', e.by)}
          <span className="muted small"> · {when(e.at, lang)}</span></li>))}</ul>
    </section>
  )
}
