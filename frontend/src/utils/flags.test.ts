import { describe, expect, it } from 'vitest'
import { endMs, formatFlagTime, formatSince } from './flags'

const t = (key: string, args?: Record<string, unknown>) =>
  key === 'flags.since' ? `sejak ${String(args?.time)}` : key

describe('a flag’s time as text', () => {
  const start = '2026-04-09T01:43:00Z'

  it('gives the range of a flag that has ended', () => {
    const text = formatFlagTime({ start, end: '2026-04-09T03:00:00Z' }, 'id', t, true)
    expect(text).toMatch(/01:43.*03:00 UTC$/)
    expect(text).not.toContain('sejak')
  })
  it('says since when one without an end runs', () => {
    expect(formatSince(start, 'id')).toBe('9 Apr 2026 01:43 UTC')
    expect(formatFlagTime({ start, end: null }, 'id', t)).toBe('sejak 9 Apr 2026 01:43 UTC')
  })
  it('counts one without an end up to the current minute', () => {
    const now = Date.parse('2026-12-27T08:15:40Z')
    expect(endMs({ end: null }, now)).toBe(Date.parse('2026-12-27T08:15:00Z'))
    expect(endMs({ end: '2026-04-09T03:00:00Z' }, now)).toBe(Date.parse('2026-04-09T03:00:00Z'))
  })
})
