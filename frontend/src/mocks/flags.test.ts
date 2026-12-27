import { afterEach, describe, expect, it, vi } from 'vitest'
import type { FlagChange, FlagPreview, FlagRow } from '@/api/types'
import { components } from './admin'
import { minutes, status } from './data'
import { flagsRoute } from './flags'

const NOW = Date.parse('2026-11-08T06:00:30Z')
const call = (path: string, method = 'GET', body: unknown = null) =>
  flagsRoute(path, new URL(`http://x/api${path}`), method, body, 'andi')!
const baro = () => components().find((c) => c.site === '22' && c.type === 'BARO')!.id
const state = (now: number) =>
  status(now)
    .sites.find((s) => s.slug === '22')!
    .components.find((c) => c.type === 'BARO')!

// PRD v2.23: a flag without an end, as the server treats it. Browser tests lean on this sample.
describe('a sample flag that is still running', () => {
  afterEach(() => vi.useRealTimers())

  it('loses every new minute until it is ended', async () => {
    vi.useFakeTimers({ now: NOW })
    const draft = {
      component_ids: [baro()],
      start: '2026-11-07T22:00:00Z',
      end: null,
      reason: 'sensor_fault',
      note: 'No spare part.',
    }
    const plan = flagsRoute(
      '/admin/flags/preview',
      new URL(`http://x/?components=${baro()}&from=2026-11-07T22:00:00Z`),
      'GET',
      null,
      'andi',
    )!
    expect(((await plan.json()) as FlagPreview).days).toEqual({ from: '2026-11-07', to: '2026-11-08' })
    const noEnd = { ...draft, end: undefined }
    expect(call('/admin/flags', 'POST', noEnd).status).toBe(422)
    const { flag } = (await call('/admin/flags', 'POST', draft).json()) as FlagChange
    expect(flag.end).toBeNull()
    expect(((await call('/admin/flags').json()) as FlagRow[])[0]!.id).toBe(flag.id) // running ones first
    expect(state(NOW)).toMatchObject({ status: 'flagged', reason: 'sensor_fault' })
    const day = () => minutes('2026-11-08', 'component:22:BARO', Date.now())
    expect(day().valid).toBe(0)
    const lost = [...day().codes].filter((c) => c === 'g').length
    vi.setSystemTime(NOW + 3_600_000)
    expect([...day().codes].filter((c) => c === 'g').length).toBe(lost + 60)

    const ended = (await call(`/admin/flags/${flag.id}`, 'PATCH', {
      ...draft,
      end: '2026-11-08T05:00:00Z',
    }).json()) as FlagChange
    expect(ended.flag.end).toBe('2026-11-08T05:00:00.000Z')
    expect(ended.job!.params.from).toBe('2026-11-08') // the day before keeps its figures
    expect(state(Date.now()).status).toBe('valid')
    expect(day().valid).toBeGreaterThan(0)
    await call(`/admin/flags/${flag.id}`, 'DELETE').json()
  })
})
