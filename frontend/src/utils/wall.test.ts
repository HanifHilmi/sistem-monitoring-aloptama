import { describe, expect, it } from 'vitest'
import type {
  NetAftn,
  NetLine,
  NetworkResponse,
  Problem,
  ReportEntry,
  Severity,
  StatusResponse,
} from '@/api/types'
import {
  boardSizes,
  cdpState,
  clockOffset,
  columnMessage,
  lamps,
  lasted,
  metarLine,
  splitProblems,
  wallColumns,
  wallTone,
} from './wall'

const problem = (code: string, severity: Severity = 'major', params: Problem['params'] = {}): Problem => ({
  ...{ code, severity, link: '/', params },
})
const codes = (list: Problem[]) => list.map((p) => p.code)
/** Shows the key and its values, so a test sees which text was asked for. */
const t = (key: string, values: Record<string, unknown> = {}) =>
  [key, ...Object.values(values).map(String)].join(' ')

describe('what colours a column', () => {
  const cdp = problem('cdp_no_data')
  const late = problem('aftn_not_sent')
  const overdue = problem('calibrations_overdue', 'minor')
  const note = problem('something_new', 'info')

  it('is what is wrong now; paperwork and what is over stay a quiet line', () => {
    const { now, quiet } = splitProblems([late, cdp, overdue, note])
    expect(codes(now)).toEqual(['cdp_no_data'])
    expect(codes(quiet)).toEqual(['aftn_not_sent', 'calibrations_overdue', 'something_new'])
  })

  it('a problem this screen has never heard of counts as wrong now', () => {
    expect(codes(splitProblems([problem('brand_new', 'minor')]).now)).toEqual(['brand_new'])
  })

  it('takes the worst severity, and is never normal without an answer', () => {
    expect(wallTone([problem('a', 'minor'), problem('b', 'critical')], true)).toBe('major')
    expect(wallTone([problem('a', 'minor')], true)).toBe('minor')
    expect(wallTone([], true)).toBe('ok')
    expect(wallTone([], false)).toBe('unread')
    expect(wallTone([cdp], false)).toBe('major')
  })
})

describe('texts', () => {
  it("drops the system's own name: the column carries it already", () => {
    const say = (_: string, v: Record<string, unknown> = {}) => `${String(v.system)}: no connection`
    expect(columnMessage(problem('connection_lost', 'critical', { system: 'WIDB' }), say, 'en')).toBe(
      'No connection',
    )
  })

  it('overdue calibrations are a number, one or several', () => {
    expect(columnMessage(problem('calibrations_overdue', 'minor', { n: 6 }), t, 'en')).toBe(
      'wall.calibrations 6',
    )
    expect(columnMessage(problem('calibration_overdue', 'minor'), t, 'en')).toBe('wall.calibrations 1')
  })

  it('says how long something has lasted, never less than nothing', () => {
    const end = Date.parse('2027-01-02T10:00:00Z')
    const since = (iso: string) => lasted(Date.parse(iso), end, t)
    expect(since('2027-01-02T09:43:10Z')).toBe('wall.for.m 16')
    expect(since('2027-01-02T07:34:00Z')).toBe('wall.for.hm 2 26')
    expect(since('2026-12-31T04:00:00Z')).toBe('wall.for.dh 2 6')
    expect(since('2027-01-02T10:00:30Z')).toBe('wall.for.m 0')
  })
})

describe('the clock', () => {
  it("is SIMOLA's: a TV five minutes ahead shows the right time", () => {
    const server = '2027-01-02T10:00:00Z'
    const tv = Date.parse(server) + 300_000
    expect(tv + clockOffset(server, tv)).toBe(Date.parse(server))
    expect(clockOffset('not a time', tv)).toBe(0)
  })
})

describe('the lamps at the foot', () => {
  const line = (key: NetLine['line'], state: NetLine['state']) => ({ line: key, state }) as NetLine
  const net = (lines: NetLine[], aftn: Partial<NetAftn> | null = null) => ({ lines, aftn }) as NetworkResponse
  const tones = (list: ReturnType<typeof lamps>) => list.map((l) => `${l.key}:${l.tone}`).join(' ')

  it('are red only once it is a listed problem, and a line that is not set up has none', () => {
    const now = net([line('lan', 'down'), line('wlan', 'down'), line('intranet', 'none')])
    expect(tones(lamps(now, [problem('net_lan_down')], true))).toBe('lan:bad wlan:warn')
  })

  it('claim nothing without a fresh answer', () => {
    const now = net([line('lan', 'up')], { state: 'sending', not_sent: 0 })
    expect(lamps(null, [], true)).toEqual([])
    expect(tones(lamps(now, [], true))).toBe('lan:ok aftn:ok')
    expect(tones(lamps(now, [problem('net_lan_down')], false))).toBe('lan:unknown aftn:unknown')
  })

  it('AFTN counts the reports that were not sent, and is red once nothing is sent any more', () => {
    expect(lamps(net([], { state: 'sending', not_sent: 2 }), [], true)).toEqual([
      { key: 'aftn', tone: 'warn', unsent: 2 },
    ])
    expect(lamps(net([], { state: 'stopped', not_sent: 2 }), [], true)).toEqual([
      { key: 'aftn', tone: 'bad' },
    ])
  })
})

describe('the newest METAR', () => {
  it('is late once the next one should have come', () => {
    const metar = { text: 'METAR WIDB 021000Z 00000KT=', logged_at: '2027-01-02T09:58:10Z' } as ReportEntry
    const at = (iso: string) => metarLine(metar, Date.parse(iso))
    expect(at('2027-01-02T10:28:00Z')).toEqual({ text: metar.text, late: false })
    expect(at('2027-01-02T10:45:00Z')?.late).toBe(true)
    expect(metarLine(null, 0)).toBeNull()
  })
})

describe('the columns', () => {
  it('give a system with several sites more room, and take two rows from five systems on', () => {
    expect(wallColumns([3, 1, 1])).toBe('minmax(0, 1.3fr) minmax(0, 1fr) minmax(0, 1fr)')
    expect(wallColumns([3, 1, 1, 1, 1])).toBe('repeat(3, minmax(0, 1fr))')
  })
})

describe("one system's board", () => {
  const SCREEN = 67.5 // rem: a 16:9 screen's height
  const used = (lines: number, sites: number) =>
    6.75 + 4.375 + 0.75 + 2.125 + 3 + sites * 0.8125 + lines * (boardSizes(lines, sites).row + 0.125)

  it('stands on one screen, however many lines a system has', () => {
    for (const [lines, sites] of [
      [10, 1],
      [13, 1],
      [28, 3],
      [40, 5],
    ] as const)
      expect(used(lines, sites)).toBeLessThanOrEqual(SCREEN)
  })

  it('has text of 22 px or more on full HD with the lines of AWOS CAT.III, and larger with fewer', () => {
    expect(boardSizes(28, 3).text).toBeGreaterThanOrEqual(1.375)
    expect(boardSizes(10, 1).text).toBe(2.125)
    expect(boardSizes(40, 5).text).toBeLessThan(boardSizes(40, 5).row) // never higher than its line
  })
})

describe("a CDP's state", () => {
  type CdpStatus = StatusResponse['cdps'][number]
  const cdp = (over: Partial<CdpStatus>) =>
    cdpState({ code: 'CDP1', data_flow: 'producing', reachability: 'reachable', ...over } as CdpStatus)

  it('is the worst thing known about it; without contact nothing is known', () => {
    expect(cdp({})).toBe('ok')
    expect(cdp({ reachability: 'unreachable' })).toBe('unreachable')
    expect(cdp({ reachability: 'unreachable', data_flow: 'not_producing' })).toBe('no_data')
    expect(cdp({ data_flow: 'unknown' })).toBe('unknown')
    expect(cdp({ data_flow: 'not_producing', contact: { state: 'lost' } as CdpStatus['contact'] })).toBe(
      'unknown',
    )
  })
})
