// AWS Digi in sample-data mode, for the screens of docs/design/aws-digi.md. Its minutes and daily values are real:
// digi-sample.json is built from the AWS Digi server's own history files with the rules of PRD v2.3 (the server
// counted as the system's only CDP, the logger as its DCP, 8 sensors by their mandatory fields; FR-DSH-014 for the
// daily values). Which periods had no connection is ASSUMED (NO_CONTACT below): SIMOLA wasn't fetching then, so the
// files can't say. A cause changes no figure.
import type {
  ActiveAlarms,
  AlarmPage,
  Assets,
  Availability,
  DailyNumbers,
  DailyValuesResponse,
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
  SeriesField,
  SeriesResponse,
  StatusResponse,
  SystemInfo,
  SystemSummary,
  WindSummary,
} from '@/api/types'
import sample from './digi-sample.json'

const DAY = 86_400_000
const MIN = 60_000
const GRACE = 3
export const CODE = 'DIGI-AWS'
const SITE = 'digi'
const n = (en: string, id: string) => ({ en, id })
const COMPS = ['LOGGER', 'ATRH', 'BARO', 'ANEM', 'RAIN', 'SOLR', 'EVLEVEL', 'EVTEMP', 'EVWIND'] as const
type Comp = (typeof COMPS)[number]
// Sensor names stay in English in both languages (FR-L10N-001). ATRH, BARO, ANEM, RAIN and SOLR are the AWOS's
// component types, with their names (Product Owner, 2026-12-11); the logger and the pan's three are AWS Digi's own.
const NAMES: Record<Comp, string> = {
  LOGGER: 'Logger',
  ATRH: 'Air Temperature & Humidity',
  BARO: 'Barometer',
  ANEM: 'Anemometer',
  RAIN: 'Rain Gauge',
  SOLR: 'Solar Radiation Sensor',
  EVLEVEL: 'Evaporation Pan Level Sensor',
  EVTEMP: 'Evaporation Pan Water Thermometer',
  EVWIND: 'Evaporation Pan Anemometer',
}
// PRD §9.2.2 [D:DIGI-D3]: one 1-minute field per measured value; the logger follows the DCP rule.
const MANDATORY: Record<Comp, string[]> = {
  LOGGER: [],
  ATRH: ['temperature_avg_60', 'humidity_avg_60'],
  BARO: ['pressure_avg_60'],
  // one 10 m ultrasonic anemometer measures both (Product Owner, 2026-12-11)
  ANEM: ['wind_speed_avg_60', 'wind_direction_prevailing_60'],
  RAIN: ['precipitation_accum_3600'],
  SOLR: ['solar_radiation_avg_60'],
  EVLEVEL: ['ev_water_level_avg_60'],
  EVTEMP: ['ev_water_temperature_avg_60'],
  EVWIND: ['ev_wind_speed_avg_60'],
}
const FIELD_INFO: [string, string | null, string][] = [
  ['temperature_avg_60', '°C', 'Air temperature'],
  ['humidity_avg_60', '%', 'Relative humidity'],
  ['pressure_avg_60', 'hPa', 'Pressure'],
  ['wind_speed_avg_60', 'm/s', 'Wind speed'],
  ['wind_direction_prevailing_60', '°', 'Wind direction'],
  ['precipitation_accum_3600', 'mm', 'Rain, last hour'],
  ['solar_radiation_avg_60', 'W/m²', 'Solar radiation'],
  // the pan's level unit is still to be confirmed by the station (design note Q3)
  ['ev_water_level_avg_60', null, 'Pan water level'],
  ['ev_water_temperature_avg_60', '°C', 'Pan water temperature'],
  ['ev_wind_speed_avg_60', 'm/s', 'Pan wind speed'],
]
// The sample starts where the downloaded files do; production starts on 1 August 2024 [D:DIGI-D9].
const COVERAGE = Date.parse(`${sample.first_day}T00:00:00Z`)

export const SYSTEM: SystemInfo = {
  code: CODE,
  type: 'AWS',
  kpi_profile: 'sla_ola',
  name: n('AWS Digi', 'AWS Digi'),
  icao: null,
  coverage_start: new Date(COVERAGE).toISOString(),
  cdps: [{ code: 'SERVER', preference: 1 }],
  sites: [
    {
      code: 'DIGI',
      station_code: 'DIGI',
      slug: SITE,
      // the station names it (design note Q2); until then "AWS Digi"
      name: n('AWS Digi', 'AWS Digi'),
      components: COMPS.map((type) => ({
        type,
        is_dcp: type === 'LOGGER',
        name: n(NAMES[type], NAMES[type]),
        fields: MANDATORY[type],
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
  logs: false,
}

// ---- assumed periods without connection (estimates: they change no figure) ----------------------
/**
 * 4 Dec 20:16–20:35: the server's file was cut off mid-write and its software started again at 20:34, so SIMOLA
 * would have had no connection and found no rows: a power cut or the server stopped. 10 Dec 06:05–06:47: an
 * ILLUSTRATION of a station LAN fault (no such event is known): no connection while the server kept writing, so
 * nothing lost. Every other minute without a row would be "the logger or its link to the server".
 */
const NO_CONTACT: [number, number][] = [
  [Date.parse('2026-12-04T20:16:00Z'), Date.parse('2026-12-04T20:35:00Z')],
  [Date.parse('2026-12-10T06:05:00Z'), Date.parse('2026-12-10T06:47:00Z')],
]

/** "offline" or "signin": the screens with no connection, or a refused sign-in, since 2 h 10 min ago
 * (sessionStorage simola.sample.digi). */
function mode(): 'offline' | 'signin' | null {
  try {
    const m = sessionStorage.getItem('simola.sample.digi')
    return m === 'offline' || m === 'signin' ? m : null
  } catch {
    return null
  }
}
// the last minute fetched is the one before the fetch's minute: a row appears a few seconds after its minute
const DATA_END = Math.floor(Date.parse(sample.fetched_at) / 60_000) * 60_000
const floorMin = (t: number) => Math.floor(t / MIN) * MIN
/** The end of what SIMOLA has fetched. */
function lastFetch(now: number): number {
  return mode() ? Math.min(DATA_END, floorMin(now) - 130 * MIN) : DATA_END
}
/** Evaluation stops at now − G, and at the last fetch (FR-KPI-003). */
const evalEnd = (now: number) => Math.min(floorMin(now) - GRACE * MIN, lastFetch(now))
/** Minutes after the last fetch, while there's no connection: waiting for data. */
const waitEnd = (now: number) => (mode() ? floorMin(now) - GRACE * MIN : evalEnd(now))

// ---- the real minutes ----------------------------------------------------------------------------
type Scope = 'sla' | Comp
type Stored = 'empty' | Scope
const days = sample.days as Record<string, Record<Stored, string>>
const cache = new Map<string, { codes: string; fields: string[] }>()
/** One day's codes for a scope as stored (v, f, n; e/- for rows with every value empty), and the missing fields. */
function stored(day: string, scope: Stored): { codes: string; fields: string[] } {
  const key = `${day}|${scope}`
  const hit = cache.get(key)
  if (hit) return hit
  let codes = ''
  const fields: string[] = []
  for (const tok of (days[day]?.[scope] ?? '').split(' ')) {
    const m = tok.match(/^([vfne-])(\d+)(?::(.*))?$/)
    if (!m) continue
    const len = Number(m[2])
    codes += m[1]!.repeat(len)
    for (let i = 0; i < len; i++) fields.push((m[3] ?? '').split('.').filter(Boolean).join(','))
  }
  const out = { codes, fields }
  cache.set(key, out)
  return out
}
const isoDay = (t: number) => new Date(t).toISOString().slice(0, 10)
/** A day's codes as the API would answer now: u outside coverage, not downloaded or not yet due; w waiting. */
function dayCodes(dayStart: number, scope: Scope, now: number): string {
  const day = isoDay(dayStart)
  const s = stored(day, scope).codes
  const have = day in days
  const end = evalEnd(now)
  const wait = waitEnd(now)
  let out = ''
  for (let i = 0; i < 1440; i++) {
    const t = dayStart + i * MIN
    if (t < COVERAGE || !have) out += 'u'
    else if (t < end) out += s[i] ?? 'n'
    else if (t < wait) out += 'w'
    else out += 'u'
  }
  return out
}
const scopeOf = (scope: string): Scope =>
  scope === 'sla' || scope.startsWith('cdp:') ? 'sla' : ((scope.split(':')[2] ?? 'LOGGER') as Comp)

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
const waiting = (ds: number[], now: number) => ds.reduce((x, d) => x + counts('sla', d, now)[2], 0)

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
  return {
    system: CODE,
    period: {
      ...periodOf(from, to, now),
      coverage_start: SYSTEM.coverage_start,
      waiting_minutes: waiting(ds, now),
    },
    sla: avail(sv, se),
    cdps: [
      {
        code: 'SERVER',
        uptime: avail(sv, se),
        // the server is not probed [D:DIGI-P6]: "not measured"
        reachability: { reachable: 0, sampled: 0, pct: null, probe_coverage_pct: null, legacy_minutes: 0 },
      },
    ],
    sites: [
      {
        code: 'DIGI',
        slug: SITE,
        availability: site,
        components: COMPS.map((c) => ({
          type: c,
          is_dcp: c === 'LOGGER',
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
    buckets: buckets.map(([b, x]) => ({ start: isoDay(b), end: isoDay(x[x.length - 1]! + DAY) })),
    rows: [
      row(
        'sla',
        'sla',
        cell((x) => sum('sla', x, now)),
      ),
      row(
        'cdp:SERVER',
        'cdp',
        cell((x) => sum('sla', x, now)),
        { cdp: 'SERVER' },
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
          { site: SITE, type: c, is_dcp: c === 'LOGGER' },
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

// ---- outage breakdown with the AWS causes (FR-KPI-009, FR-ING-017 [D:DIGI-D6]) ------------------------
const inNoContact = (t: number) => NO_CONTACT.some(([a, b]) => t >= a && t < b)
const CAUSES: OutageCause[] = [
  'cdp_no_data',
  'no_record',
  'field_missing',
  'flagged',
  'detection',
  'power_down',
  'dcp_down',
  'link_down',
  'logger_down',
]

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
  const byCause = Object.fromEntries(CAUSES.map((c) => [c, 0])) as Record<OutageCause, number>
  const end = evalEnd(now)
  // rows whose values are all empty, over the whole period
  const empty = ds.map((d) => stored(isoDay(d), 'empty').codes.padEnd(1440, '-')).join('')
  let valid = 0
  let expected = 0
  for (const { s, comp } of members) {
    let codes = ''
    let fields: string[] = []
    for (const d of ds) {
      codes += dayCodes(d, s, now)
      const f = stored(isoDay(d), s).fields
      fields = fields.concat(Array.from({ length: 1440 }, (_, k) => f[k] ?? ''))
      const [v, e] = counts(s, d, now)
      valid += v
      expected += e
    }
    const t0 = ds[0] ?? from
    const causeAt = (k: number, c: string): OutageCause =>
      c === 'f'
        ? empty[k] === 'e'
          ? 'logger_down'
          : 'field_missing'
        : inNoContact(t0 + k * MIN)
          ? 'power_down'
          : 'dcp_down'
    for (let i = 0; i < codes.length;) {
      const c = codes[i]!
      if (c !== 'f' && c !== 'n') {
        i++
        continue
      }
      const cause = causeAt(i, c)
      let j = i
      while (codes[j] === c && causeAt(j, c) === cause && (c !== 'f' || fields[j] === fields[i])) j++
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
  // periods without connection whose rows arrived later: the LAN or the web app, nothing lost
  const sla = ds.map((d) => dayCodes(d, 'sla', now)).join('')
  const t0 = ds[0] ?? from
  for (const [a, b] of NO_CONTACT) {
    if (b <= from || a >= to) continue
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
  return {
    system: CODE,
    scope,
    period: periodOf(from, to, now),
    availability: avail(valid, expected),
    by_cause: byCause,
    intervals_total: list.filter((g) => g.cause !== 'link_down').length,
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
  const m = mode()
  const fetched = lastFetch(now)
  const last = lastValid('sla', now)
  const iso = (t: number | null) => (t === null ? null : new Date(t).toISOString())
  const end = evalEnd(now)
  const lastMinute = (c: Comp) =>
    dayCodes(Math.floor((end - 1) / DAY) * DAY, c, now)[Math.floor(((end - 1) % DAY) / MIN)]
  const STATUS = { v: 'valid', f: 'field_missing', n: 'no_data' } as const
  const comps = COMPS.map((c) => ({
    type: c,
    is_dcp: c === 'LOGGER',
    status: m ? ('unknown' as const) : (STATUS[lastMinute(c) as 'v' | 'f' | 'n'] ?? 'unknown'),
    last_valid_minute: iso(lastValid(c, now)),
  }))
  return {
    generated_at: new Date(now).toISOString(),
    grace_minutes: GRACE,
    ingestion_stale: !!m,
    ingestion: [
      {
        cdp: 'SERVER',
        available: !m,
        stale: !!m,
        lag_min: Math.round((now - fetched) / 6_000) / 10,
        last_record_time: iso(last),
      },
    ],
    cdps: [
      {
        code: 'SERVER',
        data_flow: m ? 'unknown' : 'producing',
        last_data_minute: iso(last),
        // not probed [D:DIGI-P6]
        reachability: 'unknown',
        rtt_ms: null,
        contact: {
          state: m ? 'lost' : 'ok',
          since: m ? iso(fetched) : null,
          last_fetch: iso(fetched),
          reason: m === 'signin' ? 'sign_in_refused' : null,
        },
      },
    ],
    sites: [
      {
        code: 'DIGI',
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

/** No connection, or a refused sign-in (D:DIGI-D7, D:DIGI-P7): on AWS Digi's screens after 15 min; a Problems item
 * after 1 h, Critical after 24 h. */
export function problems(now: number): Problem[] {
  const m = mode()
  if (!m) return []
  const since = lastFetch(now)
  const age = now - since
  if (age < 60 * MIN) return []
  return [
    {
      code: m === 'signin' ? 'sign_in_refused' : 'server_no_connection',
      severity: age >= DAY ? 'critical' : 'major',
      link: `/systems/${CODE}`,
      params: { system: 'AWS Digi', since: new Date(since).toISOString() },
    },
  ]
}

export function summary(now: number): SystemSummary {
  const d = new Date(now)
  const month = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1)
  const today = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate())
  const k = kpis(month, now, now)
  return {
    code: CODE,
    type: SYSTEM.type,
    name: SYSTEM.name,
    icao: SYSTEM.icao,
    sla_today: kpis(today, now, now).sla,
    sla_month: k.sla,
    ola_month: { pct: k.ola.pct },
    problems: problems(now).length,
    last_data_minute: status(now).last_data_minute,
  }
}

// ---- daily values from the minutes (FR-DSH-014 [D:DIGI-D8]) ----------------------------------------
type DailySample = {
  values: DailyNumbers
  server: DailyNumbers
  stops: { from: string; to: string; minutes: number }[]
  restarts: string[]
  not_available: DailyValuesResponse['days'][number]['not_available']
  rows: number
}
const dailies = sample.daily as Record<string, DailySample>

/** Screens with minutes confirmed as bad (D11, P9), sessionStorage simola.sample.digi.bad = 1: 1 November's
 * thermohygrometer fault (01:07–02:07 UTC, 61 minutes), 05:00–05:30 of 9 December's solar radiation sensor and
 * 06:00–06:30 of 10 December's rain gauge, as if an Admin had flagged them. The values without those minutes come from
 * the backend's own code. */
function badSample(): boolean {
  try {
    return sessionStorage.getItem('simola.sample.digi.bad') === '1'
  } catch {
    return false
  }
}
const BAD: Record<string, Partial<DailyValuesResponse['days'][number]>> = {
  '2026-11-01': { left_out: { temperature: 61 } },
  '2026-12-09': { left_out: { solar: 30 } },
  '2026-12-10': {
    not_available: {
      rain: { reason: 'bad_minutes', minutes: 30 },
      evaporation: { reason: 'bad_minutes', minutes: 30 },
    },
  },
}
const BAD_VALUES: Record<string, Partial<DailyNumbers>> = {
  '2026-11-01': { tmin: 24.1 },
  '2026-12-09': { sunshine: 8.27, radiation: 1433.13 },
  '2026-12-10': { rain: null },
}

export function daily(from: number, to: number, now: number): DailyValuesResponse {
  const end = evalEnd(now)
  const out = periodDays(from, to)
    .filter((d) => isoDay(d) in dailies && d < end)
    .map((d) => {
      const x = dailies[isoDay(d)]!
      const due = Math.min(1440, Math.max(0, Math.floor((end - d) / MIN)))
      const bad = badSample() ? isoDay(d) : ''
      return {
        day: isoDay(d),
        values: { ...x.values, ...BAD_VALUES[bad] },
        server: x.server,
        stops: x.stops,
        restarts: x.restarts,
        minutes: Math.min(x.rows, due),
        expected: due,
        over: due === 1440,
        closed: due === 1440,
        // no minute of the sample is confirmed as bad (D11) unless the screens ask for it
        left_out: {},
        not_available: x.not_available,
        ...BAD[bad],
      }
    })
    .reverse()
  return { system: CODE, from: new Date(from).toISOString(), to: new Date(to).toISOString(), days: out }
}

// ---- sensor charts: the 10-minute means of each mandatory field ------------------------------------
const seriesData = sample.series as unknown as Record<string, [number, number | null][]>

/** The rose from the sample's 10-minute means, as the server makes it from every minute (kpi/series.py). */
function rose(speed: SeriesField, direction: SeriesField): WindSummary {
  const steps = [0.5, 2, 5, 10]
  const out = Array.from({ length: 16 }, (_, sector) => ({
    sector,
    calm: 0,
    light: 0,
    moderate: 0,
    strong: 0,
    gale: 0,
  }))
  const dirs = new Map(direction.series!.t.map((t, i) => [t, direction.series!.v[i]]))
  speed.series!.t.forEach((t, i) => {
    const s = speed.series!.v[i]
    const d = dirs.get(t)
    if (typeof s !== 'number' || typeof d !== 'number') return
    const name = (['calm', 'light', 'moderate', 'strong', 'gale'] as const)[
      steps.filter((x) => x <= s).length
    ]!
    out[Math.floor(((d % 360) + 11.25) / 22.5) % 16]![name] += 10
  })
  return { fields: [speed.code, direction.code], unit: 'm/s', steps, rose: out }
}

export function series(type: string, from: number, to: number, now: number): SeriesResponse {
  const comp = (COMPS as readonly string[]).includes(type) ? (type as Comp) : 'LOGGER'
  const end = Math.min(to, evalEnd(now))
  const fields: SeriesField[] = MANDATORY[comp].map((code) => {
    const pts = (seriesData[code] ?? []).filter(([t]) => t * 1000 >= from && t * 1000 < end)
    const nums = pts.map(([, v]) => v).filter((v): v is number => v !== null)
    const lastPt = [...pts].reverse().find(([, v]) => v !== null)
    const info = SYSTEM.fields[code]!
    return {
      code,
      unit: info.unit,
      type: 'numeric',
      mandatory: true,
      chart: code === 'wind_direction_prevailing_60' ? 'dots' : 'line',
      series: { t: pts.map(([t]) => t * 1000), v: pts.map(([, v]) => v), downsampled: true },
      stats: {
        last: lastPt ? { time: new Date(lastPt[0] * 1000).toISOString(), value: lastPt[1]! } : null,
        count: nums.length * 10,
        ...(nums.length
          ? {
              min: Math.min(...nums),
              max: Math.max(...nums),
              mean: Math.round((nums.reduce((a, b) => a + b, 0) / nums.length) * 10) / 10,
            }
          : {}),
      },
    }
  })
  return {
    component: comp,
    from: new Date(from).toISOString(),
    to: new Date(to).toISOString(),
    fields,
    availability: avail(...sum(comp, periodDays(from, to), now)),
    ...(comp === 'ANEM' ? { wind: rose(fields[0]!, fields[1]!) } : {}),
  }
}

// ---- what AWS Digi has none of -------------------------------------------------------------------
export const assets = (): Assets => ({
  station: {
    name: SYSTEM.name,
    icao: null,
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
export const noReports = (): LatestReports => ({ metar: [], metreport: [], taf: [] })
