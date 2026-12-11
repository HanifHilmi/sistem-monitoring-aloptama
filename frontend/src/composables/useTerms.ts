// An AWS says "data availability" and "sensor availability" for SLA and OLA, "server" for its CDP and "logger" for its
// DCP (PRD §7.3.1 [D:DIGI-D2]). Its words live under `aws.` in the messages, at the same path as the AWOS text they
// replace; a screen asks for the AWOS key and gets the AWS one when the system is an AWS and that key exists.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

export const isAws = (s?: { type: string } | null): boolean => s?.type === 'AWS'

type Named = Record<string, unknown>

export function useTerms(system: () => { type: string } | null | undefined) {
  const { t, te } = useI18n()
  const aws = computed(() => isAws(system()))
  /** the key to use: `aws.<key>` for an AWS when it exists, else `key` */
  const key = (k: string): string => (aws.value && te(`aws.${k}`) ? `aws.${k}` : k)
  const tt = (k: string, named: Named = {}, plural?: number): string =>
    plural === undefined ? t(key(k), named) : t(key(k), named, plural)
  /** a CDP's name on screen: its code, or "Server" for an AWS */
  const cdpName = (code: string): string => (aws.value ? t('aws.server') : code)
  return { aws, key, tt, cdpName }
}
