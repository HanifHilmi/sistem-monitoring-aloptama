import { describe, expect, it } from 'vitest'
import { aftnDay, aftnProblems, day, latest } from './reports'

// The browser tests rely on yesterday's sample thunderstorm and on every type having a latest report: true at every
// hour of every day.
const HOUR = 3_600_000
const start = Date.parse('2026-11-01T00:00:00Z')
// The AFTN tests take about 2 s each on a quiet machine: they get 20 s, for a busy runner.
const moments = Array.from({ length: 90 }, (_, i) => start + i * 9 * HOUR + (i % 7) * 13 * 60_000)

describe('sample reports', () => {
  it("always have yesterday's thunderstorm SPECI and TAF amendment", () => {
    for (const now of moments) {
      const y = new Date(now - 24 * HOUR).toISOString().slice(0, 10)
      const speci = day(now, y, 'metar').reports.filter((r) => r.notes.includes('thunderstorm onset'))
      expect(
        speci.map((r) => r.logged_at.slice(11, 16)),
        y,
      ).toEqual(['07:16'])
      expect(day(now, y, 'taf').reports.filter((r) => r.kind === 'TAF AMD')).toHaveLength(1)
    }
  })

  it('always have a latest report of each type, newest first, never in the future', () => {
    for (const now of moments) {
      const l = latest(now)
      for (const list of [l.metar, l.metreport, l.taf]) {
        expect(list.length).toBeGreaterThan(0)
        expect(Date.parse(list[0]!.logged_at)).toBeLessThanOrEqual(now)
        expect([...list].sort((a, b) => b.logged_at.localeCompare(a.logged_at))).toEqual(list)
      }
    }
  })

  it("always have yesterday's two unsent 20:00 reports and one AFTN message without a report (R3.12)", () => {
    for (const now of moments) {
      const y = new Date(now - 24 * HOUR).toISOString().slice(0, 10)
      for (const type of ['metar', 'metreport'] as const) {
        const unsent = day(now, y, type, true).reports.filter((r) => r.aftn?.state === 'not_sent')
        expect(
          unsent.map((r) => r.logged_at.slice(11, 16)),
          `${y} ${type}`,
        ).toContain('19:59')
      }
      const orphans = aftnDay(now, y).messages.filter((m) => !m.report)
      expect(orphans.map((m) => m.text.slice(0, 9))).toEqual(['METAR COR'])
    }
  }, 20_000)

  it("always have two of yesterday's METARs under the SPECI heading, on the messages and on the reports", () => {
    const wrongDays: string[] = []
    for (let i = 0; i < 90; i++) {
      const now = start + i * 24 * HOUR + 5 * HOUR
      const y = new Date(now - 24 * HOUR).toISOString().slice(0, 10)
      const messages = aftnDay(now, y).messages.filter((m) => m.wrong_heading).length
      const reports = day(now, y, 'metar', true).reports.filter((r) => r.aftn?.wrong_heading).length
      if (messages !== 2 || reports !== 2) wrongDays.push(`${y}: ${messages} messages, ${reports} reports`)
    }
    expect(wrongDays).toEqual([])
  }, 20_000)

  it("leave CDP2's own reports unchecked and flag what CDP2 sent (D9)", () => {
    for (const now of moments) {
      const y = new Date(now - 24 * HOUR).toISOString().slice(0, 10)
      const page = day(now, y, 'metar', true)
      const mine = page.reports.filter((r) => r.aftn?.state === 'not_checked')
      expect(mine, y).toHaveLength(5) // the half hours 21:30 to 23:30
      expect(mine.every((r) => r.logged_at.slice(11, 13) >= '21')).toBe(true)
      expect(mine.every((r) => r.cdps.join() === 'CDP2' && r.aftn?.cdp === 'CDP1')).toBe(true)
      expect(page.aftn?.metar.not_checked).toBe(5)
      const messages = aftnDay(now, y)
      expect(messages.sender).toBe('CDP1')
      const fromCdp2 = messages.messages.filter((m) => m.cdp === 'CDP2')
      expect(fromCdp2.map((m) => [m.originator, m.report?.kind])).toEqual([['XXXXYYYY', 'MET REPORT']])
      expect(messages.files.find((f) => f.cdp === 'CDP2')).toMatchObject({ found: true, messages: 1 })
      const recent = Date.parse(fromCdp2[0]!.filed_at!) > now - 24 * HOUR
      const item = aftnProblems(now, true).find((p) => p.code === 'aftn_other_cdp')
      expect(item?.params, `${new Date(now).toISOString()}`).toEqual(
        recent ? { n: 1, cdp: 'CDP2', sender: 'CDP1' } : undefined,
      )
    }
  }, 20_000)

  it('show the AFTN status only to signed-in users, and every sent report within its window', () => {
    for (const now of moments.slice(0, 20)) {
      const y = new Date(now - 24 * HOUR).toISOString().slice(0, 10)
      const pub = day(now, y, 'metar')
      expect(pub.aftn ?? null).toBeNull()
      expect(pub.reports.every((r) => r.aftn === undefined)).toBe(true)
      expect(aftnProblems(now, false)).toEqual([])
      for (const r of day(now, y, 'metreport', true).reports) {
        if (r.aftn?.state !== 'sent') continue
        const lag = Date.parse(r.aftn.filed_at!) - Date.parse(r.logged_at)
        expect(lag).toBeGreaterThanOrEqual(-5 * 60_000)
        expect(lag).toBeLessThanOrEqual(30 * 60_000)
      }
    }
  })
})
