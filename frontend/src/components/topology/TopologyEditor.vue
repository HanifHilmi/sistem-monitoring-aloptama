<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { TOPO_ICONS, TOPO_LINES } from '@/api/types'
import type { TopologyBoard } from '@/composables/useTopologyBoard'
import { ADDRESS_FIELD, addressesOf, looksLikeAddress, MAX_ADDRESSES, onTailscale } from '@/utils/topology'
import TopoIcon from './TopoIcon.vue'

// What an Admin changes about the chosen thing, line or area (FR-REG-010). Each change shows in the drawing at once and
// can be undone; nothing is saved before the page's own "Save".
const props = defineProps<{ board: TopologyBoard }>()
const emit = defineEmits<{ close: []; record: [] }>()
const { t } = useI18n()
const { node, link, area, state, selected, byId } = props.board

const form = reactive({ name: '', addresses: [''], label: '', left: '', right: '' })
const to = ref('')
/** Equipment of SIMOLA's list: its name is the one in the registry. Anything else can be called something else here. */
const recorded = computed(() => node.value?.kind === 'equipment')
const boxes = computed(() => (node.value && recorded.value ? props.board.boxesOf(node.value).length : 1))
function read() {
  const n = node.value
  form.name = n && (n.name !== n.own_name || recorded.value) ? n.name : ''
  form.addresses = addressesOf(n?.address)
  if (!form.addresses.length) form.addresses.push('')
  form.label = area.value?.label ?? ''
  form.left = area.value?.left ?? ''
  form.right = area.value?.right ?? ''
  to.value = ''
}
watch(
  () => [
    node.value?.id,
    link.value?.id,
    area.value?.id,
    node.value?.name,
    node.value?.address,
    area.value?.label,
  ],
  read,
  { immediate: true },
)
const tidy = (v: string) => v.trim().replace(/\s+/g, ' ')
const nameWrong = computed(() => {
  if (looksLikeAddress(form.name)) return 'name_is_address'
  return (node.value?.kind === 'free' || recorded.value) && !tidy(form.name) ? 'name_required' : null
})
const addressWrong = computed(() => {
  if (form.addresses.some((a) => !ADDRESS_FIELD.test(a.trim()))) return 'topology.addressWrong'
  return addressesOf(form.addresses.join()).length > MAX_ADDRESSES ? 'topology.addressMany' : null
})
const labelWrong = computed(() => looksLikeAddress(form.label))

function saveName() {
  const n = node.value
  if (!n || nameWrong.value) return
  props.board.rename(n.id, tidy(form.name) || n.own_name || n.name)
}
function saveAddress() {
  const n = node.value
  const address = addressesOf(form.addresses.join()).join(', ') || null
  if (n && !addressWrong.value && address !== (n.address ?? null)) props.board.change(n.id, { address })
}
async function addAddress() {
  form.addresses.push('')
  await nextTick()
  document.getElementById(`topo-address-${form.addresses.length - 1}`)?.focus()
}
function dropAddress(i: number) {
  form.addresses.splice(i, 1)
  saveAddress()
}
// ---- checked on the AWOS's own network (FR-NET-005)
/** The computer that checks, once one is chosen. */
const checker = computed(() => state.value.nodes.find((n) => n.check === 'from') ?? null)
const isChecker = computed(() => node.value?.check === 'from')
const tailscale = computed(() => onTailscale(node.value?.address))
/** Every box of it counts: a radio link may have its address at one end only. */
const hasAddress = computed(
  () => !!node.value && props.board.boxesOf(node.value).some((n) => addressesOf(n.address).length > 0),
)
/** A computer may be switched off by its user: its silence is no problem unless an Admin says so. */
const setCheck = (on: boolean) =>
  node.value &&
  props.board.check(
    node.value.id,
    on ? (tailscale.value || node.value.icon === 'pc' ? 'quiet' : 'alert') : null,
  )
const ticked = (ev: Event) => (ev.target as HTMLInputElement).checked

function saveArea() {
  const a = area.value
  if (!a || labelWrong.value) return
  const d = {
    label: tidy(form.label) || null,
    left: tidy(form.left) || null,
    right: tidy(form.right) || null,
  }
  if (d.label !== a.label || d.left !== a.left || d.right !== a.right) props.board.changeArea(a.id, d)
}
function pickLink(id: string) {
  selected.value = { kind: 'link', id }
}
function connect() {
  if (node.value && to.value) props.board.connect(node.value.id, to.value)
  to.value = ''
}
const others = computed(() =>
  state.value.nodes.filter((n) => n.id !== node.value?.id).sort((a, b) => a.name.localeCompare(b.name)),
)
const mine = computed(() =>
  node.value
    ? state.value.links.flatMap((l) => {
        const other = l.a === node.value!.id ? l.b : l.b === node.value!.id ? l.a : null
        return other ? [{ id: l.id, name: byId(other)?.name ?? '', type: l.type }] : []
      })
    : [],
)
</script>

<template>
  <div class="flex flex-col gap-3 text-sm">
    <button
      type="button"
      class="icon-btn absolute top-2.5 right-2.5"
      :aria-label="t('common.close')"
      @click="emit('close')"
    >
      ✕
    </button>

    <template v-if="node">
      <div class="pr-9">
        <h2 class="text-[0.9375rem] font-semibold">{{ node.name }}</h2>
        <p class="text-xs text-ink-2">{{ t(`topology.kind.${node.kind ?? 'free'}`) }}</p>
      </div>
      <div class="flex flex-col gap-1">
        <label for="topo-name" class="label">{{
          t(recorded ? 'equipment.name' : 'topology.nameHere')
        }}</label>
        <input
          id="topo-name"
          v-model="form.name"
          type="text"
          maxlength="60"
          class="input py-1.5"
          :placeholder="node.own_name ?? ''"
          :aria-invalid="!!nameWrong"
          aria-describedby="topo-name-hint"
          @change="saveName"
        />
        <span v-if="nameWrong" id="topo-name-hint" class="text-xs text-bad" role="alert">{{
          t(`records.error.${nameWrong}`)
        }}</span>
        <span
          v-else-if="recorded"
          id="topo-name-hint"
          class="text-xs text-ink-3"
          data-testid="topology-one-name"
          >{{ t('topology.nameShared') }}
          <template v-if="boxes > 1">{{ t('topology.nameBoxes', { n: boxes }) }}</template></span
        >
        <span v-else-if="node.kind !== 'free'" id="topo-name-hint" class="text-xs text-ink-3">{{
          t('topology.nameOwn')
        }}</span>
      </div>
      <div class="flex flex-col gap-1">
        <label for="topo-address-0" class="label">{{ t('topology.addressAdmin') }}</label>
        <div v-for="(_, i) in form.addresses" :key="i" class="flex gap-1.5">
          <input
            :id="`topo-address-${i}`"
            v-model="form.addresses[i]"
            type="text"
            maxlength="60"
            autocomplete="off"
            spellcheck="false"
            class="input num min-w-0 flex-1 py-1.5"
            :placeholder="t('topology.addressEmpty')"
            :aria-label="i ? t('topology.addressNr', { n: i + 1 }) : undefined"
            :aria-invalid="!!addressWrong"
            @change="saveAddress"
          />
          <button
            v-if="form.addresses.length > 1"
            type="button"
            class="btn min-w-9 px-2"
            :aria-label="t('topology.addressDrop', { n: i + 1 })"
            @click="dropAddress(i)"
          >
            ✕
          </button>
        </div>
        <span v-if="addressWrong" class="text-xs text-bad" role="alert">{{
          t(addressWrong, { n: MAX_ADDRESSES })
        }}</span>
        <button
          v-if="form.addresses.length < MAX_ADDRESSES && form.addresses.at(-1)?.trim()"
          type="button"
          class="self-start text-xs text-accent hover:underline"
          @click="addAddress"
        >
          {{ t('topology.addressAdd') }}
        </button>
      </div>
      <fieldset
        v-if="recorded"
        class="flex flex-col gap-1.5 rounded-md border border-line bg-sunken p-2.5"
        data-testid="topology-check"
      >
        <legend class="label float-left w-full">{{ t('topology.check.title') }}</legend>
        <label v-if="!isChecker && (checker || tailscale)" class="flex items-start gap-2">
          <input
            type="checkbox"
            class="mt-0.5"
            :checked="!!node.check"
            :disabled="!hasAddress && !node.check"
            @change="setCheck(ticked($event))"
          />
          <span>{{
            tailscale ? t('topology.check.tailscale') : t('topology.check.each', { pc: checker?.name ?? '' })
          }}</span>
        </label>
        <label v-if="node.check && !isChecker && !tailscale" class="flex items-start gap-2">
          <input
            type="checkbox"
            class="mt-0.5"
            :checked="node.check === 'alert'"
            @change="board.check(node.id, ticked($event) ? 'alert' : 'quiet')"
          />
          <span>{{ t('topology.check.alert') }}</span>
        </label>
        <label v-if="isChecker || (!checker && !tailscale)" class="flex items-start gap-2">
          <input
            type="checkbox"
            class="mt-0.5"
            :checked="isChecker"
            @change="board.check(node.id, ticked($event) ? 'from' : null)"
          />
          <span>{{ t('topology.check.from') }}</span>
        </label>
        <span v-if="!hasAddress && !isChecker && checker" class="text-xs text-ink-3">{{
          t('topology.check.noAddress')
        }}</span>
        <span v-else-if="!checker && !tailscale" class="text-xs text-ink-3">{{
          t('topology.check.first')
        }}</span>
      </fieldset>
      <div class="flex flex-col gap-1">
        <span class="label">{{ t('topology.picture') }}</span>
        <div class="flex flex-wrap gap-1" role="group" :aria-label="t('topology.picture')">
          <button
            v-for="i in TOPO_ICONS"
            :key="i"
            type="button"
            class="rounded-md border p-1"
            :class="node.icon === i ? 'border-accent bg-accent-soft text-ink' : 'border-line text-ink-2'"
            :aria-pressed="node.icon === i"
            :aria-label="t(`topology.icon.${i}`)"
            :title="t(`topology.icon.${i}`)"
            @click="node.icon !== i && board.change(node.id, { icon: i })"
          >
            <TopoIcon :icon="i" class="h-5 w-5" />
          </button>
        </div>
      </div>
      <div class="flex flex-col gap-1">
        <span class="label">{{ t('topology.connections') }}</span>
        <ul v-if="mine.length" class="flex flex-wrap gap-1">
          <li v-for="l in mine" :key="l.id">
            <button
              type="button"
              class="rounded-md border border-line bg-sunken px-2 py-0.5 text-xs text-ink-2 hover:text-ink"
              @click="pickLink(l.id)"
            >
              {{ l.name }}
            </button>
          </li>
        </ul>
        <span class="flex gap-1.5">
          <select v-model="to" class="input min-w-0 py-1.5" :aria-label="t('topology.connectTo')">
            <option value="">{{ t('topology.chooseItem') }}</option>
            <option v-for="n in others" :key="n.id" :value="n.id">{{ n.name }}</option>
          </select>
          <button type="button" class="btn shrink-0" :disabled="!to" @click="connect">
            {{ t('topology.connect') }}
          </button>
        </span>
      </div>
      <div class="flex flex-wrap gap-1.5 border-t border-line pt-3">
        <button v-if="node.kind === 'free'" type="button" class="btn" @click="emit('record')">
          {{ t('topology.record') }}
        </button>
        <button
          v-else
          type="button"
          class="btn"
          :title="t('topology.againHint')"
          @click="board.again(node.id)"
        >
          {{ t('topology.again') }}
        </button>
        <button type="button" class="btn-danger" @click="board.removeNode(node.id)">
          {{ t('topology.takeOut') }}
        </button>
      </div>
    </template>

    <template v-else-if="link">
      <div class="pr-9">
        <h2 class="text-[0.9375rem] font-semibold">{{ t('topology.connection') }}</h2>
        <p class="text-xs text-ink-2">{{ byId(link.a)?.name }} – {{ byId(link.b)?.name }}</p>
      </div>
      <div class="seg flex-wrap self-start" role="group" :aria-label="t('topology.lineKind')">
        <button
          v-for="k in TOPO_LINES"
          :key="k"
          type="button"
          :aria-pressed="link.type === k"
          @click="board.changeLink(link.id, k)"
        >
          {{ t(`topology.line.${k}`) }}
        </button>
      </div>
      <button type="button" class="btn-danger self-start" @click="board.removeLink(link.id)">
        {{ t('topology.removeLink') }}
      </button>
    </template>

    <template v-else-if="area">
      <h2 class="pr-9 text-[0.9375rem] font-semibold">
        {{ area.kind === 'runway' ? t('topology.runway') : t('topology.area') }}
      </h2>
      <div v-if="area.kind === 'runway'" class="grid grid-cols-2 gap-2">
        <label class="flex flex-col gap-1">
          <span class="label">{{ t('topology.left') }}</span>
          <input v-model="form.left" type="text" maxlength="6" class="input num py-1.5" @change="saveArea" />
        </label>
        <label class="flex flex-col gap-1">
          <span class="label">{{ t('topology.right') }}</span>
          <input v-model="form.right" type="text" maxlength="6" class="input num py-1.5" @change="saveArea" />
        </label>
      </div>
      <label v-else class="flex flex-col gap-1">
        <span class="label">{{ t('topology.areaName') }}</span>
        <input
          v-model="form.label"
          type="text"
          maxlength="60"
          class="input py-1.5"
          :aria-invalid="labelWrong"
          @change="saveArea"
        />
        <span v-if="labelWrong" class="text-xs text-bad" role="alert">{{
          t('records.error.name_is_address')
        }}</span>
      </label>
      <button type="button" class="btn-danger self-start" @click="board.removeArea(area.id)">
        {{ t(area.kind === 'runway' ? 'topology.removeRunway' : 'topology.removeArea') }}
      </button>
      <p v-if="area.kind === 'area'" class="text-xs text-ink-3">{{ t('topology.areaStays') }}</p>
    </template>
  </div>
</template>
