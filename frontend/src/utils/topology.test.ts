import { describe, expect, it } from 'vitest'
import type { TopoArea, TopoLink, TopoNode } from '@/api/types'
import {
  areaOf,
  bounds,
  byArea,
  draftOf,
  fitView,
  linePath,
  looksLikeAddress,
  namesOf,
  neighbours,
  silentLines,
  zoomView,
} from './topology'

const node = (id: string, x: number, y: number, more: Partial<TopoNode> = {}): TopoNode => ({
  id,
  name: id,
  icon: 'box',
  x,
  y,
  kind: 'free',
  own_name: null,
  ...more,
})
const area = (id: string, x: number, y: number, w: number, h: number, kind: TopoArea['kind'] = 'area') => ({
  id,
  kind,
  label: id,
  left: null,
  right: null,
  x,
  y,
  w,
  h,
})
const link = (id: string, a: string, b: string): TopoLink => ({ id, a, b, type: 'cable' })

describe('the lines', () => {
  it('goes straight up, straight across, or round a corner', () => {
    expect(linePath({ x: 100, y: 0 }, { x: 140, y: 200 }, 'cable')).toBe('M120 0V200')
    expect(linePath({ x: 0, y: 100 }, { x: 400, y: 120 }, 'power')).toBe('M0 110H400')
    expect(linePath({ x: 0, y: 0 }, { x: 400, y: 200 }, 'cable')).toBe('M0 0H200V200H400')
  })
  it('a radio link is as the waves go', () =>
    expect(linePath({ x: 0, y: 0 }, { x: 40, y: 200 }, 'radio')).toBe('M0 0L40 200'))
})

describe('the view', () => {
  it('shows all of a drawing in the middle', () => {
    const box = bounds({ areas: [area('a', 0, 0, 1000, 500)], nodes: [node('n', 1100, 100)] })!
    expect(box).toEqual({ x: 0, y: 0, w: 1195, h: 500 })
    const v = fitView(box, 800, 600, 20)
    expect(v.k).toBeCloseTo(760 / 1195)
    expect(v.x).toBeCloseTo(20)
  })
  it('an empty drawing has no bounds', () => expect(bounds({ areas: [], nodes: [] })).toBeNull())
  it('zooms around the pointer, within its limits', () => {
    const v = zoomView({ x: 10, y: 20, k: 1 }, 1.5, 110, 220)
    expect((110 - v.x) / v.k).toBeCloseTo(100)
    expect((220 - v.y) / v.k).toBeCloseTo(200)
    expect(zoomView(v, 100, 0, 0).k).toBe(2)
  })
})

describe('areas', () => {
  const areas = [
    area('strip', 0, 0, 900, 80, 'runway'),
    area('big', 0, 100, 600, 400),
    area('in', 50, 150, 250, 200),
  ]
  it('a thing belongs to the smallest area it stands in, and never to the runway', () => {
    expect(areaOf(areas, { x: 100, y: 200 })?.id).toBe('in')
    expect(areaOf(areas, { x: 500, y: 200 })?.id).toBe('big')
    expect(areaOf(areas, { x: 100, y: 40 })).toBeNull()
  })
  it('the list goes by area, with the rest at the end', () => {
    const d = { areas, nodes: [node('out', 800, 300), node('b', 500, 300), node('a', 400, 300)], links: [] }
    expect(byArea(d).map((g) => [g.area?.id, g.nodes.map((n) => n.id)])).toEqual([
      ['big', ['a', 'b']],
      [undefined, ['out']],
    ])
  })
})

describe('what is connected', () => {
  const d = {
    areas: [],
    nodes: ['site', 'slave', 'master', 'hub', 'server'].map((n, i) => node(n, i * 300, 0)),
    links: [
      link('1', 'site', 'slave'),
      link('2', 'slave', 'master'),
      link('3', 'master', 'hub'),
      link('4', 'hub', 'server'),
    ],
  }
  it('names each thing once, and counts those of the same name', () => {
    const twice = { ...d, links: [...d.links, link('5', 'slave', 'site')] }
    expect(neighbours(twice, 'slave').map((n) => n.id)).toEqual(['site', 'master'])
    expect(namesOf([node('x', 0, 0), node('y', 0, 0), { ...node('z', 0, 0), name: 'x' }])).toBe('x ×2, y')
  })
  it('a silent site marks its lines up to the first thing others use too', () => {
    const more = { ...d, links: [...d.links, link('6', 'master', 'server')] }
    expect([...silentLines(more, ['site'], new Set())]).toEqual(['1', '2'])
  })
  it('and stops at what SIMOLA hears from, for the fault is not behind it', () =>
    expect([...silentLines(d, ['site'], new Set(['slave']))]).toEqual(['1']))
})

it('a thing is saved with a name only when it has one of its own here', () => {
  const nodes = [
    node('a', 0, 0, { kind: 'site', site: '04', name: 'Runway 04', own_name: 'Runway 04' }),
    node('b', 0, 0, { kind: 'site', site: '22', name: 'North end', own_name: 'Runway 22' }),
    node('c', 0, 0, { name: 'Hub' }),
  ]
  const draft = draftOf({ areas: [], nodes, links: [] }, 4)
  expect(draft.version).toBe(4)
  expect(draft.nodes.map((n) => n.name)).toEqual([null, 'North end', 'Hub'])
})

it('knows an address in a name, as the server does', () => {
  for (const name of ['CDP 192.0.2.10', '10.1.2.3', 'PC 192.168.0', '02:00:5e:10:00:01', 'http://awos'])
    expect(looksLikeAddress(name), name).toBe(true)
  for (const name of ['CDP1', 'Radio 2.4 GHz', 'AWOS CAT.III', 'Version 1.2.3', 'Radiolink 22/04'])
    expect(looksLikeAddress(name), name).toBe(false)
})
