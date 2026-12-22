import { describe, expect, it } from 'vitest'
import { minutes, outages } from './data'
import { applyRule, applySpatial } from './dq'
import { driftsOf } from './drift'

// The sample rules behave like the planned ones (FR-DQ-001): boundaries, missing values, runs.
describe('sample rules', () => {
  it('range fires outside the limits only, and merges neighbours', () => {
    const hits = applyRule('range', { min: 0, max: 10 }, [0, 10, 11, 12, null, -1, 5])
    expect(hits.map((h) => [h.a, h.b, h.evidence.low, h.evidence.high])).toEqual([
      [2, 4, 11, 12],
      [5, 6, undefined, undefined],
    ])
    expect(hits[1]!.evidence.value).toBe(-1)
  })

  it('stuck needs the full run; a missing minute or an ignored value breaks it', () => {
    expect(applyRule('stuck', { minutes: 3 }, [5, 5, 5, 6]).map((h) => [h.a, h.b])).toEqual([[0, 3]])
    expect(applyRule('stuck', { minutes: 3 }, [5, 5, null, 5, 5])).toEqual([])
    expect(applyRule('stuck', { minutes: 3, ignore: [0] }, [0, 0, 0, 0])).toEqual([])
  })

  it('stuck with a second field needs both unchanged', () => {
    const p = { minutes: 3, ignore: [0], with: 'WD' }
    expect(applyRule('stuck', p, [5, 5, 5, 5], [90, 90, 90, 100])).toEqual([
      { a: 0, b: 3, evidence: { value: 5, with_value: 90 } },
    ])
    expect(applyRule('stuck', p, [5, 5, 5, 5], [90, 91, 90, 91])).toEqual([])
  })

  it('step compares consecutive valid minutes only', () => {
    const hits = applyRule('step', { max_change: 2 }, [10, 12, 14.5, null, 30, 30])
    expect(hits.map((h) => [h.a, h.evidence.change])).toEqual([[2, 2.5]]) // exactly 2 does not fire
  })

  it('spike marks the whole stretch away, gaps included, and needs a return in time', () => {
    const p = { max_change: 3, back: 5 }
    expect(applyRule('spike', p, [30, 20, null, 19, 30, 30])).toEqual([
      { a: 1, b: 4, evidence: { change: -11 } },
    ])
    expect(applyRule('spike', p, [30, 20, 20, 20, 20, 20, 20, 30])).toEqual([])
    expect(applyRule('spike', p, [30, null, 20, 30])).toEqual([])
  })

  it('spatial marks the site far from the middle value, in minutes three sites report', () => {
    const hits = applySpatial(
      { max_diff: 3, minutes: 3 },
      { a: [20, 20, 25, 25, 25], b: [20, 20, 20, 20, 20], c: [21, 21, 21, 21, 21] },
    )
    expect(hits).toEqual({ a: [{ a: 2, b: 5, evidence: { diff: 4 } }], b: [], c: [] })
    expect(applySpatial({ max_diff: 3, minutes: 1 }, { a: [9], b: [1], c: [null] }).a).toEqual([])
  })

  it('a drift starts after three days beyond the limit and ends after three within it', () => {
    expect(driftsOf([0, 2, 2, null, 2, 0, 0, 2, 0, 0, 0, 2], 1)).toEqual([{ start: 1, end: 7 }])
    expect(driftsOf([2, 2, 0, 2, 2, 2], 1)).toEqual([{ start: 3, end: null }])
  })
})

// A confirmed detection on a mandatory field costs minutes like a flag; a suspect costs nothing.
describe('sample detections', () => {
  const now = Date.UTC(2026, 10, 5, 12)
  it('confirmed: the minutes become lost with cause "detection"', () => {
    const m = minutes('2026-10-17', 'component:04:ATRH', now)
    const range = m.codes.slice(120, 360) // 02:00–06:00, detection 11
    expect([...range].every((c) => c !== 'v')).toBe(true)
    const d = [...range].filter((c) => c === 'd').length
    expect(d).toBeGreaterThan(0)
    const o = outages(Date.UTC(2026, 9, 17), Date.UTC(2026, 9, 18), 'component:04:ATRH', now, 100)
    expect(o.by_cause.detection).toBe(d)
    expect(o.intervals.find((i) => i.cause === 'detection')?.detections?.[0]).toMatchObject({ field: 'RH' })
  })

  it('suspect: shown to signed-in users, valid all the same', () => {
    const visitor = minutes('2026-11-04', 'component:04:ATRH', now)
    const viewer = minutes('2026-11-04', 'component:04:ATRH', now, true)
    expect(visitor.codes.includes('s')).toBe(false)
    expect(viewer.codes.includes('s')).toBe(true)
    expect(viewer.valid).toBe(visitor.valid)
  })
})
