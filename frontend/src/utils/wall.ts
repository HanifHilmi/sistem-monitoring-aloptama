// The wall screen of all systems (FR-DSH-015): what colours a column, what stays a quiet line, and when the screen has
// to say that it is looking at old news.
import type { NetLineCode, NetworkResponse, Problem, ReportEntry } from '@/api/types'
import type { Locale } from '@/i18n'
import { problemMessage } from './problems'

type T = (key: string, values?: Record<string, unknown>, plural?: number) => string

/** No newer answer than this: the screen, or one system's column, says that it's old (UX-007). */
export const OLD_MS = 2 * 60_000
/** The network lines are read once a minute; older than this they're no longer shown as known. */
export const LINES_OLD_MS = 5 * 60_000
/** Routine reports come every 30 minutes: past this the newest one is late. */
export const REPORT_LATE_MS = 45 * 60_000
/** A wall screen stays open for weeks: it starts afresh this often, so a new release reaches it too. */
export const RENEW_MS = 12 * 3_600_000

/** Listed under Problems, but over by now or paperwork: they'd keep a column coloured for a day, or for months. */
const QUIET = new Set([
  'aftn_not_sent',
  'aftn_other_cdp',
  'suspects_pending',
  'sensor_drifting',
  'calibration_overdue',
  'calibrations_overdue',
  'alarms_active',
  'backup_overdue',
])

/** What is wrong at this moment, which colours the column, and what only gets a line at its foot. */
export function splitProblems<P extends Problem>(list: P[]): { now: P[]; quiet: P[] } {
  const isNow = (p: P) => p.severity !== 'info' && !QUIET.has(p.code)
  return { now: list.filter(isNow), quiet: list.filter((p) => !isNow(p)) }
}

export type WallTone = 'ok' | 'minor' | 'major' | 'unread'

/** A column's colour. Without a fresh answer it is never "normal". */
export function wallTone(now: Problem[], read: boolean): WallTone {
  if (now.some((p) => p.severity === 'critical' || p.severity === 'major')) return 'major'
  if (now.length) return 'minor'
  return read ? 'ok' : 'unread'
}

/** A problem's text inside its system's column, which already names the system: "WIDB: no connection" → "No connection". */
export function columnMessage(p: Problem, t: T, lc: Locale): string {
  // from across the room the number is enough; the dates are on the system's own pages
  if (p.code === 'calibration_overdue' || p.code === 'calibrations_overdue') {
    const n = typeof p.params.n === 'number' ? p.params.n : 1
    return t('wall.calibrations', { n }, n)
  }
  const said = problemMessage(p, t, lc)
  const name = typeof p.params.system === 'string' ? `${p.params.system}: ` : ''
  const own = name && said.startsWith(name) ? said.slice(name.length) : said
  return own.charAt(0).toUpperCase() + own.slice(1)
}

/** "2 hours 26 minutes": how long something has lasted, in words that read from a distance. */
export function lasted(fromMs: number, now: number, t: T): string {
  const min = Math.max(0, Math.floor((now - fromMs) / 60_000))
  const [d, h, m] = [Math.floor(min / 1440), Math.floor((min % 1440) / 60), min % 60]
  if (d) return t('wall.for.dh', { d, h })
  return h ? t('wall.for.hm', { h, m }) : t('wall.for.m', { m })
}

/** How far this screen's own clock is off, from an answer's time. The clock on the wall is SIMOLA's, not the TV's. */
export const clockOffset = (generatedAt: string, receivedAt: number): number => {
  const off = Date.parse(generatedAt) - receivedAt
  return Number.isFinite(off) ? off : 0
}

export type LampTone = 'ok' | 'warn' | 'bad' | 'unknown'
export interface Lamp {
  key: NetLineCode | 'aftn'
  tone: LampTone
  /** reports not sent in the last 24 hours */
  unsent?: number
}

const LINE_PROBLEM: Record<NetLineCode, string> = {
  lan: 'net_lan_down',
  wlan: 'net_wlan_down',
  intranet: 'net_intranet_down',
}

/** The network lines at the foot. Red only once it's a problem, as the counter at the top; a line that isn't set up has
 *  no lamp. Without an answer, or with one that is too old, no lamp claims anything. */
export function lamps(net: NetworkResponse | null, problems: Problem[], fresh: boolean): Lamp[] {
  if (!net) return []
  const lines = net.lines
    .filter((l) => l.state !== 'none')
    .map((l): Lamp => {
      if (!fresh) return { key: l.line, tone: 'unknown' }
      if (problems.some((p) => p.code === LINE_PROBLEM[l.line])) return { key: l.line, tone: 'bad' }
      return { key: l.line, tone: l.state === 'up' ? 'ok' : l.state === 'down' ? 'warn' : 'unknown' }
    })
  if (!net.aftn) return lines
  const { state, not_sent: unsent } = net.aftn
  const tone: LampTone = !fresh
    ? 'unknown'
    : state === 'stopped'
      ? 'bad'
      : unsent
        ? 'warn'
        : state === 'sending'
          ? 'ok'
          : 'unknown'
  return [...lines, { key: 'aftn', tone, ...(tone === 'warn' ? { unsent } : {}) }]
}

/** The newest METAR or SPECI of a station, and whether the next one should have come by now. */
export function metarLine(newest: ReportEntry | null, now: number): { text: string; late: boolean } | null {
  if (!newest) return null
  return { text: newest.text, late: now - Date.parse(newest.logged_at) > REPORT_LATE_MS }
}

/** Columns of the grid: a system with several sites gets a little more room. More than four systems take two rows. */
export function wallColumns(sites: number[]): string {
  const perRow = sites.length <= 4 ? sites.length : Math.ceil(sites.length / 2)
  if (perRow < sites.length) return `repeat(${perRow}, minmax(0, 1fr))`
  return sites.map((n) => `minmax(0, ${n > 1 ? 1.3 : 1}fr)`).join(' ')
}
