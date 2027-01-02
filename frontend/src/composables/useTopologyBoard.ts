import { computed, ref } from 'vue'
import type {
  TopoArea,
  TopoCheck,
  TopoIcon,
  TopoLine,
  TopoLink,
  TopoNode,
  Topology,
  TopoWaiting,
} from '@/api/types'
import { inside, snap, type Drawing, type Point } from '@/utils/topology'

export type Selection = { kind: 'node' | 'link' | 'area'; id: string }
export type NewThing =
  | { from: 'tray'; item: TopoWaiting }
  | { from: 'palette'; icon: TopoIcon; name: string }
  | { from: 'area'; name: string }
  | { from: 'runway' }

type State = Drawing & { tray: TopoWaiting[] }
const copy = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T

/**
 * The drawing on the screen, and every change an Admin makes to it (FR-REG-010). Changes stay here until the page
 * saves them: nothing is sent from this file. Each change can be undone.
 */
export function useTopologyBoard() {
  const state = ref<State>({ areas: [], nodes: [], links: [], tray: [] })
  const past = ref<string[]>([])
  const editing = ref(false)
  const selected = ref<Selection | null>(null)
  /** the kind of the next line */
  const line = ref<TopoLine>('cable')

  function show(t: Topology) {
    state.value = copy({ areas: t.areas, nodes: t.nodes, links: t.links, tray: t.tray ?? [] })
    past.value = []
    selected.value = null
  }

  const pick = (kind: Selection['kind']) =>
    computed(() => (selected.value?.kind === kind ? selected.value.id : null))
  const nodeId = pick('node')
  const linkId = pick('link')
  const areaId = pick('area')
  const node = computed(() => state.value.nodes.find((n) => n.id === nodeId.value) ?? null)
  const link = computed(() => state.value.links.find((l) => l.id === linkId.value) ?? null)
  const area = computed(() => state.value.areas.find((a) => a.id === areaId.value) ?? null)
  const byId = (id: string) => state.value.nodes.find((n) => n.id === id)

  /** Before a change: what "undo" goes back to. */
  function remember() {
    past.value.push(JSON.stringify(state.value))
    if (past.value.length > 100) past.value.shift()
  }
  function undo() {
    const last = past.value.pop()
    if (!last) return
    state.value = JSON.parse(last) as State
    selected.value = null
  }

  /** An id nothing in the drawing has. */
  function fresh(prefix: string): string {
    const { areas, nodes, links } = state.value
    const used = new Set([...areas, ...nodes, ...links].map((x) => x.id))
    let i = 1
    while (used.has(`${prefix}${i}`)) i++
    return `${prefix}${i}`
  }

  function add(thing: NewThing, at: Point) {
    remember()
    const [x, y] = [snap(at.x), snap(at.y)]
    if (thing.from === 'area' || thing.from === 'runway') {
      const runway = thing.from === 'runway'
      const [w, h] = runway ? [900, 80] : [300, 160]
      const a: TopoArea = {
        id: fresh('a'),
        kind: runway ? 'runway' : 'area',
        label: runway ? null : thing.name,
        left: null,
        right: null,
        x: snap(x - w / 2),
        y: snap(y - h / 2),
        w,
        h,
      }
      state.value.areas.push(a)
      selected.value = { kind: 'area', id: a.id }
      return
    }
    const n: TopoNode =
      thing.from === 'tray'
        ? { ...thing.item, id: fresh('n'), x, y, own_name: thing.item.name, address: null }
        : {
            id: fresh('n'),
            kind: 'free',
            name: thing.name,
            icon: thing.icon,
            x,
            y,
            own_name: null,
            site: null,
            equipment: null,
            address: null,
          }
    if (thing.from === 'tray') state.value.tray = state.value.tray.filter((w) => w !== thing.item)
    state.value.nodes.push(n)
    selected.value = { kind: 'node', id: n.id }
  }

  const sameThing = (n: TopoNode, w: TopoWaiting | TopoNode) =>
    n.kind === w.kind &&
    (n.equipment?.id ?? null) === (w.equipment?.id ?? null) &&
    (n.site ?? null) === (w.site ?? null)

  /** Every box the same thing has in the drawing. */
  const boxesOf = (n: TopoNode) => state.value.nodes.filter((x) => sameThing(x, n))

  /** Takes a thing out of the drawing. SIMOLA's own goes back to the tray, unless it still stands somewhere else. */
  function removeNode(id: string) {
    const n = byId(id)
    if (!n) return
    remember()
    const s = state.value
    s.nodes = s.nodes.filter((x) => x.id !== id)
    s.links = s.links.filter((l) => l.a !== id && l.b !== id)
    if (n.kind && n.kind !== 'free' && !s.nodes.some((x) => sameThing(x, n))) {
      if (n.kind !== 'equipment' || n.equipment?.in_service)
        s.tray.push({
          kind: n.kind,
          name: n.own_name ?? n.name,
          icon: n.icon,
          site: n.site ?? null,
          equipment: n.equipment ?? null,
        })
    }
    selected.value = null
  }
  function removeLink(id: string) {
    remember()
    state.value.links = state.value.links.filter((l) => l.id !== id)
    selected.value = null
  }
  /** An area goes; what stands in it stays. */
  function removeArea(id: string) {
    remember()
    state.value.areas = state.value.areas.filter((a) => a.id !== id)
    selected.value = null
  }
  function removeSelected() {
    const s = selected.value
    if (s?.kind === 'node') removeNode(s.id)
    else if (s?.kind === 'link') removeLink(s.id)
    else if (s) removeArea(s.id)
  }

  /** A second end of the same thing, such as a radio link that stands in two places. */
  function again(id: string) {
    const n = byId(id)
    if (!n) return
    remember()
    const twin = { ...copy(n), id: fresh('n'), x: n.x + 40, y: n.y + 80 }
    state.value.nodes.push(twin)
    selected.value = { kind: 'node', id: twin.id }
  }

  function connect(a: string, b: string, type: TopoLine = line.value): boolean {
    const same = (l: TopoLink) => l.type === type && ((l.a === a && l.b === b) || (l.a === b && l.b === a))
    if (a === b || !byId(a) || !byId(b) || state.value.links.some(same)) return false
    remember()
    state.value.links.push({ id: fresh('l'), a, b, type })
    return true
  }

  function change(id: string, d: Partial<TopoNode>) {
    const n = byId(id)
    if (!n) return
    remember()
    Object.assign(n, d)
  }
  /** Another name. A piece of equipment has one name, so every box of it gets it, and the registry when it is saved. */
  function rename(id: string, name: string) {
    const n = byId(id)
    if (!n || n.name === name) return
    remember()
    for (const x of n.kind === 'equipment' ? boxesOf(n) : [n]) x.name = name
  }
  /** Whether a piece of equipment is checked on the AWOS's network, and how: every box of it says the same. */
  function check(id: string, how: TopoCheck | null) {
    const n = byId(id)
    if (!n || n.kind !== 'equipment' || (n.check ?? null) === how) return
    remember()
    for (const x of boxesOf(n)) x.check = how
  }
  function changeLink(id: string, type: TopoLine) {
    const l = state.value.links.find((x) => x.id === id)
    if (!l || l.type === type) return
    remember()
    l.type = type
  }
  function changeArea(id: string, d: Partial<TopoArea>) {
    const a = state.value.areas.find((x) => x.id === id)
    if (!a) return
    remember()
    Object.assign(a, d)
  }

  /** An area and what stands in it, as they are before they move. */
  function membersOf(id: string) {
    const a = state.value.areas.find((x) => x.id === id)
    return a ? state.value.nodes.filter((n) => inside(a, n)).map((n) => ({ id: n.id, x: n.x, y: n.y })) : []
  }

  return {
    state,
    editing,
    selected,
    line,
    node,
    link,
    area,
    canUndo: computed(() => past.value.length > 0),
    show,
    byId,
    remember,
    undo,
    add,
    again,
    removeNode,
    removeLink,
    removeArea,
    removeSelected,
    connect,
    boxesOf,
    rename,
    change,
    check,
    changeLink,
    changeArea,
    membersOf,
  }
}
export type TopologyBoard = ReturnType<typeof useTopologyBoard>
