// WIDB (AWOS CAT.I Tambelan) in sample-data mode, for the screens of docs/design/tambelan.md. Its minutes are real:
// widb-sample.json is built from WIDB's own one-minute files (1 Sep – 10 Dec 2026) with the same rules as WIDN
// (PRD §7.3.1), and its reports from its METAR and MET REPORT logs. Which periods had no connection is ASSUMED
// (NO_CONTACT below): SIMOLA wasn't fetching then, so the files can't say. A cause changes no figure.
import type {
  ActiveAlarms,
  AlarmPage,
  Assets,
  Availability,
  KpiResponse,
  LatestReports,
  MatrixBucket,
  MatrixCell,
  MatrixResponse,
  MatrixRow,
  MinutesResponse,
  Outage,
  OutageCause,
  OutagesResponse,
  Problem,
  ReportDay,
  ReportEntry,
  ReportSearch,
  ReportType,
  StatusResponse,
  SystemInfo,
  SystemSummary,
} from '@/api/types'
import sample from './widb-sample.json'

const DAY = 86_400_000
const MIN = 60_000
const GRACE = 3
export const CODE = 'WIDB-CAT1'
const SITE = '21'
const n = (en: string, id: string) => ({ en, id })
const COMPS = ['DCP', 'ATRH', 'BARO', 'ANEM', 'RAIN', 'SOLR'] as const
type Comp = (typeof COMPS)[number]
const NAMES: Record<Comp, string> = {
  DCP: 'Data Collection Platform',
  ATRH: 'Air Temperature & Humidity',
  BARO: 'Barometer',
  ANEM: 'Anemometer',
  RAIN: 'Rain Gauge',
  SOLR: 'Solar Radiation Sensor',
}
const FIELDS: Record<Comp, string[]> = {
  DCP: [],
  ATRH: ['TEMP', 'DEWP', 'RH'],
  BARO: ['QNH', 'DA'],
  ANEM: ['WS', 'WD', 'WGS', 'WGD'],
  RAIN: ['RA'],
  SOLR: ['SOL'],
}
const MANDATORY: Record<Comp, string[]> = {
  DCP: [],
  ATRH: ['TEMP', 'RH'],
  BARO: ['QNH'],
  ANEM: ['WS', 'WD'],
  RAIN: ['RA'],
  SOLR: ['SOL'],
}
const FIELD_INFO: [string, string | null, string][] = [
  ['TEMP', '°C', 'Air temperature'],
  ['DEWP', '°C', 'Dew point'],
  ['RH', '%', 'Relative humidity'],
  ['QNH', 'hPa', 'QNH'],
  ['DA', 'ft', 'Density altitude'],
  ['WS', 'kt', 'Wind speed'],
  ['WD', '°', 'Wind direction'],
  ['WGS', 'kt', 'Gust speed'],
  ['WGD', '°', 'Gust direction'],
  ['RA', 'mm', 'Rain since the full hour'],
  ['SOL', 'W/m²', 'Solar radiation'],
]
// The sample starts where the files do; production starts on 1 May 2025 [D:WIDB-T10].
const COVERAGE = Date.parse(`${sample.first_day}T00:00:00Z`)

export const SYSTEM: SystemInfo = {
  code: CODE,
  type: 'AWOS_CAT1',
  kpi_profile: 'sla_ola',
  name: n('AWOS CAT.I WIDB', 'AWOS Kat. I WIDB'),
  icao: 'WIDB',
  coverage_start: new Date(COVERAGE).toISOString(),
  cdps: [{ code: 'CDP1', preference: 1 }],
  sites: [
    {
      code: 'RWY21',
      station_code: SITE,
      slug: SITE,
      name: n('Runway 21', 'Runway 21'),
      components: COMPS.map((type) => ({
        type,
        is_dcp: type === 'DCP',
        name: n(NAMES[type], NAMES[type]),
        fields: FIELDS[type],
        mandatory: MANDATORY[type],
        in_service_from: null,
        in_service_to: null,
      })),
    },
  ],
  fields: Object.fromEntries(
    FIELD_INFO.map(([c, unit, name]) => [c, { unit, type: 'numeric' as const, name: n(name, name) }]),
  ),
  source: 'fetch',
  aftn: false,
}

// ---- assumed periods without connection (estimates: they change no figure) ----------------------
/**
 * 11–13 Sep: the 46-hour stop, taken as a power cut (no connection, no data). 28 Oct: connection lost at 14:20 and
 * lines until 15:00, so Starlink first and the electricity after it. 7 Dec: no connection for 2 h 35 min while the
 * AWOS kept logging, so Starlink only. Every other gap is taken as "connection, but no data": DCP or sensors.
 */
const NO_CONTACT: [number, number][] = [
  [Date.parse('2026-09-11T04:44:00Z'), Date.parse('2026-09-13T03:09:00Z')],
  [Date.parse('2026-10-28T14:20:00Z'), Date.parse('2026-10-28T15:06:00Z')],
  [Date.parse('2026-12-07T06:10:00Z'), Date.parse('2026-12-07T08:45:00Z')],
]

/** "offline": the screens with no connection since 2 h 10 min ago (sessionStorage simola.sample.widb). */
function offline(): boolean {
  try {
    return sessionStorage.getItem('simola.sample.widb') === 'offline'
  } catch {
    return false
  }
}
const DATA_END = Date.parse(sample.fetched_at)
const floorMin = (t: number) => Math.floor(t / MIN) * MIN
/** The end of what SIMOLA has fetched. */
function lastFetch(now: number): number {
  return offline() ? Math.min(DATA_END, floorMin(now) - 130 * MIN) : DATA_END
}
/** Evaluation stops at now − G, and at the last fetch (FR-KPI-003, D:WIDB-P1). */
const evalEnd = (now: number) => Math.min(floorMin(now) - GRACE * MIN, lastFetch(now))
/** Minutes after the last fetch, while there's no connection: waiting for data. */
const waitEnd = (now: number) => (offline() ? floorMin(now) - GRACE * MIN : evalEnd(now))

// ---- the real minutes ----------------------------------------------------------------------------
type Scope = 'sla' | Comp
const days = sample.days as Record<string, Record<Scope, string>>
const cache = new Map<string, { codes: string; fields: string[] }>()
/** One day's codes for a scope as stored (v, f, n), and the missing fields of each "f" minute. */
function stored(day: string, scope: Scope): { codes: string; fields: string[] } {
  const key = `${day}|${scope}`
  const hit = cache.get(key)
  if (hit) return hit
  let codes = ''
  const fields: string[] = []
  for (const tok of (days[day]?.[scope] ?? '').split(' ')) {
    const m = tok.match(/^([vfn])(\d+)(?::(.*))?$/)
    if (!m) continue
    const len = Number(m[2])
    codes += m[1]!.repeat(len)
    for (let i = 0; i < len; i++) fields.push((m[3] ?? '').split('.').filter(Boolean).join(','))
  }
  const out = { codes, fields }
  cache.set(key, out)
  return out
}
/** A day's codes as the API would answer now: u outside coverage or not yet due, w waiting for data. */
function dayCodes(dayStart: number, scope: Scope, now: number): string {
  const s = stored(new Date(dayStart).toISOString().slice(0, 10), scope).codes
  const end = evalEnd(now)
  const wait = waitEnd(now)
  let out = ''
  for (let i = 0; i < 1440; i++) {
    const t = dayStart + i * MIN
    if (t < COVERAGE) out += 'u'
    else if (t < end) out += s[i] ?? 'n'
    else if (t < wait) out += 'w'
    else out += 'u'
  }
  return out
}
const scopeOf = (scope: string): Scope =>
  scope === 'sla' || scope.startsWith('cdp:') ? 'sla' : ((scope.split(':')[2] ?? 'DCP') as Comp)

function counts(scope: Scope, dayStart: number, now: number): [number, number, number] {
  const c = dayCodes(dayStart, scope, now)
  let v = 0
  let e = 0
  let w = 0
  for (const ch of c) {
    if (ch === 'v') v++
    if (ch === 'v' || ch === 'f' || ch === 'n') e++
    if (ch === 'w') w++
  }
  return [v, e, w]
}
const avail = (v: number, e: number): Availability => ({
  valid: v,
  expected: e,
  missing: e - v,
  pct: e ? Math.round((v / e) * 10000) / 100 : null,
})
function periodDays(from: number, to: number): number[] {
  const out: number[] = []
  for (let d = Math.floor(from / DAY) * DAY; d < to; d += DAY) out.push(d)
  return out
}
function sum(scope: Scope, ds: number[], now: number): [number, number] {
  let v = 0
  let e = 0
  for (const d of ds) {
    const [a, b] = counts(scope, d, now)
    v += a
    e += b
  }
  return [v, e]
}
function siteSum(ds: number[], now: number): [number, number] {
  return COMPS.reduce<[number, number]>(
    (acc, c) => {
      const [v, e] = sum(c, ds, now)
      return [acc[0] + v, acc[1] + e]
    },
    [0, 0],
  )
}
const waiting = (ds: number[], now: number) => ds.reduce((n, d) => n + counts('sla', d, now)[2], 0)

function periodOf(from: number, to: number, now: number) {
  const end = evalEnd(now)
  return {
    from: new Date(from).toISOString(),
    to: new Date(to).toISOString(),
    evaluated_from: new Date(Math.max(from, COVERAGE)).toISOString(),
    evaluated_to: new Date(Math.min(to, end)).toISOString(),
    as_of: new Date(Math.min(now, end)).toISOString(),
    open: to > floorMin(now) - GRACE * MIN,
  }
}

export function kpis(from: number, to: number, now: number): KpiResponse {
  const ds = periodDays(from, to)
  const site = avail(...siteSum(ds, now))
  const [sv, se] = sum('sla', ds, now)
  // probes through SIMOLA's Tailscale (D:WIDB-P3): every minute reachable while connected, none since the last fetch
  const w = waiting(ds, now)
  const sampled = se + w
  return {
    system: CODE,
    period: {
      ...periodOf(from, to, now),
      coverage_start: SYSTEM.coverage_start,
      waiting_minutes: w,
    },
    sla: avail(sv, se),
    cdps: [
      {
        code: 'CDP1',
        uptime: avail(sv, se),
        reachability: {
          reachable: se,
          sampled,
          pct: sampled ? Math.round((se / sampled) * 10000) / 100 : null,
          probe_coverage_pct: sampled ? 100 : null,
          legacy_minutes: 0,
        },
      },
    ],
    sites: [
      {
        code: 'RWY21',
        slug: SITE,
        availability: site,
        components: COMPS.map((c) => ({
          type: c,
          is_dcp: c === 'DCP',
          availability: avail(...sum(c, ds, now)),
        })),
      },
    ],
    ola: { pct: site.pct },
    pooled: site,
  }
}

function bucketStart(t: number, bucket: MatrixBucket): number {
  const d = new Date(t)
  if (bucket === 'day') return t
  if (bucket === 'week') return t - ((d.getUTCDay() + 6) % 7) * DAY
  return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1)
}

export function matrix(from: number, to: number, bucket: MatrixBucket, now: number): MatrixResponse {
  const ds = periodDays(from, to)
  const groups = new Map<number, number[]>()
  for (const d of ds) {
    const b = Math.max(bucketStart(d, bucket), from)
    groups.set(b, [...(groups.get(b) ?? []), d])
  }
  const buckets = [...groups.entries()]
  const iso = (t: number) => new Date(t).toISOString().slice(0, 10)
  const cell =
    (fn: (x: number[]) => [number, number]) =>
    (x: number[]): MatrixCell =>
      avail(...fn(x))
  const row = (
    key: string,
    kind: MatrixRow['kind'],
    f: (x: number[]) => MatrixCell,
    meta: Partial<MatrixRow> = {},
  ): MatrixRow => ({ key, kind, ...meta, cells: buckets.map(([, x]) => f(x)), total: f(ds) })
  const p = periodOf(from, to, now)
  return {
    system: CODE,
    period: { from: p.from, to: p.to, evaluated_to: p.evaluated_to, as_of: p.as_of, open: p.open },
    bucket,
    buckets: buckets.map(([b, x]) => ({ start: iso(b), end: iso(x[x.length - 1]! + DAY) })),
    rows: [
      row(
        'sla',
        'sla',
        cell((x) => sum('sla', x, now)),
      ),
      row(
        'cdp:CDP1',
        'cdp',
        cell((x) => sum('sla', x, now)),
        { cdp: 'CDP1' },
      ),
      row('ola', 'ola', (x) => ({ pct: avail(...siteSum(x, now)).pct })),
      row(
        `site:${SITE}`,
        'site',
        cell((x) => siteSum(x, now)),
        { site: SITE },
      ),
      ...COMPS.map((c) =>
        row(
          `component:${SITE}:${c}`,
          'component',
          cell((x) => sum(c, x, now)),
          {
            site: SITE,
            type: c,
            is_dcp: c === 'DCP',
          },
        ),
      ),
    ],
  }
}

export function minutes(day: string, scope: string, now: number): MinutesResponse {
  const start = Date.parse(`${day}T00:00:00Z`)
  const codes = dayCodes(start, scopeOf(scope), now)
  const intervals: MinutesResponse['intervals'] = []
  for (let i = 0; i < codes.length;) {
    const c = codes[i]!
    let j = i
    while (codes[j] === c) j++
    if (c === 'f' || c === 'n')
      intervals.push({
        start: new Date(start + i * MIN).toISOString(),
        end: new Date(start + j * MIN).toISOString(),
        minutes: j - i,
        cause: c === 'f' ? 'field_missing' : 'no_data',
      })
    i = j
  }
  intervals.sort((a, b) => b.minutes - a.minutes)
  const valid = [...codes].filter((c) => c === 'v').length
  const expected = [...codes].filter((c) => c === 'v' || c === 'f' || c === 'n').length
  return { scope, day, codes, valid, expected, intervals }
}

// ---- outage breakdown with the gap causes (FR-KPI-009, FR-ING-017) --------------------------------
const inNoContact = (t: number) => NO_CONTACT.some(([a, b]) => t >= a && t < b)

export function outages(
  from: number,
  to: number,
  scope: string,
  now: number,
  limit: number,
): OutagesResponse {
  const members: { s: Scope; comp?: Comp }[] =
    scope === 'ola' || scope.startsWith('site:')
      ? COMPS.map((c) => ({ s: c, comp: c }))
      : scope.startsWith('component:')
        ? [{ s: scopeOf(scope), comp: scopeOf(scope) as Comp }]
        : [{ s: 'sla' }]
  const ds = periodDays(from, to)
  const groups = new Map<
    string,
    Outage & { members: { site: string; component: string; fields?: string[] }[] }
  >()
  const byCause = Object.fromEntries(
    (
      [
        'cdp_no_data',
        'no_record',
        'field_missing',
        'flagged',
        'detection',
        'power_down',
        'dcp_down',
        'link_down',
      ] as OutageCause[]
    ).map((c) => [c, 0]),
  ) as Record<OutageCause, number>
  const end = evalEnd(now)
  let valid = 0
  let expected = 0
  for (const { s, comp } of members) {
    // one string over the whole period, so a gap across midnight is one interval
    let codes = ''
    let fields: string[] = []
    for (const d of ds) {
      codes += dayCodes(d, s, now)
      const f = stored(new Date(d).toISOString().slice(0, 10), s).fields
      fields = fields.concat(Array.from({ length: 1440 }, (_, k) => f[k] ?? ''))
      const [v, e] = counts(s, d, now)
      valid += v
      expected += e
    }
    const t0 = ds[0] ?? from
    for (let i = 0; i < codes.length;) {
      const c = codes[i]!
      if (c !== 'f' && c !== 'n') {
        i++
        continue
      }
      // a gap is split where the connection changes: no connection = a power cut or the CDP stopped
      const cause: OutageCause =
        c === 'f' ? 'field_missing' : inNoContact(t0 + i * MIN) ? 'power_down' : 'dcp_down'
      let j = i
      while (
        codes[j] === c &&
        (c === 'f' ? fields[j] === fields[i] : inNoContact(t0 + j * MIN) === (cause === 'power_down'))
      )
        j++
      const start = t0 + i * MIN
      const stop = t0 + j * MIN
      const key = `${start}|${stop}|${cause}`
      const g = groups.get(key) ?? {
        start: new Date(start).toISOString(),
        end: new Date(stop).toISOString(),
        minutes: j - i,
        cause,
        lost_minutes: 0,
        ongoing: stop >= end && to > end,
        members: [],
      }
      g.lost_minutes += j - i
      if (comp)
        g.members.push({
          site: SITE,
          component: comp,
          ...(cause === 'field_missing' ? { fields: fields[i] ? fields[i]!.split(',') : [] } : {}),
        })
      groups.set(key, g)
      byCause[cause] += j - i
      i = j
    }
  }
  // periods without connection whose data arrived later: Starlink, no minute lost
  for (const [a, b] of NO_CONTACT) {
    if (b <= from || a >= to) continue
    const sla = ds.map((d) => dayCodes(d, 'sla', now)).join('')
    const t0 = ds[0] ?? from
    for (let t = Math.max(a, from); t < Math.min(b, to);) {
      if (sla[(t - t0) / MIN] !== 'v') {
        t += MIN
        continue
      }
      let u = t
      while (u < Math.min(b, to) && sla[(u - t0) / MIN] === 'v') u += MIN
      groups.set(`${t}|${u}|link_down`, {
        start: new Date(t).toISOString(),
        end: new Date(u).toISOString(),
        minutes: (u - t) / MIN,
        cause: 'link_down',
        lost_minutes: 0,
        ongoing: false,
        members: [],
      })
      t = u
    }
  }
  const list = [...groups.values()].sort(
    (a, b) => b.minutes - a.minutes || Date.parse(a.start) - Date.parse(b.start),
  )
  const lostOnes = list.filter((g) => g.cause !== 'link_down').length
  return {
    system: CODE,
    scope,
    period: periodOf(from, to, now),
    availability: avail(valid, expected),
    by_cause: byCause,
    intervals_total: lostOnes,
    truncated: list.length > limit,
    intervals: list
      .slice(0, limit)
      .map(({ members: m, ...o }) => (m.length ? { ...o, components: m } : (o as Outage))),
  }
}

// ---- live status, problems, the dashboard -----------------------------------------------------------
function lastValid(scope: Scope, now: number): number | null {
  const end = evalEnd(now)
  for (let d = Math.floor((end - 1) / DAY) * DAY; d >= COVERAGE; d -= DAY) {
    const c = dayCodes(d, scope, now)
    const i = c.lastIndexOf('v')
    if (i >= 0) return d + i * MIN
  }
  return null
}

export function status(now: number): StatusResponse {
  const lost = offline()
  const fetched = lastFetch(now)
  const last = lastValid('sla', now)
  const iso = (t: number | null) => (t === null ? null : new Date(t).toISOString())
  const end = evalEnd(now)
  const lastMinute = (c: Comp) =>
    dayCodes(Math.floor((end - 1) / DAY) * DAY, c, now)[Math.floor(((end - 1) % DAY) / MIN)]
  const STATUS = { v: 'valid', f: 'field_missing', n: 'no_data' } as const
  const comps = COMPS.map((c) => ({
    type: c,
    is_dcp: c === 'DCP',
    status: lost ? ('unknown' as const) : (STATUS[lastMinute(c) as 'v' | 'f' | 'n'] ?? 'unknown'),
    last_valid_minute: iso(lastValid(c, now)),
  }))
  return {
    generated_at: new Date(now).toISOString(),
    grace_minutes: GRACE,
    ingestion_stale: lost,
    ingestion: [
      {
        cdp: 'CDP1',
        available: !lost,
        stale: lost,
        lag_min: Math.round((now - fetched) / 6_000) / 10,
        last_record_time: iso(last),
      },
    ],
    cdps: [
      {
        code: 'CDP1',
        data_flow: lost ? 'unknown' : 'producing',
        last_data_minute: iso(last),
        reachability: lost ? 'unreachable' : 'reachable',
        rtt_ms: lost ? null : 41,
        contact: { state: lost ? 'lost' : 'ok', since: lost ? iso(fetched) : null, last_fetch: iso(fetched) },
      },
    ],
    sites: [
      {
        code: 'RWY21',
        slug: SITE,
        last_data_minute: iso(last),
        no_data: false,
        components_online: comps.filter((c) => c.status === 'valid').length,
        components_total: comps.length,
        components: comps,
      },
    ],
    last_data_minute: iso(last),
  }
}

/** No connection (D:WIDB-T9): shown on WIDB's screens after 15 min; a Problems item after 1 h, Critical after 24 h. */
export function problems(now: number, signedIn = false): Problem[] {
  // its six components were due on 2 February 2026: one item, for signed-in users (D:LAIK)
  const calibration: Problem[] = signedIn
    ? [
        {
          code: 'calibrations_overdue',
          severity: 'minor',
          link: `/systems/${CODE}/sites/${SITE}`,
          params: { n: 6, due: '2026-02-02' },
        },
      ]
    : []
  const since = lastFetch(now)
  const age = now - since
  if (!offline() || age < 60 * MIN) return calibration
  return [
    {
      code: 'no_connection',
      severity: age >= DAY ? 'critical' : 'major',
      link: `/systems/${CODE}`,
      params: { system: 'WIDB', since: new Date(since).toISOString() },
    },
    ...calibration,
  ]
}

export function summary(now: number): SystemSummary {
  const d = new Date(now)
  const month = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1)
  const today = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate())
  const m = kpis(month, now, now)
  return {
    code: CODE,
    type: SYSTEM.type,
    name: SYSTEM.name,
    icao: SYSTEM.icao,
    sla_today: kpis(today, now, now).sla,
    sla_month: m.sla,
    ola_month: { pct: m.ola.pct },
    problems: problems(now).length,
    last_data_minute: status(now).last_data_minute,
  }
}

// ---- reports: as the AWOS logged them, no AFTN status (D:WIDB-T2, T3) ------------------------------
const KINDS = ['MET REPORT', 'SPECIAL', 'METAR', 'SPECI']
const entries = (type: 'metar' | 'metreport', now: number): ReportEntry[] =>
  (sample.reports[type] as { logged_at: string; text: string; notes: string[] }[])
    .map((r, i) => ({
      id: (type === 'metar' ? 1 : 2) * 100_000 + i,
      type,
      kind: KINDS.find((k) => r.text.startsWith(`${k} `)) ?? type.toUpperCase(),
      logged_at: r.logged_at,
      text: r.text,
      notes: r.notes.filter((x) => x !== SITE),
      runway: r.notes.includes(SITE) ? SITE : null,
      bulletin: null,
      cdps: ['CDP1'],
    }))
    .filter((r) => Date.parse(r.logged_at) < lastFetch(now))

export function latestReports(now: number): LatestReports {
  return {
    metar: entries('metar', now).reverse().slice(0, 12),
    metreport: entries('metreport', now).reverse().slice(0, 12),
    taf: [],
  }
}

export function reportDay(now: number, day: string, type: ReportType): ReportDay {
  const of = (t: 'metar' | 'metreport') => entries(t, now).filter((r) => r.logged_at.startsWith(day))
  return {
    day,
    type,
    counts: { metar: of('metar').length, metreport: of('metreport').length, taf: 0 },
    reports: type === 'taf' ? [] : of(type),
  }
}

export function reportSearch(now: number, q: URLSearchParams): ReportSearch {
  const type = (q.get('type') ?? 'metar') as ReportType
  const text = (q.get('q') ?? '').trim().toUpperCase()
  const hits =
    type === 'taf'
      ? []
      : entries(type, now)
          .filter((r) => !text || r.text.includes(text))
          .reverse()
  return { total: hits.length, reports: hits.slice(0, 50) }
}

// ---- what WIDB has none of in this sample ---------------------------------------------------------
/** Station records: entered by an Admin after the build (FR-REG-004/005); none in the sample. */
export const assets = (): Assets => ({
  station: {
    name: SYSTEM.name,
    icao: 'WIDB',
    wmo_number: null,
    airport_name: null,
    lat: null,
    lon: null,
    elevation_m: null,
    procurement_year: null,
    notes: null,
  },
  sites: [],
  components: [],
})
export const noAlarms = (): ActiveAlarms => ({ window_hours: 24, active: [], not_cleared: [] })
export const noAlarmHistory = (): AlarmPage => ({ total: 0, events: [], per_day: [] })
