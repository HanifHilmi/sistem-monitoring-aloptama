// The drawing of a system's topology (FR-REG-010): its geometry and what follows from it. Nothing here is stored.
import type { TopoArea, TopoLink, TopoNode, TopologyDraft } from '@/api/types'

/** Every thing is a box of this size around its middle. */
export const BOX = { w: 190, h: 60 }
export const GRID = 10
export const snap = (v: number) => Math.round(v / GRID) * GRID

export interface Point {
  x: number
  y: number
}
export interface Rect extends Point {
  w: number
  h: number
}
export interface Drawing {
  areas: TopoArea[]
  nodes: TopoNode[]
  links: TopoLink[]
}

/** What the whole drawing takes up; null when there is nothing in it. */
export function bounds(d: Pick<Drawing, 'areas' | 'nodes'>): Rect | null {
  const boxes: Rect[] = [
    ...d.areas,
    ...d.nodes.map((n) => ({ x: n.x - BOX.w / 2, y: n.y - BOX.h / 2, w: BOX.w, h: BOX.h })),
  ]
  if (!boxes.length) return null
  const x = Math.min(...boxes.map((b) => b.x))
  const y = Math.min(...boxes.map((b) => b.y))
  return {
    x,
    y,
    w: Math.max(...boxes.map((b) => b.x + b.w)) - x,
    h: Math.max(...boxes.map((b) => b.y + b.h)) - y,
  }
}

export interface View extends Point {
  /** how large: 1 is one pixel for one unit */
  k: number
}
export const ZOOM = { least: 0.2, most: 2, fit: 1.15 }

/** The view that shows all of ``box``, in the middle of a stage of that size. */
export function fitView(box: Rect, width: number, height: number, margin: number): View {
  const k = Math.max(
    ZOOM.least,
    Math.min((width - 2 * margin) / box.w, (height - 2 * margin) / box.h, ZOOM.fit),
  )
  return { k, x: (width - box.w * k) / 2 - box.x * k, y: (height - box.h * k) / 2 - box.y * k }
}
/** The same view at another size, with the point (x, y) of the stage staying where it is. */
export function zoomView(v: View, by: number, x: number, y: number): View {
  const k = Math.min(ZOOM.most, Math.max(ZOOM.least, v.k * by))
  return { k, x: x - ((x - v.x) * k) / v.k, y: y - ((y - v.y) * k) / v.k }
}

/**
 * Where the card of a chosen thing opens, all in pixels of the stage: beside it, on the side with room. It may lie on the
 * thing itself when that fills the stage, but never on ``keep``, the handles one pulls to move or resize it.
 */
export function cardSpot(
  box: Rect,
  card: { w: number; h: number },
  stage: { w: number; h: number },
  keep: Point[],
) {
  const [edge, gap] = [8, 14]
  const within = (v: number, most: number) => Math.max(edge, Math.min(v, most - edge))
  const shared = (a: number, b: number, c: number, d: number) => Math.max(0, Math.min(b, d) - Math.max(a, c))
  const [right, below] = [box.x + box.w, box.y + box.h]
  const spots = [
    [right + gap, box.y],
    [box.x - card.w - gap, box.y],
    [box.x, box.y - card.h - gap],
    [box.x, below + gap],
    [stage.w, edge],
    [edge, edge],
    [stage.w, stage.h],
  ].map(([x, y]) => {
    const [left, top] = [within(x!, stage.w - card.w), within(y!, stage.h - card.h)]
    const covers = keep.some(
      (p) => p.x > left - 16 && p.x < left + card.w + 16 && p.y > top - 16 && p.y < top + card.h + 16,
    )
    const lies = shared(left, left + card.w, box.x, right) * shared(top, top + card.h, box.y, below)
    return { left, top, cost: lies + (covers ? 1e9 : 0) }
  })
  const { left, top } = spots.reduce((best, s) => (s.cost < best.cost ? s : best))
  return { left, top }
}

export const inside = (r: Rect, p: Point) => p.x > r.x && p.x < r.x + r.w && p.y > r.y && p.y < r.y + r.h
/** The area a thing stands in: the smallest, when areas lie in each other. The runway is only a picture. */
export function areaOf(areas: TopoArea[], p: Point): TopoArea | null {
  return (
    areas.filter((a) => a.kind === 'area' && inside(a, p)).sort((a, b) => a.w * a.h - b.w * b.h)[0] ?? null
  )
}
export const boxAt = (nodes: TopoNode[], p: Point, not?: string) =>
  nodes.find((n) => n.id !== not && Math.abs(n.x - p.x) < BOX.w / 2 && Math.abs(n.y - p.y) < BOX.h / 2)

/** What a thing is connected to, each once. */
export function neighbours(d: Drawing, id: string): TopoNode[] {
  const ids = new Set(d.links.flatMap((l) => (l.a === id ? [l.b] : l.b === id ? [l.a] : [])))
  return d.nodes.filter((n) => ids.has(n.id))
}

/** Their names in one line; things of the same name are counted. */
export function namesOf(nodes: { name: string }[]): string {
  const count = new Map<string, number>()
  for (const n of nodes) count.set(n.name, (count.get(n.name) ?? 0) + 1)
  return [...count].map(([name, n]) => (n > 1 ? `${name} ×${n}` : name)).join(', ')
}

/**
 * The lines a site's data no longer comes over: from the site on, through everything that has just two lines and that
 * SIMOLA knows nothing about, to the first thing that others use as well. Where on that way the fault is, SIMOLA can't
 * tell.
 */
export function silentLines(d: Drawing, sites: string[], known: Set<string>): Set<string> {
  const out = new Set<string>()
  for (const site of sites) {
    let at = [site]
    while (at.length) {
      const next: string[] = []
      for (const id of at)
        for (const l of d.links) {
          if (out.has(l.id) || (l.a !== id && l.b !== id)) continue
          out.add(l.id)
          const other = l.a === id ? l.b : l.a
          const lines = d.links.filter((x) => x.a === other || x.b === other).length
          if (lines === 2 && !known.has(other)) next.push(other)
        }
      at = next
    }
  }
  return out
}

export type DeadLine = 'silent' | 'behind'

/**
 * The lines that lead nowhere because of devices that don't answer (FR-NET-006): every network line at such a device,
 * and at everything that the computer that checks can only reach through it. Two boxes of one piece of equipment are
 * one place. The same rule as the server's (simola.awosnet). `silent`: the last piece of the way to the fault; `behind`:
 * what was cut off with it.
 */
export function deadLines(d: Drawing, computer: number, silent: number[]): Map<string, DeadLine> {
  const places = new Map(d.nodes.map((n) => [n.id, n.equipment ? `e${n.equipment.id}` : n.id]))
  const lines = d.links
    .filter((l) => l.type === 'cable' || l.type === 'wireless')
    .map((l) => ({ id: l.id, a: places.get(l.a) ?? l.a, b: places.get(l.b) ?? l.b }))
  const dead = new Set(silent.map((id) => `e${id}`))
  const reach = (without: Set<string>) => {
    const seen = new Set([`e${computer}`])
    const todo = [...seen]
    for (let at = todo.pop(); at !== undefined; at = todo.pop())
      for (const l of lines) {
        const to = l.a === at ? l.b : l.b === at ? l.a : null
        if (to === null || seen.has(to) || without.has(to)) continue
        seen.add(to)
        todo.push(to)
      }
    return seen
  }
  const still = reach(dead)
  const lost = new Set([...reach(new Set())].filter((p) => !still.has(p)))
  return new Map(
    lines
      .filter((l) => lost.has(l.a) || lost.has(l.b))
      .map((l) => [l.id, lost.has(l.a) && lost.has(l.b) ? 'behind' : 'silent']),
  )
}

/** The network lines at the computer that checks: nothing answers it, so the fault is likely there. */
export function ownLines(d: Drawing, computer: number): string[] {
  const boxes = new Set(d.nodes.filter((n) => n.equipment?.id === computer).map((n) => n.id))
  return d.links
    .filter((l) => (l.type === 'cable' || l.type === 'wireless') && (boxes.has(l.a) || boxes.has(l.b)))
    .map((l) => l.id)
}

/** An address in the range Tailscale gives its devices: SIMOLA knows such a device from its own Tailscale. */
export const onTailscale = (address: string | null | undefined): boolean =>
  addressesOf(address).some((a) => {
    const m = a.match(/^100\.(\d{1,3})\.\d{1,3}\.\d{1,3}$/)
    return !!m && Number(m[1]) >= 64 && Number(m[1]) <= 127
  })

/** The things by the area they stand in, in the order of the page; those in no area come last. */
export function byArea(d: Drawing): { area: TopoArea | null; nodes: TopoNode[] }[] {
  const order = (a: Point, b: Point) => a.y - b.y || a.x - b.x
  const groups = new Map<TopoArea | null, TopoNode[]>()
  for (const a of d.areas.filter((x) => x.kind === 'area').sort(order)) groups.set(a, [])
  groups.set(null, [])
  for (const n of [...d.nodes].sort(order)) groups.get(areaOf(d.areas, n))!.push(n)
  return [...groups].map(([area, nodes]) => ({ area, nodes })).filter((g) => g.nodes.length)
}

/** The drawing as it is saved. A thing keeps no name of its own unless it was given one here. */
export function draftOf(d: Drawing, version: number): TopologyDraft {
  return {
    version,
    areas: d.areas,
    nodes: d.nodes.map((n) => ({
      id: n.id,
      kind: n.kind ?? 'free',
      equipment: n.equipment?.id ?? null,
      site: n.site ?? null,
      name: n.name === n.own_name ? null : n.name,
      icon: n.icon,
      x: n.x,
      y: n.y,
      address: n.address ?? null,
      check: n.check ?? null,
    })),
    links: d.links,
  }
}

/** The server refuses these too (simola.equipment.ADDRESS): names are public. */
const ADDRESS =
  /(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?!\d)|(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}(?!\d)|(?<![0-9a-f])(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}(?![0-9a-f])|\w+:\/\//i
export const looksLikeAddress = (name: string) => ADDRESS.test(name)
/** What an address may be made of (simola.topology.Node). */
export const ADDRESS_FIELD = /^[0-9A-Za-z.:/, _-]*$/
/** At most this many of one thing (simola.topology.MAX_ADDRESSES). */
export const MAX_ADDRESSES = 6
/** A thing's addresses, one by one: a computer in two networks has two. */
export const addressesOf = (address: string | null | undefined): string[] => [
  ...new Set(
    (address ?? '')
      .split(',')
      .map((a) => a.trim().replace(/\s+/g, ' '))
      .filter(Boolean),
  ),
]
/** What a box says under its name, in as many lines as there are: a problem first, then the addresses, then the rest. */
export function underName(
  status: { tone: string; text: string } | undefined,
  addresses: string[],
  lines: number,
): { text: string; address: boolean }[] {
  const said = status ? [{ text: status.text, address: false }] : []
  if (!addresses.length) return said
  const problem = status && status.tone !== 'ok' ? said : []
  const left = lines - problem.length
  const shown = addresses.slice(0, left).map((text) => ({ text, address: true }))
  const more = addresses.length - shown.length
  if (more && shown.length) shown[shown.length - 1]!.text += ` +${more}`
  return [...problem, ...shown]
}
