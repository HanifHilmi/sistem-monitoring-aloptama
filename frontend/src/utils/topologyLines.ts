// The ways of the lines in the drawing of a topology (FR-REG-010). Radio and wireless lines are straight. Cables go along
// the edges of the paper, and each has a way of its own: its own place on a box, its own track between the boxes, and a
// small bridge where it has to cross another cable. Two cables never run into each other, so nobody reads a joint that
// isn't there.
import type { TopoLink, TopoNode } from '@/api/types'
import { BOX, type Point } from './topology'

export interface Way {
  d: string
  /** the middle of its longest piece */
  mid: Point
}
type Side = 'left' | 'right' | 'top' | 'bottom'
interface End {
  node: TopoNode
  side: Side
  /** where on the side it would like to be, how much that matters, and where it is */
  want: number
  weight: number
  at: number
  /** where the other end stands: the order on the side */
  far: number
}
/** A cable from the left box to the right one (`across`) or from the upper one to the lower one. */
interface Cable {
  id: string
  across: boolean
  from: End
  to: End
  /** the edges of the two boxes, and the track between them where it turns */
  start: number
  stop: number
  track: number
}
/** A piece of a cable: `flat` at the height `at`, or upright at the place `at`. */
interface Piece {
  flat: boolean
  at: number
  lo: number
  hi: number
}

const EDGE = 8 // a cable stays this far from the corners of a box
const APART = { side: 16, end: 24 } // between two cables on a box's side, and on its top or bottom
const TRACK = 12 // between two tracks, or half of it where the boxes stand close together
const BRIDGE = 5
const CORNER = 6

const straight = (l: TopoLink) => l.type === 'radio' || l.type === 'wireless'

/** Puts things that have an order as near as possible to where they want to be, ``gap`` apart, between lo and hi. */
export function spread(want: number[], gap: number, lo: number, hi: number, weight?: number[]): number[] {
  const step = want.length > 1 ? Math.min(gap, (hi - lo) / (want.length - 1)) : 0
  const groups: { sum: number; w: number; n: number }[] = []
  want.forEach((w, i) => {
    const heavy = weight?.[i] ?? 1
    let g = { sum: (w - i * step) * heavy, w: heavy, n: 1 }
    for (let last = groups.at(-1); last && last.sum / last.w > g.sum / g.w; last = groups.at(-1)) {
      groups.pop()
      g = { sum: g.sum + last.sum, w: g.w + last.w, n: g.n + last.n }
    }
    groups.push(g)
  })
  const last = hi - (want.length - 1) * step
  return groups
    .flatMap((g) => Array<number>(g.n).fill(g.sum / g.w))
    .map((v, i) => Math.round(Math.min(last, Math.max(lo, v)) + i * step))
}

function cableOf(l: TopoLink, a: TopoNode, b: TopoNode): Cable {
  const [dx, dy] = [Math.abs(a.x - b.x), Math.abs(a.y - b.y)]
  const above = dx < BOX.w - 16
  const beside = !above && dy < BOX.h - 16
  const across = beside || (!above && dx >= BOX.w + 16)
  const [p, q] = (across ? a.x <= b.x : a.y <= b.y) ? [a, b] : [b, a]
  const place = (n: TopoNode) => (across ? n.y : n.x)
  const end = (node: TopoNode, other: TopoNode, side: Side): End => {
    // a cable that can go straight keeps its place, and the others make room
    const level = above || beside
    const want = level ? (place(node) + place(other)) / 2 : place(node)
    return { node, side, want, weight: level ? 20 : 1, at: want, far: place(other) }
  }
  const half = (across ? BOX.w : BOX.h) / 2
  const [start, stop] = across ? [p.x + half, q.x - half] : [p.y + half, q.y - half]
  return {
    id: l.id,
    across,
    from: end(p, q, across ? 'right' : 'bottom'),
    to: end(q, p, across ? 'left' : 'top'),
    start,
    stop,
    track: Math.round((start + stop) / 2),
  }
}

/** Every cable gets its own place on each side of a box; one that is alone there goes straight where it can. */
function placeEnds(cables: Cable[]) {
  const sides = new Map<string, End[]>()
  for (const c of cables)
    for (const e of [c.from, c.to]) {
      const key = `${e.node.id} ${e.side}`
      sides.set(key, [...(sides.get(key) ?? []), e])
    }
  const middle = (e: End) => (e.side === 'left' || e.side === 'right' ? e.node.y : e.node.x)
  const reach = (e: End) => (e.side === 'left' || e.side === 'right' ? BOX.h : BOX.w) / 2 - EDGE
  for (const ends of sides.values()) {
    ends.sort((a, b) => a.far - b.far || a.want - b.want)
    const [e] = ends
    if (!e) continue
    const gap = e.side === 'left' || e.side === 'right' ? APART.side : APART.end
    const places = spread(
      ends.map((x) => x.want),
      gap,
      middle(e) - reach(e),
      middle(e) + reach(e),
      ends.map((x) => x.weight),
    )
    ends.forEach((x, i) => (x.at = places[i]!))
  }
  const alone = (e: End) => sides.get(`${e.node.id} ${e.side}`)!.length === 1
  for (const { from, to } of cables)
    for (const [e, other] of [
      [to, from],
      [from, to],
    ] as const)
      if (e.at !== other.at && alone(e) && Math.abs(other.at - middle(e)) <= reach(e)) e.at = other.at
}

function piecesOf(c: Cable, track = c.track): Piece[] {
  const [f, t] = [c.from.at, c.to.at]
  const piece = (flat: boolean, at: number, a: number, b: number) => ({
    flat,
    at,
    lo: Math.min(a, b),
    hi: Math.max(a, b),
  })
  if (f === t) return [piece(c.across, f, c.start, c.stop)]
  return [
    piece(c.across, f, c.start, track),
    piece(!c.across, track, f, t),
    piece(c.across, t, track, c.stop),
  ]
}
/** Whether two pieces cross well inside both, and whether one ends on the other, which would look like a joint. */
function meet(a: Piece, b: Piece): 'cross' | 'touch' | null {
  const into = (p: Piece, at: number) => Math.min(at - p.lo, p.hi - at)
  const least = Math.min(into(a, b.at), into(b, a.at))
  return least > BRIDGE + 1 ? 'cross' : least > -4 ? 'touch' : null
}
const COST = { same: 1000, touch: 300, box: 60, close: 30, cross: 20, away: 0.05 }
function costOf(own: Piece[], others: Piece[], boxes: TopoNode[]): number {
  let cost = 0
  for (const p of own) {
    for (const o of others) {
      if (p.flat === o.flat) {
        const apart = Math.abs(p.at - o.at)
        if (apart < TRACK && p.lo < o.hi + 6 && o.lo < p.hi + 6)
          cost += apart < TRACK / 2 ? COST.same : COST.close
      } else {
        const m = meet(p, o)
        if (m) cost += COST[m]
      }
    }
    for (const n of boxes) {
      const [at, along] = p.flat ? [n.y, n.x] : [n.x, n.y]
      const [high, long] = p.flat ? [BOX.h, BOX.w] : [BOX.w, BOX.h]
      if (Math.abs(p.at - at) < high / 2 + 4 && p.lo < along + long / 2 && p.hi > along - long / 2)
        cost += COST.box
    }
  }
  return cost
}
/** Each cable that turns takes the track between its boxes where it is least in the way, starting from the middle. */
function placeTracks(cables: Cable[], nodes: TopoNode[]) {
  const turning = cables.filter((c) => c.from.at !== c.to.at)
  const pieces = new Map(cables.map((c) => [c.id, piecesOf(c)]))
  const reach = cables.length > 100 ? 6 : 24
  for (let round = 0; round < 4; round++) {
    let moved = false
    for (const c of turning) {
      const others = cables.flatMap((o) => (o === c ? [] : pieces.get(o.id)!))
      const boxes = nodes.filter((n) => n !== c.from.node && n !== c.to.node)
      const middle = Math.round((c.start + c.stop) / 2)
      const step = Math.max(1, Math.min(TRACK / 2, Math.floor((c.stop - c.start - TRACK) / 4)))
      let best = { track: c.track, cost: Infinity }
      for (let i = 0; i <= 2 * reach; i++) {
        const track = middle + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * step
        if (i && (track < c.start + TRACK / 2 || track > c.stop - TRACK / 2)) continue
        const cost = costOf(piecesOf(c, track), others, boxes) + Math.abs(track - middle) * COST.away
        if (cost < best.cost) best = { track, cost }
      }
      if (best.track === c.track) continue
      c.track = best.track
      pieces.set(c.id, piecesOf(c))
      moved = true
    }
    if (!moved) break
  }
  return pieces
}

/** Through the points with round corners, and with a bridge at each of ``over`` on the flat pieces. */
function draw(points: Point[], over: Point[]): string {
  const [first] = points
  let d = `M${first!.x} ${first!.y}`
  let at = first!
  const to = (p: Point) => {
    if (p.y === at.y) {
      const way = p.x > at.x ? 1 : -1
      const [lo, hi] = [Math.min(at.x, p.x) + BRIDGE, Math.max(at.x, p.x) - BRIDGE]
      const mine = over
        .filter((o) => o.y === p.y && o.x >= lo && o.x <= hi)
        .map((o) => o.x)
        .sort((a, b) => (a - b) * way)
      // cables too near each other for a bridge each share a longer one
      for (let i = 0, j = 0; i < mine.length; i = j) {
        for (j = i + 1; j < mine.length && Math.abs(mine[j]! - mine[j - 1]!) <= 2 * BRIDGE; j++);
        const span = Math.abs(mine[j - 1]! - mine[i]!) + 2 * BRIDGE
        d += `H${mine[i]! - way * BRIDGE}a${span / 2} ${BRIDGE} 0 0 ${way > 0 ? 1 : 0} ${way * span} 0`
      }
      d += `H${p.x}`
    } else d += `V${p.y}`
    at = p
  }
  points.forEach((p, i) => {
    if (!i) return
    const [before, after] = [points[i - 1]!, points[i + 1]]
    if (!after) return to(p)
    const size = (a: Point, b: Point) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y)
    const r = Math.min(CORNER, size(before, p) / 2, size(p, after) / 2)
    const near = (o: Point) => ({ x: p.x + Math.sign(o.x - p.x) * r, y: p.y + Math.sign(o.y - p.y) * r })
    to(near(before))
    at = near(after)
    d += `Q${p.x} ${p.y} ${at.x} ${at.y}`
  })
  return d
}

/** The way of every line whose two ends are in the drawing. */
export function waysOf(nodes: TopoNode[], links: TopoLink[]): Map<string, Way> {
  const places = new Map(nodes.map((n) => [n.id, n]))
  const ways = new Map<string, Way>()
  const cables: Cable[] = []
  for (const l of links) {
    const [a, b] = [places.get(l.a), places.get(l.b)]
    if (!a || !b) continue
    if (straight(l))
      ways.set(l.id, {
        d: `M${a.x} ${a.y}L${b.x} ${b.y}`,
        mid: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 },
      })
    else cables.push(cableOf(l, a, b))
  }
  placeEnds(cables)
  const pieces = placeTracks(cables, nodes)
  for (const c of cables) {
    const own = pieces.get(c.id)!
    const over = cables.flatMap((o) =>
      o === c
        ? []
        : pieces
            .get(o.id)!
            .flatMap((x) =>
              x.flat
                ? []
                : own.filter((p) => p.flat && meet(p, x) === 'cross').map((p) => ({ x: x.at, y: p.at })),
            ),
    )
    const [f, t] = [c.from.at, c.to.at]
    const ends = [
      [c.start, f],
      ...(f === t
        ? []
        : [
            [c.track, f],
            [c.track, t],
          ]),
      [c.stop, t],
    ] as [number, number][]
    const longest = [...own].sort((a, b) => b.hi - b.lo - (a.hi - a.lo))[0]!
    const half = (longest.lo + longest.hi) / 2
    ways.set(c.id, {
      d: draw(
        ends.map(([along, at]) => (c.across ? { x: along, y: at } : { x: at, y: along })),
        over,
      ),
      mid: longest.flat ? { x: half, y: longest.at } : { x: longest.at, y: half },
    })
  }
  return ways
}
