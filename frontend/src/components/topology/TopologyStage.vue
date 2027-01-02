<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { TopologyBoard } from '@/composables/useTopologyBoard'
import { usePhone } from '@/composables/usePhone'
import {
  BOX,
  GRID,
  addressesOf,
  areaOf,
  bounds,
  boxAt,
  cardSpot,
  fitView,
  snap,
  underName,
  zoomView,
  type DeadLine,
  type Point,
  type View,
} from '@/utils/topology'
import { waysOf } from '@/utils/topologyLines'
import type { TopoStatus } from '@/utils/topologyStatus'
import TopoIcon from './TopoIcon.vue'
import TopoLinePath from './TopoLinePath.vue'

// The drawing itself (FR-REG-010): looking at it, moving it, and for an Admin who is editing moving what is in it.
// It asks nothing and saves nothing: every change goes to the board.
const props = defineProps<{
  board: TopologyBoard
  statuses: Record<string, TopoStatus>
  /** the lines a site's data no longer comes over, or that lead to a device that doesn't answer */
  dead: Map<string, DeadLine>
  /** the addresses under the name, where nothing is wrong */
  addresses: boolean
  /** signed in: things open and have a status */
  details: boolean
  label: string
}>()
const { t } = useI18n()
const phone = usePhone()
const board = props.board
const { state, editing, selected, line } = board

const stage = ref<HTMLElement | null>(null)
const pop = ref<HTMLElement | null>(null)
const view = ref<View>({ x: 0, y: 0, k: 1 })
const size = ref({ w: 0, h: 480 })
const margin = computed(() => (phone.value ? 10 : 20))
/** While editing, the fitted drawing stays above the zoom buttons: they would lie on the name that moves an area. */
const foot = computed(() => (editing.value ? 44 : 0))

// ---------------------------------------------------------------------------------------------- the view
/** As tall as the drawing needs at this width, within reason. */
function measure() {
  const w = stage.value?.clientWidth ?? 0
  const box = bounds(state.value)
  const tall = window.innerHeight
  let h = Math.round(tall * (phone.value ? 0.62 : 0.74))
  if (box && w && !phone.value) {
    const need = box.h * Math.min((w - 2 * margin.value) / box.w, 1) + 2 * margin.value + foot.value
    h = Math.max(h, Math.min(need, 900))
    if (!editing.value) h = Math.min(h, Math.max(need, 360))
  }
  size.value = { w, h: Math.max(h, 340) }
}
function fit() {
  const box = bounds(state.value)
  if (!size.value.w) return
  view.value = box
    ? fitView(box, size.value.w, size.value.h - foot.value, margin.value)
    : { x: 0, y: 0, k: 0.85 }
}
/** How the drawing opens: whole; on a phone, where that is too small to read, at the area with the most in it. */
function start() {
  measure()
  fit()
  if (!phone.value || view.value.k >= 0.6) return
  const count = (id: string) =>
    state.value.nodes.filter((n) => areaOf(state.value.areas, n)?.id === id).length
  const busiest = [...state.value.areas].sort((a, b) => count(b.id) - count(a.id))[0]
  const k = 0.78
  if (busiest)
    view.value = {
      k,
      x: size.value.w / 2 - (busiest.x + Math.min(busiest.w, size.value.w / k) / 2) * k,
      y: size.value.h / 2 - (busiest.y + Math.min(busiest.h, size.value.h / k) / 2) * k,
    }
}
const zoom = (by: number, x = size.value.w / 2, y = size.value.h / 2) =>
  (view.value = zoomView(view.value, by, x, y))

/** From a place on the screen to a place in the drawing. */
function at(clientX: number, clientY: number): Point {
  const r = stage.value!.getBoundingClientRect()
  return {
    x: (clientX - r.left - view.value.x) / view.value.k,
    y: (clientY - r.top - view.value.y) / view.value.k,
  }
}
function holds(clientX: number, clientY: number): boolean {
  const r = stage.value!.getBoundingClientRect()
  return clientX > r.left && clientX < r.right && clientY > r.top && clientY < r.bottom
}
/** The middle of what is on screen, or the nearest free place right of and below it. */
function centre(): Point {
  const r = stage.value!.getBoundingClientRect()
  const p = at(r.left + r.width / 2, r.top + r.height / 2)
  while (boxAt(state.value.nodes, p)) {
    p.x += 3 * GRID
    p.y += BOX.h + 2 * GRID
  }
  return p
}
defineExpose({ at, holds, centre, start, fit })

let watcher: ResizeObserver | undefined
onMounted(() => {
  start()
  watcher = new ResizeObserver(() => {
    if (stage.value && stage.value.clientWidth !== size.value.w) start()
  })
  watcher.observe(stage.value!)
  stage.value!.addEventListener('wheel', onWheel, { passive: false })
})
onBeforeUnmount(() => watcher?.disconnect())
watch(editing, () => void nextTick(start))

/** Ctrl and the wheel, or two fingers on a touchpad: zooms. The wheel alone scrolls the page, as everywhere. */
function onWheel(e: WheelEvent) {
  if (!e.ctrlKey && !e.metaKey) return
  e.preventDefault()
  const r = stage.value!.getBoundingClientRect()
  zoom(e.deltaY < 0 ? 1.12 : 1 / 1.12, e.clientX - r.left, e.clientY - r.top)
}

// ---------------------------------------------------------------------------------------------- moving things
type Drag =
  | { kind: 'pan'; from: Point; view: Point; tap: string | null; moved: boolean }
  | { kind: 'pinch' }
  | { kind: 'node'; id: string; from: Point; was: Point; moved: boolean }
  | {
      kind: 'area' | 'size'
      id: string
      from: Point
      was: { x: number; y: number; w: number; h: number }
      members: { id: string; x: number; y: number }[]
      moved: boolean
    }
  | { kind: 'link'; id: string; to: Point; target: string | null }
  | { kind: 'pick'; id: string }
const drag = ref<Drag | null>(null)
const fingers = new Map<number, Point>()
const CLICK = 5 // pixels a click may move

function down(e: PointerEvent) {
  const el = e.target as Element
  if (e.button !== 0 || el.closest('.topo-pop, .topo-zoom')) return
  fingers.set(e.pointerId, { x: e.clientX, y: e.clientY })
  if (fingers.size === 2) {
    drag.value = { kind: 'pinch' }
    return
  }
  stage.value!.setPointerCapture(e.pointerId)
  const node = el.closest<HTMLElement>('[data-node]')?.dataset.node ?? null
  const area = el.closest<HTMLElement>('[data-area]')?.dataset.area
  const link = el.closest<SVGElement>('[data-link]')?.dataset.link
  const from = at(e.clientX, e.clientY)
  if (editing.value) {
    if (node && el.closest('.port'))
      return void (drag.value = { kind: 'link', id: node, to: from, target: null })
    const n = node && board.byId(node)
    if (n) return void (drag.value = { kind: 'node', id: n.id, from, was: { x: n.x, y: n.y }, moved: false })
    if (link) return void (drag.value = { kind: 'pick', id: link })
    const a = state.value.areas.find((x) => x.id === area)
    if (a) {
      const kind = el.closest('.corner') ? 'size' : 'area'
      const was = { x: a.x, y: a.y, w: a.w, h: a.h }
      return void (drag.value = { kind, id: a.id, from, was, members: board.membersOf(a.id), moved: false })
    }
  }
  drag.value = {
    kind: 'pan',
    from: { x: e.clientX, y: e.clientY },
    view: { x: view.value.x, y: view.value.y },
    tap: node,
    moved: false,
  }
}

function move(e: PointerEvent) {
  const d = drag.value
  if (!d) return
  const before = fingers.get(e.pointerId)
  fingers.set(e.pointerId, { x: e.clientX, y: e.clientY })
  if (d.kind === 'pinch') {
    const other = [...fingers].find(([id]) => id !== e.pointerId)?.[1]
    if (!other || !before) return
    const r = stage.value!.getBoundingClientRect()
    const apart = (p: Point) => Math.hypot(p.x - other.x, p.y - other.y)
    const middle = { x: (e.clientX + other.x) / 2 - r.left, y: (e.clientY + other.y) / 2 - r.top }
    return void zoom(apart({ x: e.clientX, y: e.clientY }) / Math.max(1, apart(before)), middle.x, middle.y)
  }
  if (d.kind === 'pan') {
    const [dx, dy] = [e.clientX - d.from.x, e.clientY - d.from.y]
    if (!d.moved && Math.hypot(dx, dy) < CLICK) return
    d.moved = true
    view.value = { k: view.value.k, x: d.view.x + dx, y: d.view.y + dy }
    return
  }
  const p = at(e.clientX, e.clientY)
  if (d.kind === 'link') {
    d.to = p
    d.target = boxAt(state.value.nodes, p, d.id)?.id ?? null
  } else if (d.kind !== 'pick') {
    const [dx, dy] = [p.x - d.from.x, p.y - d.from.y]
    if (!d.moved) {
      if (Math.hypot(dx, dy) * view.value.k < CLICK) return
      board.remember()
      d.moved = true
    }
    if (d.kind === 'node') {
      const n = board.byId(d.id)
      if (n) Object.assign(n, { x: snap(d.was.x + dx), y: snap(d.was.y + dy) })
      return
    }
    const a = state.value.areas.find((x) => x.id === d.id)
    if (!a) return
    if (d.kind === 'size') {
      a.w = Math.max(120, snap(d.was.w + dx))
      a.h = Math.max(60, snap(d.was.h + dy))
      return
    }
    a.x = snap(d.was.x + dx)
    a.y = snap(d.was.y + dy)
    for (const m of d.members)
      Object.assign(board.byId(m.id) ?? {}, { x: m.x + a.x - d.was.x, y: m.y + a.y - d.was.y })
  }
}

function up(e: PointerEvent) {
  fingers.delete(e.pointerId)
  const d = drag.value
  drag.value = null
  if (!d || e.type === 'pointercancel') return
  if (d.kind === 'pan' && !d.moved)
    selected.value = d.tap && props.details ? { kind: 'node', id: d.tap } : null
  else if (d.kind === 'pick') selected.value = { kind: 'link', id: d.id }
  else if (d.kind === 'node' && !d.moved) selected.value = { kind: 'node', id: d.id }
  else if (d.kind === 'area' && !d.moved) selected.value = { kind: 'area', id: d.id }
  else if (d.kind === 'link') {
    const target = boxAt(state.value.nodes, at(e.clientX, e.clientY), d.id)
    if (target) board.connect(d.id, target.id)
    else if (Math.hypot(d.to.x - (board.byId(d.id)?.x ?? 0), d.to.y - (board.byId(d.id)?.y ?? 0)) < BOX.w)
      selected.value = { kind: 'node', id: d.id }
  }
}

// ---------------------------------------------------------------------------------------------- by keyboard
const ARROWS: Record<string, [number, number]> = {
  ArrowLeft: [-GRID, 0],
  ArrowRight: [GRID, 0],
  ArrowUp: [0, -GRID],
  ArrowDown: [0, GRID],
}
let nudged = { id: '', at: 0 }
function key(e: KeyboardEvent) {
  const el = (e.target as Element).closest<HTMLElement>('[data-node], [data-area]')
  if (e.key === 'Escape') return void (selected.value = null)
  if (!el || (e.target as Element).closest('.topo-pop')) return
  const node = el.dataset.node
  const id = node ?? el.dataset.area!
  if (e.key === 'Enter' || e.key === ' ') {
    e.preventDefault()
    selected.value = { kind: node ? 'node' : 'area', id }
    return
  }
  if (!editing.value) return
  if (e.key === 'Delete' || e.key === 'Backspace') {
    e.preventDefault()
    if (node) board.removeNode(id)
    else board.removeArea(id)
    return
  }
  const step = ARROWS[e.key]
  if (!step) return
  e.preventDefault()
  // one "undo" takes back a whole walk of the same thing
  if (nudged.id !== id || Date.now() - nudged.at > 1000) board.remember()
  nudged = { id, at: Date.now() }
  const area = state.value.areas.find((a) => a.id === id)
  const moved = node ? [board.byId(id)] : [area, ...board.membersOf(id).map((m) => board.byId(m.id))]
  for (const thing of moved) if (thing) Object.assign(thing, { x: thing.x + step[0], y: thing.y + step[1] })
}
/** A click without a pointer, as from a screen reader. */
function click(e: MouseEvent, kind: 'node' | 'area', id: string) {
  if (e.detail === 0 && (props.details || editing.value)) selected.value = { kind, id }
}

// ---------------------------------------------------------------------------------------------- what is drawn
const places = computed(() => new Map(state.value.nodes.map((n) => [n.id, n])))
const ways = computed(() => waysOf(state.value.nodes, state.value.links, state.value.areas))
const lines = computed(() =>
  state.value.links.flatMap((l) => {
    const way = ways.value.get(l.id)
    return way ? [{ ...l, d: way.d }] : []
  }),
)
const drawn = computed(() => {
  const d = drag.value
  const from = d?.kind === 'link' ? places.value.get(d.id) : null
  return d?.kind === 'link' && from ? `M${from.x} ${from.y}L${d.to.x} ${d.to.y}` : null
})
const chosen = (kind: string, id: string) => selected.value?.kind === kind && selected.value.id === id
// Under a name of one line there is room for two lines more, under a name of two lines for one.
const long = ref(new Set<string>())
function measureNames() {
  const names = stage.value?.querySelectorAll<HTMLElement>('[data-node] .name') ?? []
  long.value = new Set(
    [...names]
      .filter((e) => e.offsetHeight > 20)
      .map((e) => e.closest<HTMLElement>('[data-node]')!.dataset.node!),
  )
}
watch(() => state.value.nodes.map((n) => n.id + n.name).join(), measureNames, { flush: 'post' })
onMounted(() => {
  measureNames()
  void document.fonts?.ready.then(measureNames)
})
const under = (n: { id: string; address?: string | null }) =>
  underName(props.statuses[n.id], props.addresses ? addressesOf(n.address) : [], long.value.has(n.id) ? 1 : 2)

// The details stand beside what is chosen, wherever there is room; on a phone they come up from below.
const dragging = computed(() => !!drag.value && 'moved' in drag.value && drag.value.moved)
const spot = ref({ left: 8, top: 8 })
watch(
  [selected, view, size, () => state.value, dragging],
  async () => {
    if (!selected.value || dragging.value || phone.value) return
    await nextTick()
    const s = selected.value
    if (!s || !pop.value) return
    let box = { x: 0, y: 0, w: 0, h: 0 }
    const keep: Point[] = [] // the handles of an area: its name moves it, its corner resizes it
    if (s.kind === 'node') {
      const n = places.value.get(s.id)
      if (n) box = { x: n.x - BOX.w / 2, y: n.y - BOX.h / 2, w: BOX.w, h: BOX.h }
    } else if (s.kind === 'area') {
      const a = state.value.areas.find((x) => x.id === s.id)
      if (a) {
        box = { x: a.x, y: a.y, w: a.w, h: a.h }
        keep.push({ x: a.x + a.w, y: a.y + a.h })
        if (a.kind === 'area') keep.push({ x: a.x + 24, y: a.y + a.h - 22 })
      }
    } else {
      const way = ways.value.get(s.id)
      if (way) box = { ...way.mid, w: 0, h: 0 }
    }
    const { x, y, k } = view.value
    const seen = (p: Point) => ({ x: p.x * k + x, y: p.y * k + y })
    spot.value = cardSpot(
      { ...seen(box), w: box.w * k, h: box.h * k },
      { w: pop.value.offsetWidth, h: pop.value.offsetHeight },
      size.value,
      keep.map(seen),
    )
  },
  { deep: true, flush: 'post' },
)
</script>

<template>
  <div
    ref="stage"
    class="topo-stage"
    :class="{ editing, dragging: !!drag }"
    :style="{
      height: `${size.h}px`,
      backgroundPosition: `${view.x}px ${view.y}px`,
      backgroundSize: `${2 * GRID * view.k}px ${2 * GRID * view.k}px`,
    }"
    role="group"
    :aria-label="label"
    data-testid="topology-stage"
    @pointerdown="down"
    @pointermove="move"
    @pointerup="up"
    @pointercancel="up"
    @keydown="key"
  >
    <div class="world" :style="{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.k})` }">
      <div
        v-for="a in state.areas"
        :key="a.id"
        class="area"
        :class="{ runway: a.kind === 'runway', chosen: chosen('area', a.id) }"
        :style="{ left: `${a.x}px`, top: `${a.y}px`, width: `${a.w}px`, height: `${a.h}px` }"
        :data-area="a.kind === 'runway' ? a.id : undefined"
        :tabindex="editing && a.kind === 'runway' ? 0 : undefined"
        :role="editing && a.kind === 'runway' ? 'button' : undefined"
        :aria-label="editing && a.kind === 'runway' ? t('topology.runway') : undefined"
        data-testid="topology-area"
        @click="click($event, 'area', a.id)"
      >
        <template v-if="a.kind === 'runway'">
          <b class="left-6">{{ a.left }}</b>
          <i aria-hidden="true" />
          <b class="right-6">{{ a.right }}</b>
        </template>
      </div>
      <svg width="10" height="10" aria-hidden="true">
        <template v-for="l in lines" :key="l.id">
          <TopoLinePath
            :kind="l.type"
            :d="l.d"
            :dead="dead.get(l.id)"
            :chosen="chosen('link', l.id)"
            :data-line="l.id"
          />
          <path v-if="editing" class="hit" :d="l.d" :data-link="l.id" />
        </template>
        <TopoLinePath v-if="drawn" :kind="line" :d="drawn" />
      </svg>
      <template v-for="a in state.areas" :key="`label-${a.id}`">
        <component
          :is="editing ? 'button' : 'span'"
          v-if="a.kind === 'area'"
          class="area-label"
          :type="editing ? 'button' : undefined"
          :style="{ left: `${a.x + 10}px`, top: `${a.y + a.h - 32}px`, maxWidth: `${a.w - 20}px` }"
          :data-area="a.id"
          @click="click($event, 'area', a.id)"
          >{{ a.label || (editing ? t('topology.unnamedArea') : '') }}</component
        >
        <span
          v-if="editing && chosen('area', a.id)"
          class="corner"
          :style="{ left: `${a.x + a.w - 9}px`, top: `${a.y + a.h - 9}px` }"
          :data-area="a.id"
          :title="t('topology.resize')"
        />
      </template>
      <div
        v-for="n in state.nodes"
        :key="n.id"
        class="node"
        :class="{
          drawn: n.kind === 'free',
          opens: details,
          chosen: chosen('node', n.id),
          target: drag?.kind === 'link' && drag.target === n.id,
          bad: statuses[n.id]?.tone === 'bad',
        }"
        :style="{ left: `${n.x - BOX.w / 2}px`, top: `${n.y - BOX.h / 2}px` }"
        :role="details ? 'button' : undefined"
        :tabindex="details ? 0 : undefined"
        :aria-label="details ? [n.name, statuses[n.id]?.text].filter(Boolean).join(', ') : undefined"
        :data-node="n.id"
        data-testid="topology-node"
        @click="click($event, 'node', n.id)"
      >
        <TopoIcon :icon="n.icon" class="h-[26px] w-[26px] shrink-0 text-ink-2" />
        <span class="min-w-0 flex-1">
          <span class="name">{{ n.name }}</span>
          <span v-if="under(n).length" class="flex items-center gap-2">
            <span class="min-w-0 flex-1">
              <span v-for="l in under(n)" :key="l.text" class="second" :class="{ num: l.address }">{{
                l.text
              }}</span>
            </span>
            <span v-if="statuses[n.id]" class="dot" :data-tone="statuses[n.id]!.tone" />
          </span>
        </span>
        <span v-if="editing" class="port" aria-hidden="true" :title="t('topology.pull')">+</span>
      </div>
    </div>

    <p
      v-if="editing && !state.nodes.length && !state.areas.length"
      class="pointer-events-none absolute inset-0 grid place-items-center p-6 text-center text-sm text-ink-3"
    >
      {{ t('topology.dropHere') }}
    </p>
    <div class="topo-zoom absolute bottom-3 left-3 flex gap-1.5">
      <button type="button" class="btn min-w-10" :aria-label="t('topology.zoomOut')" @click="zoom(1 / 1.2)">
        −
      </button>
      <button
        type="button"
        class="btn min-w-10"
        :aria-label="t('topology.zoomIn')"
        :title="t('topology.zoomHint')"
        @click="zoom(1.2)"
      >
        +
      </button>
      <button type="button" class="btn" @click="fit">{{ t('topology.fit') }}</button>
    </div>
    <div
      v-if="selected && !dragging"
      ref="pop"
      class="topo-pop"
      :style="phone ? undefined : { left: `${spot.left}px`, top: `${spot.top}px` }"
      role="dialog"
      :aria-label="t('topology.details')"
      data-testid="topology-popup"
    >
      <slot name="details" />
    </div>
  </div>
</template>

<style scoped>
.topo-stage {
  position: relative;
  overflow: hidden;
  border: 1px solid var(--s-line);
  border-radius: 0.5rem;
  background-color: var(--s-sunken);
  touch-action: none;
  user-select: none;
}
.topo-stage.editing {
  background-image: radial-gradient(var(--s-line-strong) 1px, transparent 1px);
}
.world {
  position: absolute;
  top: 0;
  left: 0;
  transform-origin: 0 0;
}
.world > svg {
  position: absolute;
  top: 0;
  left: 0;
  overflow: visible;
  pointer-events: none;
}
.area {
  position: absolute;
  border: 1px solid var(--s-line-strong);
  border-radius: 14px;
  background: color-mix(in srgb, var(--s-surface) 55%, transparent);
}
.area.runway {
  border-color: transparent;
  border-radius: 8px;
  background: color-mix(in srgb, var(--s-ink) 14%, var(--s-sunken));
}
.area.runway b {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  font-size: 24px;
  letter-spacing: 0.04em;
  color: var(--s-ink-2);
}
.area.runway i {
  position: absolute;
  top: 50%;
  right: 90px;
  left: 90px;
  border-top: 3px dashed var(--s-ink-3);
  opacity: 0.6;
}
.area.chosen {
  border-color: var(--s-accent);
}
.area-label {
  position: absolute;
  overflow: hidden;
  padding: 2px 6px;
  border: 1px solid transparent;
  border-radius: 4px;
  background: color-mix(in srgb, var(--s-surface) 55%, var(--s-sunken));
  font-size: 13px;
  line-height: 18px;
  letter-spacing: 0.04em;
  text-overflow: ellipsis;
  text-transform: uppercase;
  white-space: nowrap;
  color: var(--s-ink-3);
}
.editing .area-label {
  border-color: var(--s-line-strong);
  background: var(--s-surface);
  cursor: move;
}
.editing .area.runway {
  cursor: move;
}
.corner {
  position: absolute;
  width: 18px;
  height: 18px;
  border: 2px solid var(--s-accent);
  border-radius: 4px;
  background: var(--s-surface);
  cursor: nwse-resize;
}
.node {
  position: absolute;
  display: flex;
  width: 190px;
  height: 60px;
  align-items: center;
  gap: 10px;
  padding: 0 10px;
  border: 1px solid var(--s-line-strong);
  border-radius: 9px;
  background: var(--s-surface);
}
.node.drawn {
  border-style: dashed;
}
.node.opens {
  cursor: pointer;
}
.node.opens:hover {
  border-color: var(--s-accent);
}
.editing .node {
  cursor: grab;
}
.node.bad {
  border-color: var(--s-bad);
  background: color-mix(in srgb, var(--s-bad) 9%, var(--s-surface));
}
.node.chosen {
  border-color: var(--s-accent);
  box-shadow: 0 0 0 2px var(--s-accent);
}
.node.target {
  box-shadow: 0 0 0 3px var(--s-ok);
}
.name {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  font-size: 14px;
  line-height: 17px;
  font-weight: 500;
}
.second {
  display: block;
  overflow: hidden;
  font-size: 12.5px;
  line-height: 16px;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--s-ink-3);
}
.node.bad .second {
  color: var(--s-bad-text);
}
.dot {
  flex: none;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--s-ok);
}
.dot[data-tone='warn'] {
  background: var(--s-warn);
}
.dot[data-tone='bad'] {
  border-radius: 2px;
  background: var(--s-bad);
}
.dot[data-tone='off'] {
  border: 2px solid var(--s-ink-3);
  background: none;
}
.port {
  position: absolute;
  top: 16px;
  right: -14px;
  display: none;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--s-accent);
  color: var(--s-on-accent);
  font-size: 18px;
  font-weight: 700;
  line-height: 26px;
  text-align: center;
  cursor: crosshair;
}
.node:hover .port,
.node:focus-visible .port,
.node.chosen .port {
  display: block;
}
.hit {
  fill: none;
  stroke: transparent;
  stroke-width: 18;
  pointer-events: stroke;
  cursor: pointer;
}
.topo-pop {
  position: absolute;
  z-index: 5;
  width: 19rem;
  max-height: calc(100% - 16px);
  overflow-y: auto;
  padding: 0.9rem;
  border: 1px solid var(--s-line-strong);
  border-radius: 0.5rem;
  background: var(--s-surface);
  box-shadow: 0 10px 30px rgb(0 0 0 / 0.35);
  touch-action: auto;
  user-select: text;
}
@media (width < 40rem) {
  .topo-pop {
    position: fixed;
    right: 0;
    bottom: 0;
    left: 0;
    z-index: 40;
    width: auto;
    max-height: 80vh;
    padding: 1.1rem;
    border-radius: 14px 14px 0 0;
  }
}
</style>
