import { useEffect, useState } from 'react'
import { get } from './api'
import { ShareWhatsApp } from './common'
import { useT } from './i18n'
import { Ic } from './icons'
import { GnPicker } from './Start'

/* QR posters to print, a WhatsApp message to share, and how many phones came from each. */
export default function Posters({ officer }) {
  const { t, lang } = useT()
  const all = officer.gn === '__all__'
  const [place, setPlace] = useState({ province: 'Central', district: 'Nuwara Eliya', ds: 'Norwood', gn: '' })
  const [gns, setGns] = useState([])
  const [d, setD] = useState(null)
  useEffect(() => { get('/api/officer/reach').then(setD).catch(() => setD({ rows: [], total: {} })) }, [])
  useEffect(() => { if (all) get('/api/gn_list', { district: place.district, ds: place.ds, lang }).then(setGns).catch(() => setGns([])) }, [place.district, place.ds, lang])
  const at = all ? { ...place, gn_code: gns.find(g => g.value === place.gn)?.code } : d?.home
  const open = c => `/poster/${encodeURIComponent(c)}?lang=${lang}`
  return (
    <div className="sms-page">
      <p className="lede">{t('po_intro')}</p>
      {d?.local && <p className="notice warn"><Ic n="info" /> {t('po_local')}</p>}
      <div className="two-col-gn">
        <div className="panel sms-form">
          {all ? <GnPicker value={place} onChange={setPlace} home={false} /> : <p className="with-ic"><Ic n="pin" /> <b>{at?.gn}</b></p>}
          {at?.gn_code && <>
            <a className="btn primary big" href={open(at.gn_code)} target="_blank" rel="noreferrer"><Ic n="qr" /> {t('po_one')}</a>
            <a className="btn big" href={open(`${at.district}|${at.ds}`)} target="_blank" rel="noreferrer"><Ic n="file" /> {t('po_ds')}</a>
            <ShareWhatsApp code={at.gn_code} className="btn big" /></>}
        </div>
        <div className="sms-out">
          <h2 className="group-h">{t('po_counts')}</h2>
          <dl className="reach-n">{[['qr', 'po_qr', 'qr'], ['wa', 'WhatsApp', 'share'], ['sms', 'po_sms', 'note']].map(([k, label, i]) => <div key={k}><dt><Ic n={i} /> {label === 'WhatsApp' ? label : t(label)}</dt><dd>{d?.total[k] ?? 0}</dd></div>)}</dl>
          {d?.rows.length > 0 && <table className="reach-t"><thead><tr><th>{t('po_gn')}</th>{[['qr', t('po_qr')], ['share', 'WhatsApp'], ['note', 'SMS']].map(([i, l]) => <th key={i} title={l}><Ic n={i} aria-hidden="false" aria-label={l} role="img" /></th>)}</tr></thead>
            <tbody>{d.rows.map(r => <tr key={r.gn_code}><th scope="row">{r.gn}</th><td>{r.qr}</td><td>{r.wa}</td><td>{r.sms}</td></tr>)}</tbody></table>}
          <p className="small muted with-ic"><Ic n="lock" /> {t('po_private')}</p>
        </div>
      </div>
    </div>
  )
}
