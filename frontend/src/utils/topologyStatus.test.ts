import { expect, it } from 'vitest'
import type { AwosNet, NetworkResponse, StatusResponse, TopoNode } from '@/api/types'
import { statusesOf } from './topologyStatus'

const t = (key: string, named?: Record<string, unknown>) => (named ? `${key} ${JSON.stringify(named)}` : key)
const node = (id: string, more: Partial<TopoNode>): TopoNode => ({
  id,
  name: id,
  icon: 'box',
  x: 0,
  y: 0,
  ...more,
})
const component = (type: string, status: string) => ({ type, status })
const live = {
  cdps: [
    { code: 'CDP1', data_flow: 'producing', last_data_minute: 'T1' },
    { code: 'CDP2', data_flow: 'stopped', last_data_minute: 'T2' },
    { code: 'CDP3', data_flow: 'producing', contact: { state: 'lost', since: 'T3' } },
  ],
  sites: [
    { slug: '04', no_data: false, components: [component('A', 'valid'), component('B', 'missing')] },
    { slug: '22', no_data: true, last_data_minute: 'T4', components: [component('A', 'missing')] },
    {
      slug: 'middle',
      no_data: false,
      components: [component('A', 'valid'), component('B', 'flagged'), component('C', 'not_in_service')],
    },
  ],
} as unknown as StatusResponse
const net = {
  aftn: { state: 'stopped', since: 'T5' },
  lines: [{ line: 'intranet', state: 'none', since: null }],
} as unknown as NetworkResponse
const cdp = (code: string | null) => ({ kind: 'equipment', equipment: { cdp: code } }) as Partial<TopoNode>

it('gives a status only to what SIMOLA reads', () => {
  const nodes = [
    node('s04', { kind: 'site', site: '04' }),
    node('s22', { kind: 'site', site: '22' }),
    node('mid', { kind: 'site', site: 'middle' }),
    node('cdp1', cdp('CDP1')),
    node('cdp2', cdp('CDP2')),
    node('cdp3', cdp('CDP3')),
    node('ups', cdp(null)),
    node('hub', { kind: 'free' }),
    node('aftn', { kind: 'aftn' }),
    node('server', { kind: 'intranet' }),
  ]
  const s = statusesOf(nodes, live, net, t)
  expect(Object.fromEntries(Object.entries(s).map(([id, x]) => [id, x.tone]))).toEqual({
    s04: 'warn',
    s22: 'bad',
    mid: 'ok', // a sensor under a running mark is a known fault
    cdp1: 'ok',
    cdp2: 'bad',
    cdp3: 'bad',
    aftn: 'bad',
  })
  expect(s.s04!.text).toContain('{"n":1,"total":2}')
  expect([s.s22!.since, s.cdp3!.since, s.aftn!.since]).toEqual(['T4', 'T3', 'T5'])
})
it('and none at all before anything is read', () =>
  expect(statusesOf([node('s04', { kind: 'site', site: '04' })], null, null, t)).toEqual({}))

it('says what the computer inside the AWOS network found', () => {
  const device = (id: number, state: string, more = {}) => ({
    ...{ id, state, via: 'computer', alert: true, since: null, delay_ms: null, before: [], cut_by: null },
    ...more,
  })
  const awos = {
    computer: { id: 1, name: 'PC', state: 'silent', since: 'T0' },
    devices: [
      device(2, 'up', { delay_ms: 2.6 }),
      device(3, 'up'), // there, but it ignores pings
      device(4, 'self', { since: 'T1' }),
      device(5, 'self', { since: 'T2', alert: false }),
      device(6, 'before'),
      device(7, 'unknown'),
      device(8, 'up', { via: 'tailscale' }),
      device(9, 'self', { via: 'tailscale', since: 'T3' }),
      device(10, 'self', { since: 'T4' }),
    ],
  } as unknown as AwosNet
  const at = (id: number, code: string | null = null) =>
    node(`n${id}`, { kind: 'equipment', equipment: { id, cdp: code } } as Partial<TopoNode>)
  const nodes = [1, 2, 3, 4, 5, 6, 7, 8, 9, 99].map((id) => at(id))
  const s = statusesOf([...nodes, at(10, 'CDP1')], live, net, t, awos)
  expect(s.n1).toMatchObject({ tone: 'warn', text: 'topology.status.pc_silent', since: 'T0' })
  expect(s.n2).toMatchObject({ tone: 'ok', text: 'topology.status.answers {"ms":3}' })
  expect([s.n3!.tone, s.n3!.text.split(' ')[0]]).toEqual(['ok', 'topology.status.present'])
  expect(s.n4).toMatchObject({ tone: 'bad', since: 'T1' })
  expect(s.n5).toMatchObject({ tone: 'off', since: 'T2' }) // somebody may have switched it off
  expect(s.n6!.text).toContain('cutOff')
  expect(s.n7!.text).toContain('unknown')
  expect([s.n8!.text, s.n9!.text].map((x) => x.split(' ')[0])).toEqual([
    'topology.status.online',
    'topology.status.offline',
  ])
  expect(s.n99).toBeUndefined()
  // a CDP's dot goes on saying whether its data comes
  expect(s.n10).toMatchObject({ tone: 'ok', text: 'topology.status.data' })
})
