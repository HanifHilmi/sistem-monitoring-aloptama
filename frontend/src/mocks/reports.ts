// Sample AWOS reports (R3.2) for dev:sample and CI, laid out like the CDPs' logs: a METAR every half hour (logged
// half a minute before its time) with a few SPECI, a MET REPORT with the same weather, and a TAF three times a day.
// Each day is the same on every load. Yesterday always has a thunderstorm: a SPECI and a SPECIAL at 07:16 and a
// TAF AMD at 07:40. Browser tests use only those fixed parts (the rest is random per day).
import {
  REPORT_TYPES,
  type AftnCounts,
  type AftnDay,
  type AftnMessage,
  type AftnStatus,
  type LatestReports,
  type Problem,
  type ReportDay,
  type ReportEntry,
  type ReportSearch,
  type ReportType,
} from '@/api/types'
import { SYSTEM } from './data'

const MIN = 60_000
const DAY = 86_400_000
const ICAO = 'WIDN'
const pad = (n: number, w = 2) => String(n).padStart(w, '0')
const COVERAGE = Date.parse(SYSTEM.coverage_start)

function rng(seed: number) {
  let x = (seed * 2654435761) % 2147483648
  return () => (x = (x * 1103515245 + 12345) % 2147483648) / 2147483648
}

const SPECI_REASONS = [
  'manually created condition',
  'visibility decrease through 5000',
  'visibility increase through or to 5000',
  'amount of cloud coverage below 1500 feet increasing to BKN or OVC',
]

interface Weather {
  dir: number
  spd: number
  storm: boolean
  cb: boolean
  cover: string
  base: number
  t: number
  dp: number
  qnh: number
}

/** The weather at a minute of a day; a storm sets wind, rain and cloud while it lasts. */
function weather(dayNum: number, minute: number, storm: [number, number] | null): Weather {
  const r = rng(dayNum * 2000 + minute + 7)
  const h = minute / 60
  const inStorm = !!storm && minute >= storm[0] && minute < storm[1]
  const t = Math.round(28 + 4.5 * Math.cos(((h - 6.5) / 24) * 2 * Math.PI) + (r() - 0.5))
  const qnh = Math.round(1011.5 + 1.2 * Math.cos(((h - 3) / 12) * 2 * Math.PI) + (r() - 0.5))
  const spd = inStorm ? 10 + Math.floor(r() * 8) : Math.floor(r() * (h > 3 && h < 11 ? 9 : 5))
  const dir = ((inStorm ? 300 : 20) + Math.floor(r() * 12) * 10) % 360 || 360
  return {
    dir,
    spd,
    storm: inStorm,
    cb: inStorm || (h > 4 && h < 11 && r() < 0.4),
    cover: inStorm ? 'BKN' : h > 2 && h < 10 ? (r() < 0.5 ? 'SCT' : 'BKN') : 'FEW',
    base: inStorm ? 15 : 17,
    t: inStorm ? t - 3 : t,
    dp: 24 + (r() < 0.5 ? 0 : 1),
    qnh,
  }
}

function metar(kind: string, stamp: string, w: Weather): string {
  const wind = w.spd === 0 ? '00000KT' : w.spd < 3 ? `VRB0${w.spd}KT` : `${pad(w.dir, 3)}${pad(w.spd)}KT`
  const vis = w.storm ? '4000 TSRA' : '9999'
  const cloud = w.cb ? `SCT0${w.base - 2}CB ${w.cover}0${w.base}` : `${w.cover}0${w.base}`
  return `${kind} ${ICAO} ${stamp} ${wind} ${vis} ${cloud} ${w.t}/${Math.min(w.dp, w.t)} Q${w.qnh} ${w.storm ? 'TEMPO TSRA' : 'NOSIG'}=`
}

function metReport(kind: string, stamp: string, w: Weather, rwy: string): string {
  const point = (k: number) => {
    const s = Math.max(0, w.spd + k)
    return s === 0 ? 'CALM' : `${pad((w.dir + k * 10 + 360) % 360 || 360, 3)}/${s}KT`
  }
  const vis = w.storm ? '4000M' : '10KM'
  const cld = w.cb
    ? `SCT CB ${(w.base - 2) * 100}FT ${w.cover} ${w.base * 100}FT`
    : `${w.cover} ${w.base * 100}FT`
  return (
    `${kind} ${ICAO} ${stamp} WIND RWY ${rwy} TDZ ${point(0)} MID ${point(1)} END ${point(-1)} ` +
    `VIS RWY ${rwy} TDZ ${vis} END ${vis} ${w.storm ? 'MOD TSRA ' : ''}CLD RWY 04 ${cld} RWY 22 ${cld} ` +
    `T${w.t} DP${Math.min(w.dp, w.t)} QNH ${w.qnh}HPA QFE RWY 04 ${w.qnh - 2}HPA RWY 22 ${w.qnh - 3}HPA ` +
    `TREND ${w.storm ? 'TEMPO TSRA' : 'NOSIG'}=`
  )
}

const ddhh = (t: number) => {
  const d = new Date(t)
  return `${pad(d.getUTCDate())}${pad(d.getUTCHours())}`
}

/** Every report logged on one UTC day, in the order logged (not yet cut at "now"). */
function build(dayNum: number, todayNum: number): ReportEntry[] {
  const start = dayNum * DAY
  const r = rng(dayNum)
  const yesterday = dayNum === todayNum - 1
  const stormDay = yesterday || r() < 0.3
  const s0 = yesterday ? 7 * 60 + 16 : (5 + Math.floor(r() * 4)) * 60 + 16
  const storm: [number, number] | null = stormDay ? [s0, s0 + 134] : null
  const rwy = r() < 0.2 ? '22' : '04'
  const out: Omit<ReportEntry, 'id'>[] = []
  const add = (
    type: ReportType,
    kind: string,
    at: number,
    text: string,
    notes: string[] = [],
    bulletin: string | null = null,
    cdps?: string[],
  ) => {
    // CDP2 logs only some reports: its specials, routine reports in two blocks of the day, morning TAFs.
    const h = new Date(at).getUTCHours()
    const special = kind === 'SPECI' || kind === 'SPECIAL'
    const both = type === 'taf' ? h < 12 : special || h < 6 || (h >= 12 && h < 18)
    out.push({
      type,
      kind,
      logged_at: new Date(at).toISOString(),
      text,
      notes,
      runway: type === 'taf' ? null : rwy,
      bulletin,
      cdps: cdps ?? (both ? ['CDP1', 'CDP2'] : ['CDP1']),
    })
  }

  // Routine reports for each half hour; the 00:00 one belongs to the next day's date and is logged at 23:59.
  const dup = 10 + Math.floor(r() * 30)
  for (let slot = 1; slot <= 48; slot++) {
    const minute = slot * 30
    const obs = start + minute * MIN
    const stamp = `${ddhh(obs)}${pad(minute % 60)}Z`
    const w = weather(dayNum, minute, storm)
    const logged = obs - (16 + Math.floor(r() * 24)) * 1000
    add('metar', 'METAR', logged, metar('METAR', stamp, w))
    if (slot === dup) add('metar', 'METAR', logged + 57_000, metar('METAR', stamp, w)) // sent twice
    // As on the real 1 November: late in the day CDP2 logs METARs of its own, which it never sends (D9).
    if (yesterday && slot >= 43 && slot <= 47)
      add('metar', 'METAR', logged + 48_000, metar('METAR', stamp, { ...w, spd: w.spd + 1 }), [], null, [
        'CDP2',
      ])
    add('metreport', 'MET REPORT', logged + 3_000, metReport('MET REPORT', stamp, w, rwy))
  }

  // Specials: the storm's start and end, and now and then another reason.
  const specials: [number, string][] = []
  if (storm) specials.push([storm[0], 'thunderstorm onset'], [storm[1] + 1, 'thunderstorm cessation'])
  if (r() < 0.6)
    specials.push([60 + Math.floor(r() * 1300), SPECI_REASONS[Math.floor(r() * SPECI_REASONS.length)]!])
  for (const [minute, reason] of specials) {
    if (minute % 30 === 0) continue
    const at = start + minute * MIN
    const stamp = `${ddhh(at)}${pad(minute % 60)}Z`
    const w = weather(dayNum, minute, storm)
    add('metar', 'SPECI', at + 29_000, metar('SPECI', stamp, w), [reason])
    add('metreport', 'SPECIAL', at + 20_000, metReport('SPECIAL', stamp, w, rwy), [reason])
  }

  // TAF at 05, 11 and 23 UTC under bulletin FTID32; a storm day gets an amendment.
  const issue = (hour: number, minute: number, kind = 'TAF') => {
    const at = start + (hour * 60 + minute + 1 + Math.floor(r() * 12)) * MIN + Math.floor(r() * 50) * 1000
    const from = start + (hour + 1) * 3_600_000
    const vf = ddhh(from)
    const vt = ddhh(from + DAY)
    const head = `${ddhh(start + hour * 3_600_000)}${pad(minute)}`
    const tempo =
      storm && hour < 7
        ? `\nTEMPO ${ddhh(start + 7 * 3_600_000)}/${ddhh(start + 10 * 3_600_000)} 4000 TSRA SCT015CB=`
        : '='
    const amd = kind === 'TAF AMD'
    const body = `${kind} ${ICAO} ${head}Z ${vf}/${vt} ${amd ? '30012KT 4000 TSRA BKN015CB' : 'VRB02KT 9999 SCT017'}`
    add(
      'taf',
      kind,
      at,
      body +
        (amd
          ? '\nBECMG ' + `${ddhh(start + 10 * 3_600_000)}/${ddhh(start + 11 * 3_600_000)} 9999 NSW SCT017=`
          : tempo),
      [],
      `FTID32 ${ICAO} ${head}`,
    )
  }
  issue(5, 0)
  if (storm) issue(Math.floor((storm[0] + 24) / 60), (storm[0] + 24) % 60, 'TAF AMD')
  issue(11, 0)
  issue(23, 0)

  return out
    .sort((a, b) => a.logged_at.localeCompare(b.logged_at))
    .map((e, i) => ({ ...e, id: dayNum * 1000 + i }))
}

const cache = new Map<string, ReportEntry[]>()
function dayEntries(dayNum: number, now: number): ReportEntry[] {
  const today = Math.floor(now / DAY)
  if (dayNum > today || (dayNum + 1) * DAY <= COVERAGE) return []
  const key = `${dayNum}:${today}`
  if (!cache.has(key)) cache.set(key, build(dayNum, today))
  const iso = new Date(now).toISOString()
  return cache.get(key)!.filter((e) => e.logged_at <= iso)
}

/** FR-RPT-001: the newest six of each type; with their AFTN status for signed-in users (FR-RPT-005). */
export function latest(now: number, signedIn = false): LatestReports {
  const today = Math.floor(now / DAY)
  const recent = [...dayEntries(today - 1, now), ...dayEntries(today, now)].reverse()
  return Object.fromEntries(
    REPORT_TYPES.map((t) => [
      t,
      recent
        .filter((e) => e.type === t)
        .slice(0, 6)
        .map((e) => withAftn(e, now, signedIn)),
    ]),
  ) as LatestReports
}

/** FR-RPT-002: one UTC day of one type, in the order logged, with each type's count (and AFTN states). */
export function day(now: number, dayIso: string, type: ReportType, signedIn = false): ReportDay {
  const all = dayEntries(Math.floor(Date.parse(`${dayIso}T00:00:00Z`) / DAY), now).map((e) =>
    withAftn(e, now, signedIn),
  )
  const counts = Object.fromEntries(
    REPORT_TYPES.map((t) => [t, all.filter((e) => e.type === t).length]),
  ) as Record<ReportType, number>
  const aftn = signedIn
    ? (Object.fromEntries(
        REPORT_TYPES.map((t) => {
          const c: AftnCounts = { sent: 0, waiting: 0, not_sent: 0, unknown: 0, not_checked: 0 }
          for (const e of all) if (e.type === t && e.aftn) c[e.aftn.state]++
          return [t, c]
        }),
      ) as Record<ReportType, AftnCounts>)
    : null
  return { day: dayIso, type, counts, reports: all.filter((e) => e.type === type), aftn }
}

/** FR-RPT-003: text in one type's reports (or the AWOS's notes) over whole UTC days, newest first. */
export function search(now: number, q: URLSearchParams, signedIn = false): ReportSearch {
  const type = (q.get('type') ?? 'metar') as ReportType
  const from = Math.floor(Date.parse(`${q.get('from')}T00:00:00Z`) / DAY)
  const to = Math.floor(Date.parse(`${q.get('to')}T00:00:00Z`) / DAY)
  const text = (q.get('q') ?? '').trim().toUpperCase()
  const hits: ReportEntry[] = []
  for (let d = to; d >= from && to - d < 31; d--) {
    for (const e of [...dayEntries(d, now)].reverse()) {
      if (e.type !== type) continue
      if (!text || e.text.toUpperCase().includes(text) || e.notes.some((n) => n.toUpperCase().includes(text)))
        hits.push(e)
    }
  }
  const offset = Number(q.get('offset') ?? 0)
  return {
    total: hits.length,
    reports: hits.slice(offset, offset + 50).map((e) => withAftn(e, now, signedIn)),
  }
}

// ---------------------------------------------------------------- AFTN (R3.12, FR-ING-015, FR-RPT-005/006)
// As on the real CDP1: it hands nearly every report to AFTN within a minute, priority GG to WIDNZTZA from WIDNYMYX,
// under channel IDs MCA001… that restart each day. CDP2 has no AFTN log on most days. Fixed for screenshots and
// tests: yesterday's 20:00 METAR and MET REPORT were not sent (two in a row, then sending went on), and at 12:07 a
// METAR COR went out that the AWOS never logged. On some other days one MET REPORT or SPECIAL is not sent. A routine
// METAR now and then goes out under the SPECI heading SPID32, an observer's mistake [D:AFTN-D10]: two of yesterday's,
// and one on about a third of the other days. A report with no message yet is "waiting" for 10 minutes. With sessionStorage "simola.sample.aftn" set to "stopped",
// nothing issued in the last 45 minutes was sent (the Problems panel's critical item).

const WAIT = 10 * MIN
const BEFORE = 5 * MIN
const AFTER = 30 * MIN
const STOPPED_FOR = 45 * MIN

function stoppedSample(): boolean {
  try {
    return globalThis.sessionStorage?.getItem('simola.sample.aftn') === 'stopped'
  } catch {
    return false
  }
}

/** The text compared: no TAF bulletin heading, nothing after "=", spaces collapsed. */
const matchKey = (text: string) =>
  text
    .replace(/^FT\w+ \w{4} \d{6}\s+/, '')
    .split('=')[0]!
    .replace(/\s+/g, ' ')
    .trim()

const ddhhmm = (t: number) => `${ddhh(t)}${pad(new Date(t).getUTCMinutes())}`

/** The bulletin heading: METAR and MET REPORT under SAID32, SPECI and SPECIAL under SPID32, TAF under FTID32; "wrong"
 * swaps SAID32 and SPID32. */
function heading(kind: string, text: string, filed: number, wrong = false): string {
  if (kind.startsWith('TAF')) return `FTID32 WIDNYMYX ${ddhhmm(filed)}`
  const stamp =
    text
      .split(' ')
      .find((w) => /^\d{6}Z$/.test(w))
      ?.slice(0, 6) ?? ddhhmm(filed)
  return `${(kind === 'SPECI' || kind === 'SPECIAL') !== wrong ? 'SPID32' : 'SAID32'} WIDNYMYX ${stamp}`
}

interface Send {
  at: number
  entry: ReportEntry | null
  kind: string
  text: string
  /** CDP2 sending at all is a fault (D9): yesterday it sent one MET REPORT that CDP1 sent too */
  cdp?: 'CDP2'
  /** sent under the other kind's heading [D:AFTN-D10] */
  wrong?: boolean
}

/** What CDP1 sends for one day's reports (the whole day, not cut at now). */
function sendsFor(dayNum: number, todayNum: number): Send[] {
  if (dayNum > todayNum || (dayNum + 1) * DAY <= COVERAGE) return []
  const entries = dayEntries(dayNum, (todayNum + 1) * DAY - 1)
  const r = rng(dayNum * 31 + 5)
  const skip = new Set<number>()
  if (dayNum === todayNum - 1) {
    for (const e of entries)
      if ((e.kind === 'METAR' || e.kind === 'MET REPORT') && e.logged_at.slice(11, 16) === '19:59')
        skip.add(e.id)
  } else if (r() < 0.35) {
    const pick = entries.filter((e) => e.kind === 'MET REPORT' || e.kind === 'SPECIAL')
    if (pick.length) skip.add(pick[Math.floor(r() * pick.length)]!.id)
  }
  const sent = entries.filter((e) => !skip.has(e.id) && e.cdps.includes('CDP1'))
  const wrong = new Set<number>()
  // Never the METAR that goes out twice: a report shows only its first message, so the mark would be on 1 or 3 of them.
  const metars = sent.filter(
    (e) => e.kind === 'METAR' && !sent.some((o) => o.id !== e.id && o.kind === e.kind && o.text === e.text),
  )
  if (dayNum === todayNum - 1) {
    for (const i of [12, 29]) if (metars[i]) wrong.add(metars[i].id)
  } else {
    const rw = rng(dayNum * 31 + 9)
    if (rw() < 0.35 && metars.length) wrong.add(metars[Math.floor(rw() * metars.length)]!.id)
  }
  const out: Send[] = sent.map((e) => ({
    at: Date.parse(e.logged_at) + (5 + Math.floor(r() * 50)) * 1000,
    entry: e,
    kind: e.kind,
    text: e.bulletin ? `${e.bulletin}\n${e.text}` : e.text,
    wrong: wrong.has(e.id),
  }))
  if (dayNum === todayNum - 1) {
    const at = dayNum * DAY + (12 * 60 + 7) * MIN + 12_000
    out.push({
      at,
      entry: null,
      kind: 'METAR',
      text: `METAR COR ${ICAO} ${ddhh(dayNum * DAY + 12 * 3_600_000)}00Z 01006KT 9999 FEW017 30/24 Q1011 NOSIG=`,
    })
    const twice = entries.find((e) => e.kind === 'MET REPORT' && e.logged_at.slice(11, 16) === '15:59')
    if (twice)
      out.push({
        at: Date.parse(twice.logged_at) + 40_000,
        entry: twice,
        kind: twice.kind,
        text: twice.text,
        cdp: 'CDP2',
      })
  }
  return out
}

const fileCache = new Map<string, AftnMessage[]>()
/** CDP1's AFTN log of one UTC day: the messages filed that day, numbered in order, cut at now. */
function messagesOn(dayNum: number, now: number): AftnMessage[] {
  const today = Math.floor(now / DAY)
  const stopped = stoppedSample()
  const key = `${dayNum}:${today}:${stopped ? Math.floor(now / MIN) : ''}`
  if (!fileCache.has(key)) {
    const sends = [...sendsFor(dayNum - 1, today), ...sendsFor(dayNum, today)]
      .filter((x) => x.at >= dayNum * DAY && x.at < (dayNum + 1) * DAY)
      .filter((x) => !(stopped && x.entry && Date.parse(x.entry.logged_at) >= now - STOPPED_FOR))
      .sort((a, b) => a.at - b.at)
    fileCache.set(
      key,
      sends.map((x, i) => {
        const filed = Math.floor(x.at / MIN) * MIN
        const n = sends.slice(0, i + 1).filter((y) => y.cdp === x.cdp).length
        return {
          id: dayNum * 1000 + i,
          cdp: x.cdp ?? 'CDP1',
          // CDP2 still carries the commissioning originator and channel letters
          channel: x.cdp ? `AWI${pad(69 + n, 3)}` : `MCA${pad(n, 3)}`,
          priority: 'GG',
          addressees: ['WIDNZTZA'],
          filing: ddhhmm(filed),
          filed_at: new Date(filed).toISOString(),
          originator: x.cdp ? 'XXXXYYYY' : 'WIDNYMYX',
          heading: heading(x.kind, x.text, filed, x.wrong),
          wrong_heading: !!x.wrong,
          text: x.text,
          report: x.entry
            ? { id: x.entry.id, type: x.entry.type, kind: x.entry.kind, logged_at: x.entry.logged_at }
            : null,
          _at: x.at,
        } as AftnMessage & { _at: number }
      }),
    )
  }
  return fileCache.get(key)!.filter((m) => (m as AftnMessage & { _at: number })._at <= now)
}

/** FR-RPT-005: sent, waiting or not sent, from the messages filed in the report's window by either CDP. */
function statusOf(e: ReportEntry, now: number): AftnStatus {
  // AFTN goes out from CDP1, the default CDP, only: a report only CDP2 logged is not checked (D9).
  if (!e.cdps.includes('CDP1'))
    return { state: 'not_checked', filed_at: null, cdp: 'CDP1', channel: null, copies: 0 }
  const t = Date.parse(e.logged_at)
  const d = Math.floor(t / DAY)
  const k = matchKey(e.text)
  const found = [...messagesOn(d, now), ...(d < Math.floor(now / DAY) ? messagesOn(d + 1, now) : [])].filter(
    (m) =>
      m.filed_at !== null &&
      Date.parse(m.filed_at) >= t - BEFORE &&
      Date.parse(m.filed_at) <= t + AFTER &&
      matchKey(m.text) === k,
  )
  if (found.length)
    return {
      state: 'sent',
      filed_at: found[0]!.filed_at,
      cdp: found[0]!.cdp,
      channel: found[0]!.channel,
      copies: found.length,
      wrong_heading: found[0]!.wrong_heading ? found[0]!.heading.split(' ')[0]! : null,
    }
  return {
    state: now - t < WAIT ? 'waiting' : 'not_sent',
    filed_at: null,
    cdp: null,
    channel: null,
    copies: 0,
  }
}

function withAftn(e: ReportEntry, now: number, signedIn: boolean): ReportEntry {
  return signedIn ? { ...e, aftn: statusOf(e, now) } : e
}

/** FR-RPT-006: a UTC day's AFTN messages per CDP. */
export function aftnDay(now: number, dayIso: string): AftnDay {
  const d = Math.floor(Date.parse(`${dayIso}T00:00:00Z`) / DAY)
  const inCoverage = d <= Math.floor(now / DAY) && (d + 1) * DAY > COVERAGE
  const messages = inCoverage
    ? messagesOn(d, now).map((m) => {
        const { _at, ...rest } = m as AftnMessage & { _at: number }
        void _at
        return rest
      })
    : []
  const of = (cdp: string) => messages.filter((m) => m.cdp === cdp).length
  return {
    day: dayIso,
    sender: 'CDP1',
    files: [
      { cdp: 'CDP1', found: inCoverage, messages: of('CDP1'), checked_at: new Date(now).toISOString() },
      { cdp: 'CDP2', found: of('CDP2') > 0, messages: of('CDP2'), checked_at: new Date(now).toISOString() },
    ],
    messages,
  }
}

/** FR-DSH-010: reports not sent in the last 24 hours (major), and sending stopped (critical). Signed-in only. */
export function aftnProblems(now: number, signedIn: boolean): Problem[] {
  if (!signedIn) return []
  const today = Math.floor(now / DAY)
  const recent = [...dayEntries(today - 1, now), ...dayEntries(today, now)]
    .filter((e) => Date.parse(e.logged_at) > now - DAY)
    .map((e) => ({ e, s: statusOf(e, now) }))
  const out: Problem[] = []
  const unsent = recent.filter((x) => x.s.state === 'not_sent')
  // The newest issued reports, ignoring those still waiting or not checked: all not sent, at least two, nothing
  // filed since.
  const settled = recent.filter((x) => x.s.state !== 'waiting' && x.s.state !== 'not_checked')
  let i = settled.length
  while (i > 0 && settled[i - 1]!.s.state === 'not_sent') i--
  const run = settled.slice(i)
  if (run.length >= 2) {
    const since = run[0]!.e.logged_at
    const after = messagesOn(today, now).some((m) => (m.filed_at ?? '') > since)
    if (!after)
      out.push({
        code: 'aftn_stopped',
        severity: 'critical',
        link: `/systems/${SYSTEM.code}/reports?tab=aftn&day=${new Date(now).toISOString().slice(0, 10)}`,
        params: { since },
      })
  }
  if (unsent.length) {
    const newest = unsent[unsent.length - 1]!.e
    out.push({
      code: 'aftn_not_sent',
      severity: 'major',
      link: `/systems/${SYSTEM.code}/reports?tab=archive&day=${newest.logged_at.slice(0, 10)}&type=${newest.type}&aftn=not_sent`,
      params: { n: unsent.length },
    })
  }
  // AFTN goes out from CDP1 only: anything CDP2 filed in the last 24 hours is a fault (D9).
  const fromCdp2 = [...messagesOn(today - 1, now), ...messagesOn(today, now)].filter(
    (m) => m.cdp === 'CDP2' && m.filed_at !== null && Date.parse(m.filed_at) > now - DAY,
  )
  if (fromCdp2.length)
    out.push({
      code: 'aftn_other_cdp',
      severity: 'major',
      link: `/systems/${SYSTEM.code}/reports?tab=aftn&day=${fromCdp2[fromCdp2.length - 1]!.filed_at!.slice(0, 10)}`,
      params: { n: fromCdp2.length, cdp: 'CDP2', sender: 'CDP1' },
    })
  return out
}
