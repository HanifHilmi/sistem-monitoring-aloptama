import { useI18n } from 'vue-i18n'
import { formatUtc } from '@/utils/time'

export interface Service {
  in_service_from: string | null
  in_service_to: string | null
}

/** A sensor's or a piece of equipment's in-service period in words; empty while it has no limits. */
export function useServiceText() {
  const { t } = useI18n()
  return (c: Service, now = Date.now()): { text: string; tone: string } => {
    if (c.in_service_from && Date.parse(c.in_service_from) > now)
      return { text: t('components.notYet', { time: formatUtc(c.in_service_from) }), tone: 'text-warn' }
    if (c.in_service_to && Date.parse(c.in_service_to) <= now)
      return { text: t('components.out', { time: formatUtc(c.in_service_to) }), tone: 'text-ink-3' }
    if (c.in_service_from || c.in_service_to)
      return {
        text: t('components.inSince', {
          from: c.in_service_from ? formatUtc(c.in_service_from) : '—',
          to: c.in_service_to ? formatUtc(c.in_service_to) : t('components.open'),
        }),
        tone: 'text-ink-2',
      }
    return { text: '', tone: '' }
  }
}
