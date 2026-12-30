// The ways of the lines in the drawing of a topology (FR-REG-010). Radio and wireless lines are straight. Cables, and the
// lines through a provider's network, go along the edges of the paper, and each has a way of its own: its own place on a
// box, its own track, and a small bridge where it has to cross another. Two never run into each other, so nobody reads a
// joint that isn't there. For the same reason they go around the boxes they don't belong to: a cable that passes behind a
// box looks connected to it.
import type { TopoArea, TopoLink, TopoNode } from '@/api/types'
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
  /** its order on the side */
  order: number
}
/** A cable between two boxes. Its form follows from the two sides it leaves from: facing each other it goes straight or
 * turns twice between the boxes, on the same side it goes around them, and otherwise it turns once. */
interface Cable {
  id: string
  from: End
  to: End
  /** where it turns, when it turns twice: the best place, and how far it may go from there */
  track: number
  best: number
  lo: number
  hi: number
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
const AROUND = 14 // how far from the boxes a cable goes around them
const BRIDGE = 5
const CORNER = 6

const straight = (l: TopoLink) => l.type === 'radio' || l.type === 'wireless'
const beside = (s: Side) => s === 'left' || s === 'right'
const further = (s: Side) => (s === 'left' || s === 'top' ? -1 : 1)
const middleOf = (e: End) => (beside(e.side) ? e.node.y : e.node.x)
const reachOf = (e: End) => (beside(e.side) ? BOX.h : BOX.w) / 2 - EDGE
/** the edge a side lies on: a place for left and right, a height for top and bottom */
const edgeOf = (n: TopoNode, s: Side) =>
  beside(s) ? n.x + (further(s) * BOX.w) / 2 : n.y + (further(s) * BOX.h) / 2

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

/** The points a cable goes through. */
function pointsOf(c: Cable, track = c.track): Point[] {
  const { from: a, to: b } = c
  const point = (e: End) =>
    beside(e.side) ? { x: edgeOf(e.node, e.side), y: e.at } : { x: e.at, y: edgeOf(e.node, e.side) }
  const [p, q] = [point(a), point(b)]
  if (beside(a.side) !== beside(b.side))
    return [p, beside(a.side) ? { x: q.x, y: p.y } : { x: p.x, y: q.y }, q]
  if (a.at === b.at && a.side !== b.side) return [p, q]
  return beside(a.side)
    ? [p, { x: track, y: p.y }, { x: track, y: q.y }, q]
    : [p, { x: p.x, y: track }, { x: q.x, y: track }, q]
}
const turnsTwice = (c: Cable) => pointsOf(c).length === 4
function piecesOf(c: Cable, track = c.track): Piece[] {
  const points = pointsOf(c, track)
  return points.slice(1).map((b, i) => {
    const a = points[i]!
    return a.y === b.y
      ? { flat: true, at: a.y, lo: Math.min(a.x, b.x), hi: Math.max(a.x, b.x) }
      : { flat: false, at: a.x, lo: Math.min(a.y, b.y), hi: Math.max(a.y, b.y) }
  })
}
/** How many boxes the pieces run behind. */
function behind(own: Piece[], boxes: TopoNode[]): number {
  let n = 0
  for (const p of own)
    for (const b of boxes) {
      const [at, along] = p.flat ? [b.y, b.x] : [b.x, b.y]
      const [high, long] = p.flat ? [BOX.h, BOX.w] : [BOX.w, BOX.h]
      if (Math.abs(p.at - at) < high / 2 + 4 && p.lo < along + long / 2 && p.hi > along - long / 2) n++
    }
  return n
}

/** The cable between two boxes when it leaves them from these sides, or null where that makes no way. */
function formOf(id: string, a: TopoNode, b: TopoNode, [s, t]: [Side, Side], boxes: TopoNode[]): Cable | null {
  const [p, q] = [edgeOf(a, s), edgeOf(b, t)]
  const place = (n: TopoNode, side: Side) => (beside(side) ? n.y : n.x)
  // a cable that can go straight keeps its place, and the others make room
  const facing = beside(s) === beside(t) && s !== t
  const level = facing && Math.abs(place(a, s) - place(b, t)) < (beside(s) ? BOX.h : BOX.w) - 16
  const end = (node: TopoNode, other: TopoNode, side: Side): End => {
    const [own, far] = [place(node, side), place(other, side)]
    const want = level ? (own + far) / 2 : own
    // around the boxes: the nearest one is the innermost, so it leaves at the end of the side that it goes to
    const order = s === t ? Math.sign(far - own || 1) * (1e6 - Math.abs(far - own)) : far
    return { node, side, want, weight: level ? 20 : 1, at: want, order }
  }
  const cable = { id, from: end(a, b, s), to: end(b, a, t), track: 0, best: 0, lo: 0, hi: 0 }
  if (facing) {
    if (further(s) * (q - p) < 0) return null
    const best = Math.round((p + q) / 2)
    const room = Math.abs(q - p) / 2 - TRACK / 2
    return { ...cable, track: best, best, lo: best - room, hi: best + room }
  }
  if (s === t) {
    // beyond both boxes, and beyond every box that stands in the way
    const out = further(s)
    const start = (out > 0 ? Math.max(p, q) : Math.min(p, q)) + out * AROUND
    let best = { track: start, n: Infinity }
    for (let i = 0; i < 60 && best.n; i++) {
      const track = start + out * i * (TRACK / 2)
      const n = behind(piecesOf(cable, track), boxes)
      if (n < best.n) best = { track, n }
    }
    const [near, far] = [best.track - (out * TRACK) / 6, best.track + out * 20 * TRACK]
    return { ...cable, track: best.track, best: best.track, lo: Math.min(near, far), hi: Math.max(near, far) }
  }
  // one turn: each end has to look towards the other
  if (further(s) * (place(b, t) - p) < AROUND || further(t) * (place(a, s) - q) < AROUND) return null
  return cable
}
const SIDES: Side[] = ['left', 'right', 'top', 'bottom']
/** The usual way between two boxes, and the others in case it is in the way there: the best one first. */
interface Choice {
  usual: Cable | null
  others: () => Cable[]
}
function choiceOf(l: TopoLink, one: TopoNode, two: TopoNode, boxes: TopoNode[]): Choice {
  const [dx, dy] = [Math.abs(one.x - two.x), Math.abs(one.y - two.y)]
  const above = dx < BOX.w - 16
  const across = (!above && dy < BOX.h - 16) || (!above && dx >= BOX.w + 16)
  const [a, b] = (across ? one.x <= two.x : one.y <= two.y) ? [one, two] : [two, one]
  const sides: [Side, Side] = across ? ['right', 'left'] : ['bottom', 'top']
  if (dx < BOX.w && dy < BOX.h) return { usual: fallback(l.id, a, b, sides), others: () => [] }
  const first = formOf(l.id, a, b, sides, boxes)
  const usual = first && clear(first, boxes) ? first : null
  let others: Cable[] | null = null
  const cost = (c: Cable) => {
    const hidden = clear(c, boxes) ? 0 : behind(piecesOf(c), boxes)
    const pieces = piecesOf(c)
    return hidden * 2000 + pieces.reduce((n, p) => n + p.hi - p.lo, 0) + pieces.length * 20
  }
  return {
    usual,
    others: () =>
      (others ??= SIDES.flatMap((s) => SIDES.map((t): [Side, Side] => [s, t]))
        .filter(([s, t]) => !usual || s !== sides[0] || t !== sides[1])
        .flatMap((x) => formOf(l.id, a, b, x, boxes) ?? [])
        .map((c) => ({ c, cost: cost(c) }))
        .sort((x, y) => x.cost - y.cost)
        .map((x) => x.c)),
  }
}
/** Two boxes that lie on each other have no way between them: a cable from edge to edge, as short as it is. */
function fallback(id: string, a: TopoNode, b: TopoNode, [s, t]: [Side, Side]): Cable {
  const end = (node: TopoNode, side: Side): End => {
    const at = beside(side) ? (a.y + b.y) / 2 : (a.x + b.x) / 2
    return { node, side, want: at, weight: 20, at, order: at }
  }
  const best = Math.round((edgeOf(a, s) + edgeOf(b, t)) / 2)
  return { id, from: end(a, s), to: end(b, t), track: best, best, lo: best, hi: best }
}
/** Moves the track to the nearest place where the cable runs behind no box, and says whether there is one. */
function clear(c: Cable, boxes: TopoNode[]): boolean {
  if (!turnsTwice(c)) return !behind(piecesOf(c), boxes)
  for (const track of tracksOf(c, 24))
    if (!behind(piecesOf(c, track), boxes)) {
      c.track = c.best = track
      return true
    }
  return false
}
/** The tracks a cable may take, the best place first and then ever further from it. */
function* tracksOf(c: Cable, reach: number): Generator<number> {
  const step = Math.max(1, Math.min(TRACK / 2, Math.floor((c.hi - c.lo) / 4)))
  yield c.best
  for (let i = 1; i <= reach; i++)
    for (const track of [c.best - i * step, c.best + i * step])
      if (track >= c.lo && track <= c.hi) yield track
}

/** Every cable gets its own place on each side of a box; one that is alone there goes straight where it can. */
function placeEnds(cables: Cable[]) {
  const sides = new Map<string, End[]>()
  for (const c of cables)
    for (const e of [c.from, c.to]) {
      const key = `${e.node.id} ${e.side}`
      sides.set(key, [...(sides.get(key) ?? []), e])
    }
  for (const ends of sides.values()) {
    ends.sort((a, b) => a.order - b.order || a.want - b.want)
    const [e] = ends
    if (!e) continue
    const places = spread(
      ends.map((x) => x.want),
      beside(e.side) ? APART.side : APART.end,
      middleOf(e) - reachOf(e),
      middleOf(e) + reachOf(e),
      ends.map((x) => x.weight),
    )
    ends.forEach((x, i) => (x.at = places[i]!))
  }
  const alone = (e: End) => sides.get(`${e.node.id} ${e.side}`)!.length === 1
  for (const { from, to } of cables) {
    if (beside(from.side) !== beside(to.side) || from.side === to.side) continue
    for (const [e, other] of [
      [to, from],
      [from, to],
    ] as const)
      if (e.at !== other.at && alone(e) && Math.abs(other.at - middleOf(e)) <= reachOf(e)) e.at = other.at
    // almost level is level: a turn of two or three points looks like a mistake
    if (Math.abs(from.at - to.at) <= 4) from.at = to.at = Math.round((from.at + to.at) / 2)
  }
}

/** Whether two pieces cross well inside both, and whether one ends on the other, which would look like a joint. */
function meet(a: Piece, b: Piece): 'cross' | 'touch' | null {
  const into = (p: Piece, at: number) => Math.min(at - p.lo, p.hi - at)
  const least = Math.min(into(a, b.at), into(b, a.at))
  return least > BRIDGE + 1 ? 'cross' : least > -4 ? 'touch' : null
}
const COST = { same: 1000, touch: 300, box: 60, close: 30, cross: 20, border: 15, away: 0.05 }
function costOf(own: Piece[], others: Piece[], boxes: TopoNode[], borders: Piece[]): number {
  let cost = behind(own, boxes) * COST.box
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
    for (const o of borders)
      if (p.flat === o.flat && Math.abs(p.at - o.at) < 4 && p.lo < o.hi && o.lo < p.hi) cost += COST.border
  }
  return cost
}
/** Each cable that turns twice takes the track where it is least in the way, starting from the best place. */
function placeTracks(cables: Cable[], nodes: TopoNode[], areas: TopoArea[]) {
  const pieces = new Map<string, Piece[]>()
  // the shortest first, so that a longer one goes around it
  const long = (c: Cable) => piecesOf(c).reduce((n, p) => n + p.hi - p.lo, 0)
  const around = (c: Cable) => c.from.side === c.to.side
  const turning = cables
    .filter(turnsTwice)
    .sort((a, b) => Number(around(a)) - Number(around(b)) || (around(a) ? long(a) - long(b) : 0))
  for (const c of cables) if (!turning.includes(c) || !around(c)) pieces.set(c.id, piecesOf(c))
  const borders = areas.flatMap((a): Piece[] => [
    ...[a.x, a.x + a.w].map((at) => ({ flat: false, at, lo: a.y, hi: a.y + a.h })),
    ...[a.y, a.y + a.h].map((at) => ({ flat: true, at, lo: a.x, hi: a.x + a.w })),
  ])
  const reach = cables.length > 100 ? 6 : 24
  for (let round = 0; round < 4; round++) {
    let moved = false
    for (const c of turning) {
      const others = cables.flatMap((o) => (o === c ? [] : (pieces.get(o.id) ?? [])))
      let best = { track: c.track, cost: Infinity }
      for (const track of tracksOf(c, reach)) {
        // the tracks go ever further from the best place, so none after this one can be better
        if (Math.abs(track - c.best) * COST.away >= best.cost) break
        const cost = costOf(piecesOf(c, track), others, nodes, borders) + Math.abs(track - c.best) * COST.away
        if (cost < best.cost) best = { track, cost }
      }
      if (best.track === c.track && pieces.has(c.id)) continue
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

/** How often a cable runs behind a box, or so near another one that it looks joined to it. */
function faultsOf(c: Cable, cables: Cable[], pieces: Map<string, Piece[]>, nodes: TopoNode[]): number {
  const own = pieces.get(c.id)!
  const into = (p: Piece, at: number) => Math.min(at - p.lo, p.hi - at)
  let n = behind(own, nodes)
  for (const o of cables) {
    if (o === c) continue
    for (const p of own)
      for (const q of pieces.get(o.id)!)
        if (p.flat === q.flat) n += Math.abs(p.at - q.at) < 5 && p.lo < q.hi && q.lo < p.hi ? 1 : 0
        else {
          const deep = Math.min(into(p, q.at), into(q, p.at))
          n += deep >= 0 && deep < 4 ? 1 : 0
        }
  }
  return n
}
/** How often two cables cross. */
const crossings = (a: Piece[], b: Piece[]) =>
  a.reduce((n, p) => n + b.filter((q) => p.flat !== q.flat && meet(p, q) === 'cross').length, 0)
/** Lays every cable. One that still runs behind a box or looks joined to another, because of the room the others take,
 * tries its other ways, and the drawing keeps whatever is best. */
function lay(choices: Choice[], nodes: TopoNode[], areas: TopoArea[]) {
  const attempt = (cables: Cable[]) => {
    for (const c of cables) c.track = c.best
    placeEnds(cables)
    const pieces = placeTracks(cables, nodes, areas)
    const faults = cables.map((c) => faultsOf(c, cables, pieces, nodes))
    return { cables, pieces, faults, sum: faults.reduce((a, b) => a + b, 0) }
  }
  let best = attempt(choices.map((c) => c.usual ?? c.others()[0]!))
  if (choices.length > 100) return best
  let left = best.sum ? 10 : 0
  choices.forEach((choice, i) => {
    if (!best.faults[i]) return
    const now = best.cables[i]
    for (const other of [choice.usual, ...choice.others().slice(0, 4)]) {
      if (!other || other === now || !best.faults[i] || !left) continue
      left--
      const next = attempt(best.cables.map((c, n) => (n === i ? other : c)))
      if (next.sum < best.sum) best = next
    }
  })
  best = attempt(best.cables) // the last try moved the ends of the others

  // two cables that leave a box side by side and still cross: once is enough, or not at all with their places swapped
  const total = (of: typeof best) =>
    of.cables.reduce(
      (n, a, i) =>
        n +
        of.cables.slice(i + 1).reduce((m, b) => m + crossings(of.pieces.get(a.id)!, of.pieces.get(b.id)!), 0),
      0,
    )
  let tries = 6
  const { cables } = best
  cables.forEach((a, i) => {
    for (const b of cables.slice(i + 1)) {
      const pair = [a.from, a.to].flatMap((x) =>
        [b.from, b.to].filter((y) => x.node === y.node && x.side === y.side).map((y) => [x, y] as const),
      )
      if (!pair.length || !tries || crossings(best.pieces.get(a.id)!, best.pieces.get(b.id)!) < 2) continue
      for (const [x, y] of pair) {
        tries--
        const swap = () => ([x.order, y.order] = [y.order, x.order])
        const before = total(best)
        swap()
        const next = attempt(cables)
        if (next.sum <= best.sum && total(next) < before) {
          best = next
          break
        }
        swap()
        best = attempt(cables)
      }
    }
  })
  return best
}

/** The way of every line whose two ends are in the drawing. */
export function waysOf(nodes: TopoNode[], links: TopoLink[], areas: TopoArea[] = []): Map<string, Way> {
  const places = new Map(nodes.map((n) => [n.id, n]))
  const ways = new Map<string, Way>()
  const choices: Choice[] = []
  for (const l of links) {
    const [a, b] = [places.get(l.a), places.get(l.b)]
    if (!a || !b) continue
    if (straight(l))
      ways.set(l.id, {
        d: `M${a.x} ${a.y}L${b.x} ${b.y}`,
        mid: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 },
      })
    else choices.push(choiceOf(l, a, b, nodes))
  }
  const { cables, pieces } = lay(choices, nodes, areas)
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
    const longest = [...own].sort((a, b) => b.hi - b.lo - (a.hi - a.lo))[0]!
    const half = (longest.lo + longest.hi) / 2
    ways.set(c.id, {
      d: draw(pointsOf(c), over),
      mid: longest.flat ? { x: half, y: longest.at } : { x: longest.at, y: half },
    })
  }
  return ways
}
