import { describe, expect, it } from 'vitest'
import type { StatusResponse } from '@/api/types'
import { systemTone } from './systemTone'

type Cdp = StatusResponse['cdps'][number]
const cdp = (over: Partial<Cdp> = {}): Cdp => ({
  code: 'CDP1',
  data_flow: 'producing',
  last_data_minute: null,
  reachability: 'reachable',
  rtt_ms: 4,
  ...over,
})
const status = (cdps: Cdp[], statuses: string[]): StatusResponse => ({
  generated_at: '2026-12-10T08:00:00Z',
  grace_minutes: 3,
  ingestion_stale: false,
  ingestion: [],
  cdps,
  sites: [
    {
      code: 'RWY21',
      slug: '21',
      last_data_minute: null,
      no_data: false,
      components_online: 0,
      components_total: statuses.length,
      components: statuses.map((s, i) => ({
        type: `C${i}`,
        is_dcp: false,
        status: s as StatusResponse['sites'][number]['components'][number]['status'],
        last_valid_minute: null,
      })),
    },
  ],
  last_data_minute: null,
})

describe('a system menu’s colour', () => {
  it('is green when data flows and every sensor is valid', () => {
    expect(systemTone(status([cdp(), cdp({ code: 'CDP2' })], ['valid', 'valid']))).toBe('ok')
  })
  it('is amber when some sensor is not valid', () => {
    expect(systemTone(status([cdp()], ['valid', 'field_missing']))).toBe('warn')
  })
  it('stays green for a sensor under a flag that is still running: a known fault', () => {
    expect(systemTone(status([cdp()], ['valid', 'flagged']))).toBe('ok')
    expect(systemTone(status([cdp()], ['flagged', 'field_missing']))).toBe('warn')
  })
  it('is red when a CDP isn’t producing data', () => {
    expect(systemTone(status([cdp(), cdp({ code: 'CDP2', data_flow: 'not_producing' })], ['valid']))).toBe(
      'bad',
    )
  })
  it('is red when a fetched CDP (WIDB) has no connection', () => {
    const lost = cdp({ data_flow: 'unknown', contact: { state: 'lost', since: null, last_fetch: null } })
    expect(systemTone(status([lost], ['unknown']))).toBe('bad')
  })
})
