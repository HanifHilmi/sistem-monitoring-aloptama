import { describe, expect, it } from 'vitest'
import type { TopoLine, TopoLink, TopoNode } from '@/api/types'
import { BOX } from './topology'
import { spread, waysOf } from './topologyLines'

const node = (id: string, x: number, y: number): TopoNode => ({ id, name: id, icon: 'box', x, y })
const link = (a: string, b: string, type: TopoLine = 'cable'): TopoLink => ({ id: `${a}-${b}`, a, b, type })

type Piece = { flat: boolean; at: number; lo: number; hi: number; id: string }
/** The straight pieces of a drawn way: round corners count as corners, bridges as part of their piece. */
function piecesOf(id: string, d: string): Piece[] {
  let [x, y] = [0, 0]
  const points: [number, number][] = []
  for (const [, c, rest] of d.matchAll(/([MHVQa])([^MHVQa]*)/g)) {
    const n = rest!.trim().split(/ /).map(Number)
    if (c === 'M') points.push(([x, y] = [n[0]!, n[1]!]))
    else if (c === 'H') x = n[0]!
    else if (c === 'V') y = n[0]!
    else if (c === 'a') x += n[5]!
    else {
      points.push([n[0]!, n[1]!])
      ;[x, y] = [n[2]!, n[3]!]
    }
  }
  points.push([x, y])
  return points.slice(1).map(([bx, by], i) => {
    const [ax, ay] = points[i]!
    const flat = ay === by
    expect(flat || ax === bx, d).toBe(true)
    return flat
      ? { id, flat, at: ay, lo: Math.min(ax, bx), hi: Math.max(ax, bx) }
      : { id, flat, at: ax, lo: Math.min(ay, by), hi: Math.max(ay, by) }
  })
}
/** Where two cables run into each other or one ends on another. A plain crossing is not in it. */
function joints(nodes: TopoNode[], links: TopoLink[]): string[] {
  const all = [...waysOf(nodes, links)].flatMap(([id, w]) => piecesOf(id, w.d))
  return all.flatMap((p, i) =>
    all.slice(i + 1).flatMap((q) => {
      if (p.id === q.id) return []
      const same = p.flat === q.flat && Math.abs(p.at - q.at) < 5 && p.lo < q.hi && q.lo < p.hi
      const into = (a: Piece, at: number) => Math.min(at - a.lo, a.hi - at)
      const deep = Math.min(into(p, q.at), into(q, p.at))
      const ends = p.flat !== q.flat && deep >= 0 && deep < 4
      return same || ends ? [`${p.id} and ${q.id}`] : []
    }),
  )
}

/** Which cables run behind a box. */
function hidden(nodes: TopoNode[], links: TopoLink[]): string[] {
  return [...waysOf(nodes, links)].flatMap(([id, w]) =>
    piecesOf(id, w.d).flatMap((p) =>
      nodes
        .filter((n) => {
          const [at, along] = p.flat ? [n.y, n.x] : [n.x, n.y]
          const [high, long] = p.flat ? [BOX.h, BOX.w] : [BOX.w, BOX.h]
          return Math.abs(p.at - at) < high / 2 && p.lo < along + long / 2 && p.hi > along - long / 2
        })
        .map((n) => `${id} behind ${n.id}`),
    ),
  )
}

describe('one line', () => {
  const way = (a: [number, number], b: [number, number], type: TopoLine = 'cable') =>
    waysOf([node('a', ...a), node('b', ...b)], [link('a', 'b', type)]).get('a-b')!.d

  it('goes straight up or straight across, from edge to edge', () => {
    expect(way([100, 0], [140, 200])).toBe('M120 30V170')
    expect(way([0, 100], [400, 120], 'power')).toBe('M95 110H305')
    expect(way([400, 120], [0, 100], 'serial')).toBe('M95 110H305')
  })
  it('goes round two corners where the boxes are not beside each other', () => {
    expect(way([0, 0], [400, 200])).toBe('M95 0H194Q200 0 200 6V194Q200 200 206 200H305')
  })
  it('is straight where the boxes stand almost level', () => {
    const links = [link('a', 'b'), link('a', 'c')]
    const ways = waysOf([node('a', 0, 0), node('b', 400, -14), node('c', 400, 200)], links)
    expect(ways.get('a-b')!.d).toMatch(/^M95 -?\d+H305$/)
  })
  it('is one straight line through the air', () => {
    expect(way([0, 0], [400, 200], 'radio')).toBe('M0 0L400 200')
    expect(way([0, 0], [400, 200], 'wireless')).toBe('M0 0L400 200')
  })
  it('goes along the edges through a network too', () => {
    expect(way([0, 100], [400, 100], 'cloud')).toBe('M95 100H305')
  })
})

describe('several cables', () => {
  it('have places of their own on a box, in the order of where they go', () => {
    expect(spread([50, 50, 50], 16, 0, 100)).toEqual([34, 50, 66])
    expect(spread([10, 60, 61], 16, 0, 100)).toEqual([10, 53, 69])
    expect(spread([0, 0, 0], 16, 0, 100)).toEqual([0, 16, 32])
    expect(spread([50, 40], 16, 0, 100, [1, 99])).toEqual([24, 40]) // the heavy one stays where it is
    expect(spread([50, 50, 50, 50, 50], 16, 30, 70)).toEqual([30, 40, 50, 60, 70])
  })

  // a hub with everything on its two sides, as on a station's own drawing
  const nodes = [
    node('hub', 600, 460),
    node('pc1', 320, 420),
    node('pc2', 320, 510),
    node('pc3', 320, 600),
    node('mast', 510, 340),
    node('air', 820, 340),
    node('router', 820, 460),
    node('cdp1', 600, 590),
    node('cdp2', 810, 590),
  ]
  const links = [
    link('pc1', 'hub'),
    link('pc2', 'hub'),
    link('hub', 'pc3', 'serial'),
    link('mast', 'hub'),
    link('hub', 'air'),
    link('hub', 'router'),
    link('cdp1', 'hub'),
    link('cdp2', 'hub', 'power'),
  ]
  it('never run into each other', () => {
    expect(joints(nodes, links)).toEqual([])
    const drawn = [...waysOf(nodes, links).values()].map((w) => w.d).join(' ')
    expect(drawn).not.toContain('a5') // and here none has to cross another
    expect(waysOf(nodes, links).get('hub-router')!.d).toBe('M695 460H725') // a lone neighbour stays straight
  })
  it('share one longer bridge over cables that run close together', () => {
    const cross = [
      node('a', 0, 0),
      node('b', 600, 0),
      ...[0, 1].flatMap((i) => [node(`c${i}`, 300 + 180 * i, -200), node(`d${i}`, 300 + 180 * i, 200)]),
    ]
    const near = cross.map((n) => (n.id.endsWith('1') ? { ...n, x: 306 } : n))
    const d = waysOf(near, [link('a', 'b'), link('c0', 'd0'), link('c1', 'd1')]).get('a-b')!.d
    expect(d).toBe('M95 0H295a8 5 0 0 1 16 0H505')
  })
  it('keep apart when the same two boxes have two', () => {
    const two = [link('hub', 'router'), { ...link('hub', 'router', 'power'), id: 'power' }]
    expect(joints(nodes, two)).toEqual([])
    expect([...waysOf(nodes, two).values()].map((w) => w.d)).toEqual(['M695 452H725', 'M695 468H725'])
  })
  it('go over each other with a bridge where they have to cross', () => {
    const cross = [node('a', 0, 0), node('b', 600, 0), node('c', 300, -200), node('d', 300, 200)]
    const ways = waysOf(cross, [link('a', 'b'), link('c', 'd')])
    expect(ways.get('a-b')!.d).toBe('M95 0H295a5 5 0 0 1 10 0H505')
    expect(ways.get('c-d')!.d).toBe('M300 -170V170')
  })
  it('swap places on a box where that saves a crossing', () => {
    // both go up from the same side: one to the box beside it, one past that box to the far one
    const nodes = [node('from', 0, 200), node('near', 240, 90), node('far', 490, 0)]
    const ways = waysOf(nodes, [link('from', 'far', 'serial'), link('from', 'near', 'serial')])
    const bridges =
      [...ways.values()]
        .map((w) => w.d)
        .join(' ')
        .match(/a5/g) ?? []
    expect(bridges.length).toBeLessThanOrEqual(1)
  })
  it('keep apart wherever the hub is dragged', () => {
    for (let x = 540; x <= 660; x += 10)
      for (let y = 420; y <= 500; y += 10) {
        const moved = nodes.map((n) => (n.id === 'hub' ? { ...n, x, y } : n))
        expect(joints(moved, links), `${x} ${y}`).toEqual([])
      }
  })
  it('skip a line whose other end is gone, and stay on a side that is full', () => {
    expect(waysOf([node('a', 0, 0)], [link('a', 'b')]).size).toBe(0)
    const many = Array.from({ length: 9 }, (_, i) => node(`n${i}`, 500, i * 80))
    const ways = waysOf(
      [node('hub', 0, 320), ...many],
      many.map((n) => link('hub', n.id)),
    )
    for (const w of ways.values()) {
      const y = Number(/^M\S+ ([\d.]+)/.exec(w.d)![1])
      expect(Math.abs(y - 320)).toBeLessThanOrEqual(BOX.h / 2 - 8)
    }
  })
})

describe('a box in the way', () => {
  // four boxes on top of each other, as in a rack
  const rack = [0, 1, 2, 3].map((i) => node(`r${i}`, 200, i * 70))

  it('is gone around, so that nobody thinks the cable belongs to it', () => {
    expect(waysOf(rack, [link('r0', 'r2')]).get('r0-r2')!.d).toBe('M105 0H97Q91 0 91 6V134Q91 140 97 140H105')
    // and a cable to the next one stays straight
    expect(waysOf(rack, [link('r0', 'r1')]).get('r0-r1')!.d).toBe('M200 30V40')
  })
  it('is gone around on the free side', () => {
    const wall = [node('w0', 0, 0), node('w1', 0, 70), node('w2', 0, 140)]
    expect(waysOf([...rack, ...wall], [link('r0', 'r2')]).get('r0-r2')!.d).toContain('H303')
  })
  it('is gone around by several cables without a joint or a crossing', () => {
    const links = [link('r3', 'r0', 'power'), link('r3', 'r1', 'power'), link('r3', 'r2', 'power')]
    expect(hidden(rack, links)).toEqual([])
    expect(joints(rack, links)).toEqual([])
    expect([...waysOf(rack, links).values()].map((w) => w.d).join(' ')).not.toContain('a5')
  })
  it('makes a cable turn once where that is the way past it', () => {
    const nodes = [node('a', 0, 0), node('b', 400, 300), node('c', 200, 300), node('d', 200, 150)]
    expect(hidden(nodes, [link('a', 'b')])).toEqual([])
  })
  it('never hides a cable, wherever a box is dragged', () => {
    const others = [node('pc', 500, 0), node('hub', 500, 140), node('far', 760, 210)]
    const links = [
      link('r3', 'r0'),
      link('r3', 'r1'),
      link('r0', 'hub'),
      link('r2', 'hub'),
      link('hub', 'far'),
    ]
    for (let x = 440; x <= 560; x += 20)
      for (let y = 80; y <= 260; y += 20) {
        const nodes = [...rack, ...others].map((n) => (n.id === 'hub' ? { ...n, x, y } : n))
        expect([...hidden(nodes, links), ...joints(nodes, links)], `${x} ${y}`).toEqual([])
      }
  })
})
