import { describe, expect, it } from 'vitest'
import type { ApplicationKey } from '@/api/types'
import { keyState, keyTimeline } from './keys'

const NOW = Date.parse('2027-03-10T02:00:00Z')
const key = (id: number, created: string, extra: Partial<ApplicationKey> = {}): ApplicationKey => ({
  id,
  name: `App ${id}`,
  scope: 'components',
  created_at: `${created}T02:00:00Z`,
  created_by: 'Andi Pratama',
  last_used_at: null,
  revoked_at: null,
  revoked_by: null,
  ...extra,
})

describe('the keys’ timeline', () => {
  it('starts at the first key and ends now', () => {
    const { from, bars, ticks } = keyTimeline(
      [
        key(3, '2027-03-09'),
        key(2, '2027-03-01', { last_used_at: '2027-03-10T01:54:00Z' }),
        key(1, '2027-01-04', { last_used_at: '2027-03-02T00:00:00Z', revoked_at: '2027-03-03T02:00:00Z' }),
      ],
      NOW,
    )
    expect(new Date(from).toISOString()).toBe('2027-01-04T02:00:00.000Z')
    const [unused, active, off] = bars
    expect([unused!.left, unused!.right, unused!.text]).toEqual([98, 100, 'before']) // a day of 65 still shows
    expect(active!.left).toBeCloseTo((56 / 65) * 100)
    expect([off!.left, off!.text]).toEqual([0, 'in'])
    expect(off!.right).toBeCloseTo((58 / 65) * 100)
    expect(ticks.map((x) => new Date(x.ms).toISOString().slice(0, 10))).toEqual(['2027-02-01'])
    expect(bars.map((b) => keyState(b.key))).toEqual(['unused', 'active', 'off'])
  })
  it('shows at least a month, and at most six months’ names', () => {
    const young = keyTimeline([key(1, '2027-03-10')], NOW)
    expect(NOW - young.from).toBe(30 * 86_400_000)
    expect([young.bars[0]!.left, young.bars[0]!.right]).toEqual([98, 100])
    const old = keyTimeline(
      [key(1, '2024-01-01'), key(2, '2024-01-02', { revoked_at: '2024-01-03T00:00:00Z' })],
      NOW,
    )
    expect(old.ticks.length).toBeLessThanOrEqual(6)
    expect(old.bars[1]!.left).toBe(0)
    expect([old.bars[1]!.right >= 2, old.bars[1]!.text]).toEqual([true, 'after'])
  })
})
