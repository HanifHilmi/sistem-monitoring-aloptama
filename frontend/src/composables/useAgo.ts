import { useI18n } from 'vue-i18n'

/** How long ago a moment was, in words: "6 min ago", "3 h ago", "12 days ago". */
export function useAgo() {
  const { t } = useI18n()
  return (iso: string): string => {
    const min = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 60_000))
    const d =
      min < 60
        ? t('common.durM', { m: min })
        : min < 48 * 60
          ? t('common.durH', { h: Math.round(min / 60) })
          : t('users.days', { n: Math.round(min / 1440) })
    return t('users.ago', { d })
  }
}
