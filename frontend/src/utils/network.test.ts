import { describe, expect, it } from 'vitest'
import type { NetEvent, NetLine } from '@/api/types'
import en from '@/i18n/en.json'
import {
  dayTicks,
  eventKey,
  ms,
  netLevel,
  share,
  slotLevel,
  span,
  speedTop,
  ticks,
  usual,
  when,
  wires,
} from './network'

const NOW = Date.parse('2026-12-28T08:12:20Z')

describe('times on the network page', () => {
  it('names the day only when it is not today', () => {
    expect(when('2026-12-28T02:34:00Z', NOW, 'id')).toBe('02:34')
    expect(when('2026-12-27T18:19:00Z', NOW, 'id')).toBe('27 Des 18:19')
    expect(when('2025-12-27T18:19:00Z', NOW, 'en')).toBe('27 Dec 2025 18:19')
  })
  it('writes a stretch once per day', () => {
    expect(span('2026-12-28T02:34:00Z', '2026-12-28T02:45:00Z', NOW, 'id', 'kini')).toBe('02:34 – 02:45')
    expect(span('2026-12-27T18:19:00Z', '2026-12-27T18:24:00Z', NOW, 'id', 'kini')).toBe(
      '27 Des 18:19 – 18:24',
    )
    expect(span('2026-12-27T23:50:00Z', '2026-12-28T00:10:00Z', NOW, 'id', 'kini')).toBe(
      '27 Des 23:50 – 28 Des 00:10',
    )
    expect(span('2026-12-28T07:55:00Z', null, NOW, 'id', 'kini')).toBe('07:55 – kini')
  })
  it('labels a day by its hours, a week by its days, and always the present', () => {
    const day = ticks('2026-12-27T08:12:00Z', '2026-12-28T08:12:00Z', NOW, 'id', 'kini')
    expect(day.map((x) => x.label)).toEqual(['08:12', '14:12', '20:12', '02:12', 'kini'])
    const week = ticks('2026-12-21T08:12:00Z', '2026-12-28T08:12:00Z', NOW, 'id', 'kini')
    expect(week.map((x) => x.label)).toEqual(['22 Des', '24 Des', '26 Des', 'kini'])
    expect(week.every((x) => x.at >= 0 && x.at <= 100)).toBe(true)
  })
  it('labels thirty boxes at both ends', () => {
    const days = Array.from({ length: 30 }, (_, i) =>
      new Date(Date.UTC(2026, 10, 29 + i)).toISOString().slice(0, 10),
    )
    expect(dayTicks(days, NOW, 'id').map((x) => x.label)).toEqual(['29 Nov', '9 Des', '19 Des', '28 Des'])
  })
})

describe('figures on the network page', () => {
  it('never rounds a lost minute up to 100', () => {
    expect(share(1440, 1440)).toBe(100)
    expect(share(43199, 43200)).toBe(99.99)
    expect(share(0, 0)).toBeNull()
  })
  it('gives a day its colour', () => {
    expect(netLevel(1440, 1440)).toBe('full')
    expect(netLevel(1439, 1440)).toBe('good')
    expect(netLevel(1400, 1440)).toBe('warn')
    expect(netLevel(1000, 1440)).toBe('bad')
    expect(netLevel(0, 0)).toBe('none')
  })
  it('tells some reports missing from all of them missing', () => {
    expect([slotLevel(4, 4), slotLevel(1, 2), slotLevel(0, 2), slotLevel(0, 0)]).toEqual([
      'full',
      'warn',
      'bad',
      'none',
    ])
  })
  it('writes milliseconds whole', () => {
    expect(ms(0.4, 'id')).toBe('1')
    expect(ms(1240.6, 'id')).toBe('1.241')
    expect(usual([11.2, 15.4], 'id')).toBe('11–15 ms')
    expect(usual([4.6, 5.3], 'id')).toBe('5 ms')
  })
  it('draws both lines’ speeds on one scale', () => {
    const line = (down: number, up: number) =>
      ({ speed: { slots: [{ down, up, tests: 1, failed: 0 }, null] } }) as unknown as NetLine
    expect(speedTop([line(16, 19), line(21, 28)])).toBe(30)
    expect(speedTop([])).toBe(10)
    expect(speedTop([line(1200, 3)])).toBe(2000)
  })
})

describe('where a line is broken', () => {
  it('is before the router or beyond it', () => {
    expect(wires({ state: 'up', cause: null })).toEqual({ router: 'ok', beyond: 'ok' })
    expect(wires({ state: 'down', cause: 'link' })).toEqual({ router: 'bad', beyond: 'off' })
    expect(wires({ state: 'down', cause: 'router' })).toEqual({ router: 'bad', beyond: 'off' })
    expect(wires({ state: 'down', cause: 'provider' })).toEqual({ router: 'ok', beyond: 'bad' })
    expect(wires({ state: 'unknown', cause: null })).toEqual({ router: 'off', beyond: 'off' })
  })
  it('has a sentence for everything that can happen', () => {
    const e = (x: Partial<NetEvent>) => ({ from: '', to: null, minutes: 1, line: null, ...x }) as NetEvent
    const all = [
      e({ kind: 'off' }),
      e({ kind: 'aftn' }),
      e({ kind: 'exit', line: 'lan', through: 'other_line' }),
      e({ kind: 'exit', line: 'lan', through: 'other' }),
      e({ kind: 'exit', line: 'wlan', through: 'other_line' }),
      ...(['lan', 'wlan', 'intranet'] as const).flatMap((line) =>
        (['link', 'router', 'provider', 'server'] as const).map((cause) => e({ kind: 'down', line, cause })),
      ),
    ]
    for (const x of all) {
      const key = eventKey(x).replace('network.why.', '')
      expect(Object.keys(en.network.why), key).toContain(key)
    }
  })
})
