// Shared wording of a picture's time, place and state (FR-PIC-003).
import type { PictureLatest } from '@/api/types'
import type { Locale } from '@/i18n'

/** "29 Des 05:39 UTC" */
export function pictureTime(iso: string, lc: Locale): string {
  const day = new Intl.DateTimeFormat(lc === 'id' ? 'id-ID' : 'en-GB', {
    day: 'numeric',
    month: 'short',
    timeZone: 'UTC',
  }).format(new Date(iso))
  return `${day} ${iso.slice(11, 16)} UTC`
}

/** AWS Digi has one server and no CDP to name. */
export const sourceKey = (aws: boolean) => (aws ? 'pictures.sourceAws' : 'pictures.source')

/** What is wrong with the newest picture, as an i18n key; null when it is up to date. */
export function stateKey(p: PictureLatest): string | null {
  if (p.state === 'ok') return null
  return p.state === 'no_answer' && !p.taken_at ? 'pictures.state.none' : `pictures.state.${p.state}`
}
