import { useEffect, useState } from 'react'
import { get } from './api'
import { HazardItem, Hero } from './common'
import { useT } from './i18n'

/* Only road problems a GN officer has checked are public. */
export default function Roads() {
  const { t, lang } = useT()
  const [items, setItems] = useState(null)
  useEffect(() => { get('/api/hazards_public', { lang }).then(setItems).catch(() => setItems([])) }, [lang])
  return (
    <div className="page">
      <Hero size="sm" title={t('road_alerts')} sub={t('web_roads_sub')} />
      {items === null ? <p className="muted">{t('web_loading')}</p>
        : !items.length ? <div className="empty">{t('no_road_alerts')}</div>
        : items.map(h => <HazardItem key={h.id} h={h} />)}
    </div>
  )
}
