// Sample answers for the station's networks (FR-NET), made up around the present minute. The browser's store
// `simola-sample-network` can hold a state to show: 'wlan-down' (its provider), 'lan-down' (the router: the intranet
// goes with it) or 'intranet-not-set'. Without it everything is up.
import type {
  NetCause,
  NetEvent,
  NetLine,
  NetLineCode,
  NetPeriod,
  NetRun,
  NetworkResponse,
  Problem,
} from '@/api/types'

const MIN = 60_000
const DAY = 86_400_000
const KEY = 'simola-sample-network'
const iso = (t: number) => new Date(t).toISOString()
/** The same number for the same input, from 0 to 1. */
const noise = (n: number) => {
  const x = Math.sin(n * 12.9898) * 43758.5453
  return x - Math.floor(x)
}

interface Fault {
  line: NetLineCode | null
  /** minutes ago that it began, and how long it lasted */
  ago: number
  long: number
  cause: NetCause | null
}
const PAST: Fault[] = [
  { line: null, ago: 31, long: 2, cause: null },
  { line: 'wlan', ago: 338, long: 11, cause: 'router' },
  { line: 'wlan', ago: 833, long: 5, cause: 'provider' },
  { line: 'intranet', ago: 3 * 1440 + 200, long: 25, cause: 'server' },
  { line: 'wlan', ago: 5 * 1440 + 90, long: 42, cause: 'provider' },
  { line: 'wlan', ago: 9 * 1440 + 400, long: 190, cause: 'provider' },
  { line: 'lan', ago: 12 * 1440 + 300, long: 38, cause: 'provider' },
  { line: 'intranet', ago: 12 * 1440 + 300, long: 38, cause: 'provider' },
  { line: null, ago: 20 * 1440 + 100, long: 14, cause: null },
]
const DETOUR = { ago: 2 * 1440 + 500, long: 46 }

const shown = () => localStorage.getItem(KEY)
function faults(): Fault[] {
  if (shown() === 'wlan-down') return [{ line: 'wlan', ago: 17, long: 17, cause: 'provider' }, ...PAST]
  if (shown() === 'lan-down')
    return [
      { line: 'lan', ago: 9, long: 9, cause: 'router' },
      { line: 'intranet', ago: 9, long: 9, cause: 'router' },
      ...PAST,
    ]
  return PAST
}

const LENGTH: Record<NetPeriod, number> = { '24h': DAY, '7d': 7 * DAY, '30d': 30 * DAY }
const DELAY: Record<NetPeriod, number> = { '24h': 15, '7d': 120, '30d': 480 }
const SPEED: Record<NetPeriod, number> = { '24h': 30, '7d': 240, '30d': 1440 }
const BASE: Record<NetLineCode, { delay: number; down: number; up: number }> = {
  lan: { delay: 5, down: 17, up: 19 },
  wlan: { delay: 640, down: 21, up: 27 },
  intranet: { delay: 24, down: 0, up: 0 },
}

function lineOf(code: NetLineCode, period: NetPeriod, from: number, to: number, end: number): NetLine {
  const empty = code === 'intranet' && shown() === 'intranet-not-set'
  const mine = empty ? [] : faults().filter((f) => f.line === code || f.line === null)
  const runs: NetRun[] = mine
    .map((f) => ({
      kind: f.line ? ('down' as const) : ('off' as const),
      a: Math.max(from, end - f.ago * MIN),
      b: Math.min(to, end - (f.ago - f.long) * MIN),
      cause: f.cause,
    }))
    .filter((r) => r.b > r.a)
    .sort((x, y) => x.a - y.a)
    .map((r) => ({ kind: r.kind, from: iso(r.a), to: iso(r.b), cause: r.cause }))
  const within = (kind: NetRun['kind'], a: number, b: number) =>
    runs
      .filter((r) => r.kind === kind)
      .reduce((n, r) => n + Math.max(0, Math.min(b, Date.parse(r.to)) - Math.max(a, Date.parse(r.from))), 0) /
    MIN
  const measured = (a: number, b: number) => (empty ? 0 : (b - a) / MIN - within('off', a, b))
  const up = (a: number, b: number) => measured(a, b) - within('down', a, b)
  const down = mine.find((f) => f.line && f.ago === f.long)
  const last = mine.find((f) => f.line && f.ago !== f.long)
  const base = BASE[code]
  const seed = code === 'lan' ? 1 : code === 'wlan' ? 2 : 3
  const slots = (minutes: number) => Math.ceil((to - from) / (minutes * MIN))
  const at = (i: number, minutes: number) => [
    from + i * minutes * MIN,
    Math.min(to, from + (i + 1) * minutes * MIN),
  ]

  return {
    line: code,
    state: empty ? 'none' : down ? 'down' : 'up',
    since: empty ? null : iso(end - (down ? down.ago : last ? last.ago - last.long : 40 * 1440) * MIN),
    since_exact: true,
    cause: down?.cause ?? null,
    delay_ms: empty || down ? null : base.delay,
    usual_ms: empty ? null : [base.delay * 0.8, base.delay * 1.6],
    names_ok: empty || down || code === 'intranet' ? null : true,
    measured: measured(from, to),
    up: up(from, to),
    runs,
    delays: Array.from({ length: slots(DELAY[period]) }, (_, i) => {
      const [a, b] = at(i, DELAY[period])
      return up(a!, b!) > 0 ? Math.round(base.delay * (0.8 + noise(i + seed * 97) * 0.7) * 10) / 10 : null
    }),
    ...(period === '30d' && {
      days: Array.from({ length: 30 }, (_, i) => {
        const [a, b] = at(i, 1440)
        return { day: iso(a!).slice(0, 10), measured: measured(a!, b!), up: up(a!, b!) }
      }),
    }),
    exit:
      code === 'intranet'
        ? null
        : {
            now: 'usual',
            since: null,
            other_line: code === 'lan' && end - DETOUR.ago * MIN >= from ? 1 : 0,
            other: 0,
            shared: false,
          },
    speed:
      code === 'intranet'
        ? null
        : {
            slot_minutes: SPEED[period],
            slots: Array.from({ length: slots(SPEED[period]) }, (_, i) => {
              const [a, b] = at(i, SPEED[period])
              const failed = up(a!, b!) < measured(a!, b!) * 0.5
              if (period === '24h' && within('down', a!, b!) > 10)
                return { down: null, up: null, tests: 1, failed: 1 }
              const k = (n: number) => Math.round((0.75 + noise(i * 3 + n + seed * 31) * 0.4) * 10) / 10
              return failed
                ? { down: null, up: null, tests: 1, failed: 1 }
                : {
                    down: Math.round(base.down * k(1) * 10) / 10,
                    up: Math.round(base.up * k(2) * 10) / 10,
                    tests: SPEED[period] / 30,
                    failed: 0,
                  }
            }),
            median: { down: base.down * 0.95, up: base.up * 0.95 },
            last: {
              time: iso(
                Math.floor((end - 12 * MIN) / (30 * MIN)) * 30 * MIN + (code === 'lan' ? 10 : 11) * MIN,
              ),
              down: base.down,
              up: base.up,
              failed: null,
            },
          },
  }
}

export function network(period: NetPeriod, now: number): NetworkResponse {
  const end = Math.floor(now / MIN) * MIN
  const from = period === '30d' ? Math.floor((end - MIN) / DAY) * DAY - 29 * DAY : end - LENGTH[period]
  const events: NetEvent[] = faults()
    .filter((f) => !(f.line === 'intranet' && shown() === 'intranet-not-set'))
    .map((f) => ({
      kind: f.line ? ('down' as const) : ('off' as const),
      line: f.line,
      from: iso(end - f.ago * MIN),
      to: f.ago === f.long ? null : iso(end - (f.ago - f.long) * MIN),
      minutes: f.long,
      ...(f.line && { cause: f.cause }),
    }))
  events.push({
    kind: 'exit',
    line: 'lan',
    from: iso(end - DETOUR.ago * MIN),
    to: iso(end - (DETOUR.ago - DETOUR.long) * MIN),
    minutes: DETOUR.long,
    through: 'other_line',
  })
  const seen = events
    .filter((e) => Date.parse(e.from) >= from)
    .sort((a, b) => Date.parse(b.from) - Date.parse(a.from))

  // Reports go out every half hour; one of each period wasn't sent.
  const width = period === '24h' ? 30 : period === '7d' ? 240 : 1440
  const count = Math.ceil((end - from) / (width * MIN))
  const lost = Math.floor(count * 0.55)
  const each = (width / 30) * 2
  const half = Math.floor((end - 5 * MIN) / (30 * MIN)) * 30 * MIN
  return {
    as_of: iso(now),
    period,
    from: iso(from),
    to: iso(end),
    measuring_since: iso(end - 40 * DAY),
    lines: (['lan', 'wlan', 'intranet'] as const).map((c) => lineOf(c, period, from, end, end)),
    aftn: {
      system: 'WIDN-CAT3',
      sender: 'CDP1',
      state: 'sending',
      since: null,
      last: iso(half - MIN),
      next: iso(half + 30 * MIN),
      sent: count * each - 1,
      not_sent: 1,
      unknown: 0,
      slot_minutes: width,
      slots: Array.from({ length: count }, (_, i) => ({
        sent: i === lost ? each - 1 : each,
        not_sent: i === lost ? 1 : 0,
        unknown: 0,
      })),
      missed: [{ at: iso(from + lost * width * MIN + 28 * MIN), type: 'metreport' }],
      runs: [],
      alarm_since: iso(end - 80 * DAY),
    },
    events: seen,
    events_total: seen.length,
  }
}

const SEVERITY = { lan: 'critical', intranet: 'critical', wlan: 'major' } as const
export function networkProblems(now: number): Problem[] {
  return network('24h', now)
    .lines.filter((l) => l.state === 'down')
    .map((l) => ({
      code: `net_${l.line}_down`,
      severity: SEVERITY[l.line],
      link: '/network',
      params: { line: l.line, since: l.since!, cause: l.cause! },
    }))
}
