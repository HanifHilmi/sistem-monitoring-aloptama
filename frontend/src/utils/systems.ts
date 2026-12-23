import type { Locale } from '@/i18n'
import type { SystemInfo } from '@/api/types'

/** Systems SIMOLA will monitor later (names under `nav.upcoming`): listed greyed out, with a "coming soon" note. */
export const UPCOMING_SYSTEMS = [
  { code: 'soon-cat1', key: 'cat1', type: 'AWOS_CAT1' },
  { code: 'soon-aws-digi', key: 'awsDigi', type: 'AWS' },
  { code: 'soon-aws-arg', key: 'awsArg', type: 'AWS_ARG' },
] as const

/**
 * The systems still to come: one leaves the list once a system of its type is in SIMOLA (WIDB, AWOS CAT.I; AWS Digi,
 * AWS). None while the systems in SIMOLA are not known yet (null): they would all look as if they were still to come.
 */
export const upcoming = (present: { type: string }[] | null) =>
  present ? UPCOMING_SYSTEMS.filter((u) => !present.some((s) => s.type === u.type)) : []

/** "AWOS CAT. III WIDN" -> "AWOS CAT. III": the airport is the same for every system. */
export const shortName = (s: SystemInfo, lc: Locale): string =>
  s.name[lc].replace(new RegExp(`\\s*${s.icao ?? '$^'}\\s*$`), '')
