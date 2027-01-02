<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { api, ApiProblem } from '@/api/client'
import {
  TOPO_LINES,
  type AwosNetResponse,
  type Equipment,
  type NetPeriod,
  type NetworkResponse,
  type Topology,
} from '@/api/types'
import AwosNetwork from '@/components/network/AwosNetwork.vue'
import EquipmentForm from '@/components/records/EquipmentForm.vue'
import SidePanel from '@/components/SidePanel.vue'
import TopoIcon from '@/components/topology/TopoIcon.vue'
import TopoLinePath from '@/components/topology/TopoLinePath.vue'
import TopologyDetails from '@/components/topology/TopologyDetails.vue'
import TopologyEditor from '@/components/topology/TopologyEditor.vue'
import TopologyList from '@/components/topology/TopologyList.vue'
import TopologyStage from '@/components/topology/TopologyStage.vue'
import TopologyTray from '@/components/topology/TopologyTray.vue'
import { useLoader } from '@/composables/useLoader'
import { usePhone } from '@/composables/usePhone'
import { usePolling } from '@/composables/usePolling'
import { useTopologyBoard, type NewThing } from '@/composables/useTopologyBoard'
import type { Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { useDisplayStore } from '@/stores/display'
import { useLiveStore } from '@/stores/live'
import { allSilentSince, faults } from '@/utils/awosNet'
import { shortName } from '@/utils/systems'
import { formatUtc } from '@/utils/time'
import { deadLines, draftOf, ownLines, silentLines, type DeadLine } from '@/utils/topology'
import { statusesOf } from '@/utils/topologyStatus'

// The topology of a system (FR-REG-010): a drawing an Admin arranges by dragging, and everybody can look at. The public
// sees names, areas and lines; a signed-in user what each thing is and whether SIMOLA gets its data; an Admin the
// addresses as well. The server decides who gets what, not this page.
const props = defineProps<{ code: string }>()
const { t, te, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const display = useDisplayStore()
const live = useLiveStore()
const phone = usePhone()
const board = useTopologyBoard()
const { editing, state } = board
const stage = ref<InstanceType<typeof TopologyStage> | null>(null)

const name = computed(() => {
  const info = display.registry?.find((s) => s.code === props.code)
  return info ? shortName(info, locale.value as Locale) : props.code
})
const loader = useLoader(() => api.topology(props.code))
const data = computed(() => loader.data.value)
watch(data, (d) => d && board.show(d))
onMounted(() => void loader.load())
watch(
  () => auth.role,
  () => {
    editing.value = false
    void loader.load()
  },
)

/** Nothing is drawn; signed-in users can still list what there is. */
const blank = computed(() => !state.value.nodes.length && !state.value.areas.length)
const listed = computed(() => !blank.value || state.value.tray.some((w) => w.kind === 'equipment'))
const asList = computed(() => route.query.view === 'list' && !editing.value)
const showAs = (view: 'list' | null) => void router.replace({ query: view ? { view } : {} })

// ---------------------------------------------------------------------------------------------- what SIMOLA knows
const net = ref<NetworkResponse | null>(null)
/** the devices that are checked inside this system's own network: of today for the dots, and of the period on screen */
const today = ref<AwosNetResponse | null>(null)
const longer = ref<AwosNetResponse | null>(null)
const period = ref<NetPeriod>('24h')
const ofThis = (all: AwosNetResponse | null) => all?.systems.find((s) => s.system === props.code) ?? null
const awos = computed(() => ofThis(today.value))
async function readInside() {
  if (!auth.canView || !state.value.nodes.some((n) => n.check)) return
  const p = period.value
  const [day, more] = await Promise.all([
    api.awosNetworks('24h').catch(() => null),
    p === '24h' ? null : api.awosNetworks(p).catch(() => null),
  ])
  today.value = day ?? today.value
  if (more && p === period.value) longer.value = more
}
watch(period, () => void readInside())
/** What stands under the drawing: the last period that was read, until the chosen one is there. What is only known from
 *  Tailscale has no computer that checks, and stands in the drawing alone. */
const under = computed(() => {
  const all = period.value === '24h' ? today.value : (longer.value ?? today.value)
  const one = ofThis(all)
  return all && one?.computer ? { net: one, period: all.period, asOf: all.as_of } : null
})
const INSIDE = '#awos-net'
/** An item of the Problems panel leads here. */
watch([() => !!under.value, () => route.hash], async ([there, hash]) => {
  if (!there || hash !== INSIDE) return
  await nextTick()
  document.querySelector(INSIDE)?.scrollIntoView({ block: 'start' })
})
usePolling(readInside, 60_000)
usePolling(async () => {
  if (!auth.canView || !state.value.nodes.some((n) => n.kind === 'aftn' || n.kind === 'intranet')) return
  net.value = await api.network('24h').catch(() => net.value)
}, 60_000)
watch(data, () => {
  today.value = longer.value = null // another system's, or from before the ticks were changed
  void readInside()
})
watch(data, async () => {
  if (auth.canView && !net.value && state.value.nodes.some((n) => n.kind === 'aftn' || n.kind === 'intranet'))
    net.value = await api.network('24h').catch(() => null)
})
const statuses = computed(() =>
  auth.canView
    ? statusesOf(
        state.value.nodes,
        live.systemCode === props.code ? live.status : null,
        net.value,
        t,
        awos.value,
      )
    : {},
)
const dead = computed(() => {
  const sites = state.value.nodes.filter((n) => n.kind === 'site' && statuses.value[n.id]?.tone === 'bad')
  const without = silentLines(
    state.value,
    sites.map((n) => n.id),
    new Set(Object.keys(statuses.value)),
  )
  const out = new Map<string, DeadLine>([...without].map((id) => [id, 'silent']))
  // and the way to a device inside that doesn't answer. A CDP's own dot says whether its data comes, so a red cable at a
  // green CDP means that only the way inside is out. A site whose data comes isn't cut off, whatever the drawing says
  const a = awos.value
  if (a?.computer?.state === 'reporting' && allSilentSince(a))
    for (const id of ownLines(state.value, a.computer.id)) out.set(id, 'silent')
  const faulty = a ? faults(a) : []
  if (a?.computer && faulty.length) {
    const ids = faulty.map((d) => d.id)
    const alive = new Set(
      state.value.nodes
        .filter((n) => n.kind === 'site' && ['ok', 'warn'].includes(statuses.value[n.id]?.tone ?? ''))
        .map((n) => n.id),
    )
    const inside = deadLines(state.value, a.computer.id, ids)
    for (const l of state.value.links) {
      const how = inside.get(l.id)
      if (how && !out.has(l.id) && !alive.has(l.a) && !alive.has(l.b)) out.set(l.id, how)
    }
  }
  return out
})

// ---------------------------------------------------------------------------------------------- addresses
// an Admin sees them at once, and hides them before showing the drawing to somebody else (PO, 2026-12-30)
const addresses = ref(true)
const hasAddresses = computed(() => auth.isAdmin && state.value.nodes.some((n) => n.address))

// ---------------------------------------------------------------------------------------------- arranging
const canArrange = computed(() => auth.isAdmin && !phone.value)
const asking = ref(false) // "throw the changes away?"
const saving = ref(false)
const problem = ref<string | null>(null)
/** what somebody else saved while this one was being arranged */
const other = ref<Topology | null>(null)
const said = ref('')

function arrange() {
  showAs(null)
  said.value = ''
  board.selected.value = null
  editing.value = true
}
function stop() {
  asking.value = false
  problem.value = null
  other.value = null
  editing.value = false
  if (data.value) board.show(data.value)
}
const cancel = () => (board.canUndo.value ? (asking.value = true) : stop())

async function save(version = data.value?.version ?? 0) {
  saving.value = true
  problem.value = null
  try {
    const saved = await api.saveTopology(props.code, draftOf(state.value, version))
    editing.value = false
    other.value = null
    asking.value = false
    loader.data.value = saved
    display.hasTopology(props.code, saved.nodes.length > 0)
    said.value = t('topology.saved')
  } catch (e) {
    const code = e instanceof ApiProblem ? e.code : 'network_error'
    if (code === 'topology_changed') other.value = await api.topology(props.code).catch(() => null)
    problem.value = code
  } finally {
    saving.value = false
  }
}
/** Their drawing in the place of mine, to go on arranging from there. */
function takeTheirs() {
  if (!other.value) return
  loader.data.value = other.value
  other.value = null
  problem.value = null
}
const problemText = computed(() => {
  if (!problem.value) return null
  if (other.value)
    return t('topology.changed', {
      name: other.value.saved_by ?? '—',
      time: other.value.saved_at ? formatUtc(other.value.saved_at) : '—',
    })
  const key = `records.error.${problem.value}`
  return te(key) ? t(key) : t('common.error')
})

function leaving(e: BeforeUnloadEvent) {
  if (editing.value && board.canUndo.value) e.preventDefault()
}
function keys(e: KeyboardEvent) {
  if (!editing.value || !(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== 'z') return
  if ((e.target as Element).closest('input, textarea, select')) return
  e.preventDefault()
  board.undo()
}
onMounted(() => {
  window.addEventListener('beforeunload', leaving)
  window.addEventListener('keydown', keys)
})
onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', leaving)
  window.removeEventListener('keydown', keys)
})
const mayLeave = () => !(editing.value && board.canUndo.value) || window.confirm(t('topology.leave'))
onBeforeRouteLeave(mayLeave)
// another system's topology is the same page with another address
onBeforeRouteUpdate((to) => to.params.code === props.code || mayLeave())

// Something from the tray follows the pointer until it is let go over the drawing.
const ghost = ref<{ x: number; y: number; name: string; icon: InstanceType<typeof TopoIcon>['icon'] } | null>(
  null,
)
const look = (thing: NewThing) =>
  thing.from === 'tray'
    ? { name: thing.item.name, icon: thing.item.icon }
    : thing.from === 'palette'
      ? { name: thing.name, icon: thing.icon }
      : { name: thing.from === 'area' ? thing.name : t('topology.runway'), icon: thing.from }
function take(thing: NewThing, e: PointerEvent | null) {
  if (!stage.value) return
  if (!e) return board.add(thing, stage.value.centre())
  if (e.button !== 0) return
  const from = { x: e.clientX, y: e.clientY }
  const follow = (m: PointerEvent) => (ghost.value = { ...look(thing), x: m.clientX, y: m.clientY })
  follow(e)
  const done = (u: PointerEvent) => {
    window.removeEventListener('pointermove', follow)
    window.removeEventListener('pointerup', done)
    window.removeEventListener('pointercancel', done)
    ghost.value = null
    if (u.type === 'pointercancel' || !stage.value) return
    if (stage.value.holds(u.clientX, u.clientY)) board.add(thing, stage.value.at(u.clientX, u.clientY))
    else if (Math.hypot(u.clientX - from.x, u.clientY - from.y) < 8) board.add(thing, stage.value.centre())
  }
  window.addEventListener('pointermove', follow)
  window.addEventListener('pointerup', done)
  window.addEventListener('pointercancel', done)
}

// A thing that was only drawn becomes equipment of SIMOLA's list. The record is made at once; the drawing still waits
// for "Save".
const recording = ref<{ id: string; name: string } | null>(null)
async function recorded(saved: Equipment) {
  const id = recording.value?.id
  recording.value = null
  const fresh = await api.topology(props.code).catch(() => null)
  const equipment = [...(fresh?.tray ?? []), ...(fresh?.nodes ?? [])].find(
    (x) => x.equipment?.code === saved.code,
  )?.equipment
  if (id && equipment)
    board.change(id, { kind: 'equipment', equipment, own_name: equipment.name, name: equipment.name })
}

const hint = computed(() => {
  if (editing.value) return t('topology.hint.arrange')
  if (!auth.canView) return t('topology.hint.public')
  return t('topology.hint.pick')
})
const lastSaved = computed(() =>
  auth.isAdmin && data.value?.saved_at
    ? t('topology.lastSaved', { time: formatUtc(data.value.saved_at), name: data.value.saved_by ?? '—' })
    : '',
)
</script>

<template>
  <div class="flex flex-col gap-3">
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div class="min-w-0">
        <p class="eyebrow">{{ name }}</p>
        <h1 class="text-lg font-semibold tracking-tight">{{ t('nav.topology') }}</h1>
      </div>
      <div v-if="data && !editing" class="flex flex-wrap items-center gap-2">
        <div v-if="listed" class="seg" role="group" :aria-label="t('topology.viewAs')">
          <button type="button" :aria-pressed="!asList" @click="showAs(null)">
            {{ t('topology.asDiagram') }}
          </button>
          <button type="button" :aria-pressed="asList" @click="showAs('list')">
            {{ t('topology.asList') }}
          </button>
        </div>
        <button
          v-if="hasAddresses"
          type="button"
          class="btn"
          :aria-pressed="addresses"
          @click="addresses = !addresses"
        >
          {{ t(addresses ? 'topology.hideAddresses' : 'topology.showAddresses') }}
        </button>
        <button v-if="canArrange" type="button" class="btn-primary" @click="arrange">
          {{ t('topology.arrange') }}
        </button>
      </div>
      <div v-else-if="editing" class="flex flex-wrap items-center gap-2" data-testid="topology-bar">
        <div class="seg" role="group" :aria-label="t('topology.newLine')">
          <button
            v-for="k in TOPO_LINES"
            :key="k"
            type="button"
            class="inline-flex items-center gap-1.5"
            :aria-pressed="board.line.value === k"
            @click="board.line.value = k"
          >
            <svg width="24" height="8" aria-hidden="true"><TopoLinePath :kind="k" d="M0 4H24" /></svg
            >{{ t(`topology.line.${k}`) }}
          </button>
        </div>
        <button type="button" class="btn" :disabled="!board.canUndo.value" @click="board.undo()">
          {{ t('topology.undo') }}
        </button>
        <template v-if="asking">
          <span class="text-sm text-warn" role="alert">{{ t('topology.throwAway') }}</span>
          <button type="button" class="btn-danger" @click="stop">{{ t('topology.throwYes') }}</button>
          <button type="button" class="btn" @click="asking = false">{{ t('topology.throwNo') }}</button>
        </template>
        <button v-else type="button" class="btn" @click="cancel">{{ t('flags.form.cancel') }}</button>
        <button type="button" class="btn-primary" :disabled="saving || !board.canUndo.value" @click="save()">
          {{ t('records.save') }}
        </button>
      </div>
    </header>

    <div
      v-if="problemText"
      class="flex flex-wrap items-center gap-2 rounded-md border border-warn/50 bg-warn/10 px-3 py-2 text-sm"
      role="alert"
      data-testid="topology-problem"
    >
      <span class="min-w-0 flex-1 basis-72">{{ problemText }}</span>
      <template v-if="other">
        <button type="button" class="btn" @click="takeTheirs">{{ t('topology.takeTheirs') }}</button>
        <button type="button" class="btn" :disabled="saving" @click="save(other.version)">
          {{ t('topology.keepMine') }}
        </button>
      </template>
    </div>
    <p v-if="loader.error.value" class="flex items-center gap-3 text-sm text-warn" role="alert">
      {{ t('common.error') }}
      <button type="button" class="btn" @click="loader.load()">{{ t('common.retry') }}</button>
    </p>
    <div v-if="!data" class="h-96 animate-pulse rounded-lg bg-sunken" :aria-busy="loader.loading.value" />
    <p
      v-else-if="blank && !editing && !(asList && listed)"
      class="rounded-lg border border-line bg-surface p-6 text-center text-sm text-ink-2"
      data-testid="topology-none"
    >
      {{ t(canArrange ? 'topology.blank' : 'topology.none') }}
    </p>
    <template v-else>
      <p class="flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-2">
        <span>{{ hint }}</span>
        <span v-if="!editing && (said || lastSaved)" class="text-ink-3" role="status">{{
          said ? `${said} ${lastSaved}` : lastSaved
        }}</span>
      </p>
      <TopologyList
        v-if="asList"
        :system="code"
        :drawing="state"
        :waiting="state.tray"
        :statuses="statuses"
        :addresses="addresses && hasAddresses"
        :details="auth.canView"
      />
      <div v-else class="grid gap-3.5" :class="editing && 'grid-cols-[14.5rem_minmax(0,1fr)]'">
        <TopologyTray v-if="editing" :board="board" @take="take" />
        <div class="min-w-0">
          <TopologyStage
            ref="stage"
            :key="data.version ?? 0"
            :board="board"
            :statuses="statuses"
            :dead="dead"
            :addresses="addresses && hasAddresses"
            :details="auth.canView"
            :label="t('topology.stage', { system: name })"
          >
            <template #details>
              <TopologyEditor
                v-if="editing"
                :board="board"
                @close="board.selected.value = null"
                @record="recording = { id: board.node.value!.id, name: board.node.value!.name }"
              />
              <TopologyDetails
                v-else
                :system="code"
                :board="board"
                :status="statuses[board.node.value?.id ?? ''] ?? null"
                :awos="awos"
                @close="board.selected.value = null"
              />
            </template>
          </TopologyStage>
          <div class="mt-2.5 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-ink-2">
            <span v-for="k in TOPO_LINES" :key="k" class="flex items-center gap-2">
              <svg width="34" height="8" aria-hidden="true"><TopoLinePath :kind="k" d="M0 4H34" /></svg
              >{{ t(`topology.line.${k}`) }}
            </span>
            <template v-if="auth.canView">
              <span class="flex items-center gap-2"
                ><i class="h-2.5 w-2.5 rounded-full bg-ok" aria-hidden="true" />{{
                  t('topology.legend.watched')
                }}</span
              >
              <span class="flex items-center gap-2"
                ><i class="h-3 w-4 rounded-[3px] border border-dashed border-ink-3" aria-hidden="true" />{{
                  t('topology.legend.drawn')
                }}</span
              >
              <span>{{ t('topology.legend.noDot') }}</span>
            </template>
          </div>
        </div>
      </div>
      <AwosNetwork
        v-if="under && !editing"
        id="awos-net"
        class="mt-2 scroll-mt-20"
        v-bind="under"
        @period="period = $event"
      />
    </template>

    <div
      v-if="ghost"
      class="pointer-events-none fixed z-50 flex -translate-x-1/2 -translate-y-1/2 items-center gap-2 rounded-md border border-accent bg-surface px-3 py-2 text-sm shadow-lg"
      :style="{ left: `${ghost.x}px`, top: `${ghost.y}px` }"
      aria-hidden="true"
    >
      <TopoIcon :icon="ghost.icon" class="h-5 w-5" />{{ ghost.name }}
    </div>
    <SidePanel
      :open="!!recording"
      :title="t('equipment.add')"
      :subtitle="recording?.name"
      @close="recording = null"
    >
      <EquipmentForm
        v-if="recording"
        :system="code"
        :suggested="recording.name"
        @done="recorded"
        @cancel="recording = null"
      />
    </SidePanel>
  </div>
</template>
