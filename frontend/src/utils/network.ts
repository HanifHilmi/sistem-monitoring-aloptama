// The page Jaringan (FR-NET-004): how its figures and times are worded and drawn.
import type { NetEvent, NetLine, NetState } from '@/api/types'
import type { Locale } from '@/i18n'
import { level, type Level } from './format'

const DAY = 86_400_000
const tag = (lc: Locale) => (lc === 'id' ? 'id-ID' : 'en-GB')
const pad = (n: number) => String(n).padStart(2, '0')

/** Hours and minutes, UTC. */
export function clock(value: string | number): string {
  const d = new Date(value)
  return `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`
}

/** "28 Des", and with the year when it isn't this one's. */
export function dayLabel(value: string | number, now: number, lc: Locale): string {
  const d = new Date(value)
  const same = d.getUTCFullYear() === new Date(now).getUTCFullYear()
  return new Intl.DateTimeFormat(tag(lc), {
    day: 'numeric',
    month: 'short',
    ...(same ? {} : { year: 'numeric' }),
    timeZone: 'UTC',
  }).format(d)
}

/** A time as short as it can be said: only the clock for today, the day before it otherwise. All UTC. */
export function when(value: string | number, now: number, lc: Locale): string {
  const t = new Date(value).getTime()
  const today = Math.floor(t / DAY) === Math.floor(now / DAY)
  return today ? clock(t) : `${dayLabel(t, now, lc)} ${clock(t)}`
}

/** "02:34 – 02:45", "27 Des 18:19 – 18:24", "27 Des 23:50 – 28 Des 00:10". `open` stands for "still going on". */
export function span(from: string, to: string | null, now: number, lc: Locale, open: string): string {
  if (to === null) return `${when(from, now, lc)} – ${open}`
  const sameDay = Math.floor(Date.parse(from) / DAY) === Math.floor(Date.parse(to) / DAY)
  // an end on another day names its day, even when that's today
  const end = sameDay ? clock(to) : `${dayLabel(to, now, lc)} ${clock(to)}`
  return `${when(from, now, lc)} – ${end}`
}

/** Share of the measured minutes a line was up. Rounded down: a lost minute never reads as 100. */
export function share(up: number, measured: number): number | null {
  if (!measured) return null
  return up === measured ? 100 : Math.floor((up / measured) * 10_000) / 100
}

/** Colours of a day or a box of reports. Fixed for this page: it isn't SLA, so its thresholds don't apply. */
export const NET_LEVELS = { good: 99, warning: 95 }
export const netLevel = (part: number, of: number): Level => level(share(part, of), NET_LEVELS)

/** Colour of a box of reports within a day: some not sent is a warning, none sent a failure. */
export const slotLevel = (sent: number, of: number): Level =>
  !of ? 'none' : sent === of ? 'full' : sent ? 'warn' : 'bad'

/** Whole milliseconds: tenths of one say nothing about a line. */
export const ms = (v: number, lc: Locale) =>
  new Intl.NumberFormat(tag(lc), { maximumFractionDigits: 0 }).format(Math.max(1, v))

export function usual(range: [number, number], lc: Locale): string {
  const [a, b] = [ms(range[0], lc), ms(range[1], lc)]
  return a === b ? `${a} ms` : `${a}–${b} ms`
}

/** The top of the speed charts, the same for both lines so they can be compared. */
export function speedTop(lines: NetLine[]): number {
  const all = lines.flatMap((l) => l.speed?.slots.flatMap((s) => [s?.down ?? 0, s?.up ?? 0]) ?? [])
  const most = Math.max(0, ...all)
  return (
    [10, 20, 30, 50, 100, 150, 200, 300, 500, 1000].find((x) => x >= most) ?? Math.ceil(most / 1000) * 1000
  )
}

export type Wire = 'ok' | 'bad' | 'off'
/** Where the way out is broken: from the server to the router, and from the router on (FR-NET-001). */
export function wires(line: Pick<NetLine, 'state' | 'cause'>): { router: Wire; beyond: Wire } {
  if (line.state === 'up') return { router: 'ok', beyond: 'ok' }
  if (line.state !== 'down') return { router: 'off', beyond: 'off' }
  return line.cause === 'link' || line.cause === 'router'
    ? { router: 'bad', beyond: 'off' }
    : { router: 'ok', beyond: 'bad' }
}

export const STATE_MARK: Record<NetState, string> = { up: '✓', down: '✕', unknown: '○', none: '○' }
export const STATE_TEXT: Record<NetState, string> = {
  up: 'text-ok',
  down: 'text-bad',
  unknown: 'text-ink-2',
  none: 'text-ink-2',
}

/** The text key that says what an event was. */
export function eventKey(e: NetEvent): string {
  if (e.kind === 'off' || e.kind === 'aftn') return `network.why.${e.kind}`
  if (e.kind === 'exit') return `network.why.exit_${e.line}_${e.through}`
  if (e.line === 'intranet' && e.cause !== 'server') return 'network.why.intranet_lan'
  if (e.cause === 'router' || e.cause === 'link') return `network.why.${e.cause}_${e.line}`
  return `network.why.${e.cause}`
}

/** Labels under a strip: hours for a day, days for a week, and now at the end. */
export function ticks(from: string, to: string, now: number, lc: Locale, last: string) {
  const [a, b] = [Date.parse(from), Date.parse(to)]
  const out: { at: number; label: string }[] = []
  if (b - a <= DAY) {
    for (let i = 0; i < 4; i++) out.push({ at: i * 25, label: clock(a + (i * (b - a)) / 4) })
  } else {
    // midnights, every second day; the last one leaves room for "now"
    for (let t = Math.ceil(a / DAY) * DAY; t < b - 0.12 * (b - a); t += 2 * DAY)
      out.push({ at: ((t - a) / (b - a)) * 100, label: dayLabel(t, now, lc) })
  }
  return [...out, { at: 100, label: last }]
}

/** Labels under 30 boxes: the first, two between them and the last. */
export function dayTicks(days: string[], now: number, lc: Locale) {
  const n = days.length
  return [0, 10, 20, n - 1].map((i, k) => ({
    at: k === 0 ? 0 : k === 3 ? 100 : ((i + 0.5) / n) * 100,
    label: dayLabel(`${days[i]}T00:00:00Z`, now, lc),
  }))
}
