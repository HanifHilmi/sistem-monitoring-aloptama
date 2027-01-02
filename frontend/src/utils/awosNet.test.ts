import { describe, expect, it } from 'vitest'
import type { AwosDevice, AwosNet, TopoLine, TopoNode } from '@/api/types'
import {
  allSilentSince,
  bothSides,
  faults,
  groupsOf,
  lastAnswering,
  markClass,
  markOf,
  switchedOff,
  takenAlong,
  whereText,
} from './awosNet'
import { deadLines, onTailscale, ownLines } from './topology'

const device = (id: number, more: Partial<AwosDevice> = {}): AwosDevice => ({
  ...{ id, name: `D${id}`, icon: 'box', cdp: null, via: 'computer', alert: true, area: null, group: null },
  ...{ over: 'cable', before: [], state: 'up', since: null, cut_by: null, delay_ms: 1, usual_ms: null },
  ...{ measured: 0, up: 0, runs: [] },
  ...more,
})
const net = (...devices: AwosDevice[]): AwosNet => ({
  ...{ system: 'X', from: '', to: '', measuring_since: null, cdps: [] },
  computer: { id: 1, name: 'PC', state: 'reporting', since: null },
  devices,
})
const link = device(3, { group: 3, over: 'wireless', before: [2], state: 'self', since: 'T1' })
const camera = device(4, { group: 3, before: [2, 3], state: 'before', cut_by: 3 })
const office = device(5, { alert: false, state: 'self', since: 'T2' })
const here = device(2)

describe('the AWOS network in words', () => {
  it('groups the devices by the radio link they are reached through', () => {
    expect(
      groupsOf(net(here, office, link, camera)).map((g) => [g.radio?.id, g.devices.map((d) => d.id)]),
    ).toEqual([
      [undefined, [2, 5]],
      [3, [3, 4]],
    ])
  })
  it('explains the fault once, with what it took along, and leaves out a computer that is off', () => {
    const n = net(here, office, link, camera)
    expect(faults(n)).toEqual([link])
    expect(takenAlong(n, link)).toEqual([camera])
    expect(switchedOff(n)).toEqual([office])
    expect([whereText(link), whereText(camera), whereText(here)]).toEqual(['radio', 'cable', 'own'])
    expect(lastAnswering(n, link)).toBe(here)
    expect(lastAnswering(net(link), link)).toBeNull()
    // one that may be off, but takes others along, is a fault all the same
    const hub = device(6, { alert: false, state: 'self' })
    expect(faults(net(hub, device(7, { state: 'before', cut_by: 6 })))).toEqual([hub])
  })
  it('knows that the computer itself lost its connection', () => {
    expect(allSilentSince(net(here, link))).toBeNull()
    const all = (id: number, since: string) => device(id, { state: 'all', since })
    expect(allSilentSince(net(all(2, 'T1'), all(3, 'T2')))).toBe('T2')
  })
  it('marks a fault, a computer that may be off, what was cut off and what was not measured apart', () => {
    expect([here, link, office, camera, device(8, { state: 'unknown' })].map(markOf)).toEqual([
      'up',
      'down',
      'quiet',
      'behind',
      'off',
    ])
    expect((['self', 'before', 'all', 'off'] as const).map((k) => markClass(link, k))).toEqual([
      'down',
      'behind',
      'behind',
      'off',
    ])
    expect(markClass(office, 'self')).toBe('quiet')
  })
  it('tells a broken way from a computer that is off', () => {
    expect(bothSides('lost', 'up')).toBe('way')
    expect(bothSides('lost', 'self')).toBe('nobody')
    expect(bothSides('data', 'self')).toBe('inside')
    for (const [a, b] of [
      ['data', 'up'],
      ['lost', 'unknown'],
      ['unknown', 'self'],
      ['data', 'all'],
      [null, 'up'],
    ] as const)
      expect(bothSides(a, b)).toBeNull()
  })
})

describe('the drawing', () => {
  const node = (id: string, equipment: number | null): TopoNode => ({
    ...{ id, name: id, icon: 'box', x: 0, y: 0 },
    equipment: equipment ? ({ id: equipment } as TopoNode['equipment']) : null,
  })
  const line = (id: string, a: string, b: string, type: TopoLine = 'cable') => ({ id, a, b, type })
  const drawing = {
    areas: [],
    // the radio link (3) stands at both its ends
    nodes: [
      node('pc', 1),
      node('near', 3),
      node('far', 3),
      node('hub', null),
      node('cam', 4),
      node('other', 5),
    ],
    links: [
      line('a', 'pc', 'near'),
      line('b', 'near', 'far', 'wireless'),
      line('c', 'far', 'hub'),
      line('d', 'hub', 'cam'),
      line('e', 'pc', 'other'),
      line('p', 'hub', 'other', 'power'),
    ],
  }
  it('shows every line that leads nowhere because of a silent device', () => {
    // the way to it, and darker what was only cut off with it
    expect(Object.fromEntries(deadLines(drawing, 1, [3]))).toEqual({
      a: 'silent',
      b: 'behind',
      c: 'behind',
      d: 'behind',
    })
    expect(Object.fromEntries(deadLines(drawing, 1, [4]))).toEqual({ d: 'silent' })
    expect(deadLines(drawing, 1, []).size).toBe(0)
  })
  it('looks at the computer itself when nothing answers it', () => {
    expect(ownLines(drawing, 1)).toEqual(['a', 'e'])
  })
  it('knows an address of Tailscale', () => {
    expect(onTailscale('192.0.2.1, 100.64.0.9')).toBe(true)
    expect(onTailscale('100.127.1.1')).toBe(true)
    for (const a of ['100.63.0.1', '100.128.0.1', '192.0.2.100', null]) expect(onTailscale(a)).toBe(false)
  })
})
