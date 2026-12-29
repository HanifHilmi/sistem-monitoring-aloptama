<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { api } from '@/api/client'
import type {
  Assets,
  ComponentInfo,
  Detection,
  FieldInfo,
  Flag,
  SeriesField,
  SeriesResponse,
} from '@/api/types'
import { useLoader } from '@/composables/useLoader'
import type { Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { useDisplayStore } from '@/stores/display'
import { formatDuration, formatRange, formatSince } from '@/utils/flags'
import { figureLevel, int, LEVEL_TEXT, num, pct } from '@/utils/format'
import { partModel, sortParts, usualParts } from '@/utils/parts'
import { componentPath } from '@/utils/paths'
import type { ChartWindow } from '@/utils/time'
import { compassPoint } from '@/utils/weather'
import DetectionList from './detections/DetectionList.vue'
import FieldChart from './FieldChart.vue'
import FlagList from './flags/FlagList.vue'
import CalibratedChip from './records/CalibratedChip.vue'
import CalibrationChip from './records/CalibrationChip.vue'
import GustPanel from './sensors/GustPanel.vue'
import LightningView from './sensors/LightningView.vue'
import SkyChart from './sensors/SkyChart.vue'
import WeatherView from './sensors/WeatherView.vue'
import StatusPill from './StatusPill.vue'
import WindRose from './WindRose.vue'
import FieldSpark from './sensors/FieldSpark.vue'

// One component: a tile per field (latest value, trend over the window with its lowest, highest and mean; a text
// field's states as shares), no table (UX-013). Selecting a tile opens the field's chart under the tiles.
const props = defineProps<{
  systemCode: string
  siteSlug: string
  component: ComponentInfo
  fields: Record<string, FieldInfo>
  window: ChartWindow
  status: string
  refreshKey: number
  /** R2.5: the sensor's record and calibration status */
  record?: Assets['components'][number]
}>()
const emit = defineEmits<{
  /** an Admin picked a range to flag on this component */
  flag: [range: { start: string; end: string }]
  editFlag: [id: number]
}>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const display = useDisplayStore()
const auth = useAuthStore()
const open = ref<string | null>(null)
const details = ref(false)

const loader = useLoader<SeriesResponse>(() =>
  api.series(props.systemCode, props.siteSlug, props.component.type, props.window.from, props.window.to),
)
watch(
  () => [props.window.from.getTime(), props.window.to.getTime()],
  () => loader.load(),
  { immediate: true },
)
watch(
  () => props.refreshKey,
  () => loader.load({ silent: true }),
)

// ---- flags in the window (R2.3) -------------------------------------------------------------------
const flagLoader = useLoader<Flag[]>(() =>
  api.flags(
    props.systemCode,
    props.window.from,
    props.window.to,
    `component:${props.siteSlug}:${props.component.type}`,
  ),
)
watch(
  () => [props.window.from.getTime(), props.window.to.getTime(), props.refreshKey],
  () => flagLoader.load({ silent: true }),
  { immediate: true },
)
const flags = computed(() => flagLoader.data.value ?? [])
const runningFlag = computed(() => flags.value.find((f) => !f.end) ?? null)
const otherFlags = computed(() => flags.value.filter((f) => f !== runningFlag.value))

// ---- detections in the window (R2.4): confirmed for everyone, suspect and rejected for signed-in users ----
const detLoader = useLoader<Detection[]>(() =>
  api.detections(
    props.systemCode,
    props.window.from,
    props.window.to,
    `component:${props.siteSlug}:${props.component.type}`,
  ),
)
watch(
  () => [props.window.from.getTime(), props.window.to.getTime(), props.refreshKey],
  () => detLoader.load({ silent: true }),
  { immediate: true },
)
const detections = computed(() => detLoader.data.value ?? [])
const fieldDetections = (code: string) =>
  detections.value.filter((d) => d.field === code || d.params.with === code)
const suspects = computed(() => detections.value.filter((d) => d.status === 'suspect').length)
const confirmed = computed(() => detections.value.filter((d) => d.status === 'confirmed').length)

// ---- sensor details (R2.5): what is on record; serial and part numbers and calibrations only for signed-in users
const detailRows = computed(() => {
  const r = props.record
  if (!r) return []
  const m = r.meta
  const cal = r.calibration
  const rows: { key: string; value: string }[] = [
    { key: 'sensor_type', value: m.sensor_type ?? '—' },
    { key: 'installed_on', value: m.installed_on ?? '—' },
  ]
  if (!cal) return rows
  rows.push({ key: 'last_calibration', value: cal.last ?? '—' })
  if (cal.last) rows.push({ key: 'validated_on', value: cal.validated_on ?? t('calibration.pendingShort') })
  if (cal.result) rows.push({ key: 'result', value: t(`calibration.result.${cal.result}`) })
  rows.push({ key: 'next_due', value: cal.next_due ?? '—' })
  return rows
})
// R3.7: the sensor's parts, in the usual order; numbers only for signed-in users (the public answer has none)
const parts = computed(() =>
  props.record ? sortParts(props.record.parts, usualParts(props.component.type, props.component.fields)) : [],
)
const selecting = ref(false)
const selection = ref<[number, number] | null>(null)
watch(open, () => {
  selecting.value = false
  selection.value = null
})
const iso = (ms: number) => new Date(ms).toISOString()
const selectionText = computed(() =>
  selection.value
    ? `${formatRange(iso(selection.value[0]), iso(selection.value[1]), lc.value)} UTC · ${formatDuration(
        (selection.value[1] - selection.value[0]) / 60_000,
        t,
      )}`
    : '',
)
/** Charts without drag-select (sky, weather, lightning) start from the whole window; the form adjusts it. */
const draggable = (f: SeriesField) => !f.sky && !f.weather && !f.lightning
function startFlag(f: SeriesField) {
  if (draggable(f)) {
    selecting.value = true
    return
  }
  const end = Math.min(props.window.to.getTime(), Math.floor(Date.now() / 60_000) * 60_000)
  emit('flag', { start: iso(Math.floor(props.window.from.getTime() / 60_000) * 60_000), end: iso(end) })
}
function confirmFlag() {
  if (!selection.value) return
  emit('flag', { start: iso(selection.value[0]), end: iso(selection.value[1]) })
  selecting.value = false
  selection.value = null
}

const DIGITS: Record<string, number> = { '°C': 1, hPa: 1, mm: 1 }
const fmt = (v: number | string | null | undefined, unit: string | null) =>
  typeof v === 'string' ? v : num(v ?? null, lc.value, DIGITS[unit ?? ''] ?? 0, true)
// A unit such as "100 ft" is a multiplier: show it as "×100 ft" so "12 ×100 ft" is not read as "12100 ft".
const unitLabel = (u: string | null) => (u && /^\d/.test(u) ? `×${u}` : (u ?? ''))
// The latest value is older than the end of the window by more than a few minutes: show its time in amber.
const STALE_MS = 5 * 60_000
const stale = (f: SeriesField) => {
  const last = f.stats.last?.time
  const end = Math.min(props.window.to.getTime(), Date.now())
  return !last || end - Date.parse(last) > STALE_MS
}
// A direction: its mean (the middle of the trend's scale), else the most-often sector's centre.
const centerOf = (d: NonNullable<SeriesField['stats']['direction']>) =>
  d.mean ?? (d.prevailing ? d.prevailing.sector * 22.5 : null)
const dirText = (deg: number | null | undefined) =>
  deg === null || deg === undefined
    ? '—'
    : `${num(Math.round(deg) || 360, lc.value, 0)}° ${compassPoint(deg)}`
const name = (code: string) => props.fields[code]?.name[lc.value] ?? code
const hhmm = (iso?: string | null) => (iso ? iso.slice(11, 16) : '')
const textLabel = (v: string | null | undefined) =>
  v === null || v === undefined ? '—' : v === '' ? t('sensor.noEvent') : v
const topState = (f: SeriesField) => f.text?.counts.find((c) => c.value !== '') ?? null
const avail = computed(() => loader.data.value?.availability)
// Gust speed and direction are shown as gust events under the tiles, not as tiles.
const rows = computed(() => (loader.data.value?.fields ?? []).filter((f) => f.chart !== 'gust'))
// Cloud base 0 means no cloud detected.
const noCloud = (f: SeriesField) => f.stats.zero_minutes !== undefined && f.stats.last?.value === 0
// the field whose chart is open, and a text field's states as shares of the window
const openField = computed(() => rows.value.find((f) => f.code === open.value) ?? null)
function stateShares(f: SeriesField) {
  const counts = [...(f.text?.counts ?? [])].sort((a, b) => b.minutes - a.minutes)
  const total = counts.reduce((n, c) => n + c.minutes, 0) || 1
  const top = counts
    .slice(0, 3)
    .map((c) => ({ value: c.value, label: textLabel(c.value), share: c.minutes / total }))
  const rest = counts.slice(3).reduce((n, c) => n + c.minutes, 0)
  return rest ? [...top, { value: '…', label: '…', share: rest / total }] : top
}
</script>

<template>
  <section class="overflow-hidden rounded-lg border border-line bg-surface" :aria-label="component.name[lc]">
    <header class="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line px-3 py-2">
      <h3 class="text-sm font-semibold">{{ component.name[lc] }}</h3>
      <span class="num text-[0.6875rem] text-ink-3">{{ component.type }}</span>
      <StatusPill :status="status" />
      <span
        v-if="runningFlag"
        class="inline-flex items-center gap-1 rounded-full border border-flag/50 bg-flag/10 px-2 py-px text-[0.6875rem] text-flag"
        data-testid="flag-running-chip"
        ><span class="flag-hatch h-2 w-2 rounded-[1px]" aria-hidden="true" />{{
          t(`flags.reason.${runningFlag.reason}`)
        }}
        {{ t('flags.since', { time: formatSince(runningFlag.start, lc) }) }}</span
      >
      <span
        v-if="otherFlags.length"
        class="inline-flex items-center gap-1 rounded-full border border-flag/50 bg-flag/10 px-2 py-px text-[0.6875rem] text-flag"
        :title="otherFlags.map((f) => t(`flags.reason.${f.reason}`)).join(', ')"
        data-testid="flag-chip"
      >
        <span class="flag-hatch h-2 w-2 rounded-[1px]" aria-hidden="true" />
        {{ t('flags.chip', { n: otherFlags.length }, otherFlags.length) }}
      </span>
      <span
        v-if="suspects"
        class="inline-flex items-center gap-1 rounded-full border border-dashed border-detect px-2 py-px text-[0.6875rem] text-detect"
        data-testid="suspect-chip"
        >{{ t('detections.chipSuspect', { n: suspects }, suspects) }}</span
      >
      <span
        v-if="confirmed"
        class="inline-flex items-center gap-1 rounded-full bg-detect/15 px-2 py-px text-[0.6875rem] text-detect"
        data-testid="detection-chip"
        >{{ t('detections.chipConfirmed', { n: confirmed }, confirmed) }}</span
      >
      <CalibrationChip v-if="record?.calibration" :calibration="record.calibration" />
      <CalibratedChip v-else-if="record" :calibrated="record.calibrated" />
      <button
        v-if="record"
        type="button"
        class="icon-btn h-6 min-w-6 text-[0.6875rem]"
        :aria-expanded="details"
        :aria-label="t('records.details')"
        :title="t('records.details')"
        @click="details = !details"
      >
        ⓘ
      </button>
      <span
        v-if="avail"
        class="num ml-auto text-xs"
        :class="LEVEL_TEXT[figureLevel(avail, display.thresholds)]"
        :title="
          t('common.validOfExpected', { valid: int(avail.valid, lc), expected: int(avail.expected, lc) })
        "
      >
        {{ pct(avail.pct, lc) }} %
        <span class="text-ink-3">· {{ t('board.missing', { n: int(avail.missing, lc) }) }}</span>
      </span>
    </header>

    <dl
      v-if="details && record"
      class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 border-b border-line bg-sunken/50 px-3 py-2 text-xs sm:grid-cols-[auto_minmax(0,1fr)_auto_minmax(0,1fr)]"
      data-testid="sensor-details"
    >
      <template v-for="row in detailRows" :key="row.key">
        <dt class="text-ink-3">{{ t(`records.meta.${row.key}`) }}</dt>
        <dd class="num min-w-0 truncate">{{ row.value }}</dd>
      </template>
    </dl>
    <p v-if="details && record && auth.canView" class="border-b border-line bg-sunken/50 px-3 pb-2 text-xs">
      <RouterLink
        :to="componentPath(systemCode, siteSlug, component.type)"
        class="tap text-accent hover:underline"
        data-testid="sensor-page"
        >{{ t('records.openPage') }}</RouterLink
      >
    </p>
    <div
      v-if="details && record && parts.length"
      class="border-b border-line bg-sunken/50 px-3 pb-2 text-xs"
      data-testid="sensor-parts"
    >
      <p class="eyebrow mb-1">{{ t('parts.siteTitle') }}</p>
      <ul class="flex flex-col gap-0.5">
        <li v-for="p in parts" :key="p.id" class="grid grid-cols-[8.5rem_minmax(0,1fr)] gap-x-3">
          <span class="truncate text-ink-3">{{ p.role }}</span>
          <span class="num min-w-0 truncate">
            {{ partModel(p) || '—' }}
            <template v-if="p.serial_number !== undefined">
              · {{ t('records.sn', { sn: p.serial_number ?? '—' }) }}</template
            >
            <template v-if="p.part_number"> · {{ t('records.pn', { pn: p.part_number }) }}</template>
          </span>
        </li>
      </ul>
    </div>
    <p v-if="loader.error.value" class="px-3 py-3 text-sm text-warn" role="alert">
      {{ t('common.error') }}
      <button type="button" class="icon-btn" @click="loader.load()">{{ t('common.retry') }}</button>
    </p>
    <div v-else-if="!loader.data.value" class="h-24 animate-pulse bg-sunken" aria-busy="true" />
    <!-- one tile per field, no table (UX-013); a field's chart opens under the tiles -->
    <div v-else>
      <ul class="flex flex-wrap gap-px border-b border-line bg-line" data-testid="field-tiles">
        <li v-for="f in rows" :key="f.code" class="min-w-0 flex-[1_1_15rem] bg-surface">
          <button
            type="button"
            class="flex h-full w-full flex-col gap-1.5 px-3 py-2.5 text-left"
            :class="
              open === f.code
                ? 'bg-accent-soft/70 shadow-[inset_0_-2px_0_var(--s-accent)]'
                : 'hover:bg-sunken'
            "
            :aria-expanded="open === f.code"
            @click="open = open === f.code ? null : f.code"
          >
            <span class="flex items-start justify-between gap-2">
              <span class="min-w-0">
                <span class="block truncate text-xs text-ink-2">{{ name(f.code) }}</span>
                <span class="num text-[0.6875rem] text-ink-3"
                  >{{ f.code }}<span v-if="f.mandatory" :title="t('sensor.mandatory')">*</span></span
                >
                <span
                  v-if="fieldDetections(f.code).some((d) => d.status !== 'rejected')"
                  class="ml-1 inline-block h-2 w-2 rounded-full align-middle"
                  :class="
                    fieldDetections(f.code).some((d) => d.status === 'confirmed')
                      ? 'bg-detect'
                      : 'border border-dashed border-detect'
                  "
                  :title="t('detections.inWindow')"
                />
              </span>
              <span class="num shrink-0 text-right leading-tight">
                <span v-if="noCloud(f)" class="text-sm font-medium">{{ t('sensor.noCloud') }}</span>
                <template v-else-if="f.type === 'numeric'">
                  <span class="text-xl font-semibold">{{ fmt(f.stats.last?.value, f.unit) }}</span>
                  <span class="text-xs text-ink-3"> {{ unitLabel(f.unit) }}</span>
                  <span
                    v-if="f.stats.direction && typeof f.stats.last?.value === 'number'"
                    class="ml-1 text-xs text-ink-2"
                  >
                    {{ compassPoint(f.stats.last.value) }}</span
                  >
                </template>
                <span v-else class="text-base font-medium">{{
                  textLabel(f.stats.last?.value as string | undefined)
                }}</span>
                <span
                  class="block text-[0.6875rem]"
                  :class="stale(f) ? 'font-medium text-warn' : 'text-ink-3'"
                  >{{ hhmm(f.stats.last?.time) }} UTC</span
                >
              </span>
            </span>
            <template v-if="f.series && f.type === 'numeric'">
              <FieldSpark
                :values="f.series.v"
                :mean="f.stats.mean"
                :dots="f.chart === 'dots'"
                :center="f.stats.direction ? centerOf(f.stats.direction) : undefined"
                class="text-accent"
              />
              <span
                v-if="f.stats.direction"
                class="num flex flex-wrap justify-between gap-x-3 text-[0.6875rem] whitespace-nowrap text-ink-3"
                data-testid="direction-figures"
              >
                <span :title="f.stats.direction.mean === null ? t('sensor.noMeanDirection') : undefined"
                  ><span aria-hidden="true">┄ </span>{{ t('sensor.mean') }}
                  <span class="text-ink-2">{{ dirText(f.stats.direction.mean) }}</span></span
                >
                <span v-if="f.stats.direction.prevailing">{{
                  t('sensor.mostOften', {
                    dir: compassPoint(f.stats.direction.prevailing.sector * 22.5),
                    p: num(f.stats.direction.prevailing.share * 100, lc, 0),
                  })
                }}</span>
              </span>
              <span
                v-else
                class="num flex flex-wrap justify-between gap-x-3 text-[0.6875rem] whitespace-nowrap text-ink-3"
              >
                <span
                  ><span aria-hidden="true">○ </span>{{ t('sensor.min') }}
                  <span class="text-ink-2">{{ fmt(f.stats.min, f.unit) }}</span></span
                >
                <span
                  ><span aria-hidden="true">┄ </span>{{ t('sensor.mean') }}
                  <span class="text-ink-2">{{ fmt(f.stats.mean, f.unit) }}</span></span
                >
                <span
                  ><span aria-hidden="true">● </span>{{ t('sensor.max') }}
                  <span class="text-ink-2">{{ fmt(f.stats.max, f.unit) }}</span></span
                >
              </span>
            </template>
            <template v-else-if="f.text?.counts.length">
              <span class="flex h-5 w-full overflow-hidden rounded-[2px] bg-empty" aria-hidden="true">
                <span
                  v-for="(c, j) in stateShares(f)"
                  :key="c.value"
                  class="flex min-w-0 items-center overflow-hidden border-r border-surface px-1 text-[0.6875rem] whitespace-nowrap"
                  :class="
                    c.value === ''
                      ? 'bg-line-strong/70 text-ink-2'
                      : j % 2
                        ? 'bg-accent/45 text-ink'
                        : 'bg-accent text-on-accent'
                  "
                  :style="{ width: `${c.share * 100}%` }"
                  >{{ c.share > 0.1 ? c.label : '' }}</span
                >
              </span>
              <span class="truncate text-[0.6875rem] text-ink-3">{{
                topState(f)
                  ? t('sensor.mostFrequent', { state: topState(f)!.value, n: int(topState(f)!.minutes, lc) })
                  : t('sensor.noEventWindow')
              }}</span>
            </template>
            <span v-else class="text-[0.6875rem] text-ink-3">{{ t('sensor.noEventWindow') }}</span>
          </button>
        </li>
      </ul>
      <div v-for="f in openField ? [openField] : []" :key="f.code" class="bg-sunken/50 px-3 py-2">
        <div
          v-if="auth.isAdmin"
          class="mb-1.5 flex min-h-7 flex-wrap items-center justify-end gap-2 text-xs"
          data-testid="flag-toolbar"
        >
          <template v-if="selecting">
            <span v-if="!selection" class="mr-auto text-ink-2">{{ t('flags.onChart.hint') }}</span>
            <span v-else class="num mr-auto font-medium text-flag" role="status">{{ selectionText }}</span>
            <button
              v-if="selection"
              type="button"
              class="btn-primary px-2.5 py-1 text-xs"
              @click="confirmFlag"
            >
              {{ t('flags.onChart.continue') }}
            </button>
            <button type="button" class="btn px-2.5 py-1 text-xs" @click="selecting = false">
              {{ t('flags.onChart.cancel') }}
            </button>
          </template>
          <button v-else type="button" class="btn px-2.5 py-1 text-xs" @click="startFlag(f)">
            <span class="flag-hatch h-2.5 w-2.5 rounded-[1px] border border-flag" aria-hidden="true" />
            {{ draggable(f) ? t('flags.onChart.select') : t('flags.onChart.selectWindow') }}
          </button>
        </div>
        <div
          class="grid gap-3"
          :class="
            loader.data.value.wind && (f.code === 'WS' || f.code === 'WD')
              ? 'md:grid-cols-[minmax(0,1fr)_16rem]'
              : ''
          "
        >
          <SkyChart v-if="f.sky" :field="f" :window="window" :flags="flags" />
          <WeatherView v-else-if="f.weather" :field="f" :window="window" :flags="flags" />
          <LightningView v-else-if="f.lightning" :field="f" :window="window" :flags="flags" />
          <FieldChart
            v-else
            v-model:selection="selection"
            :field="f"
            :name="name(f.code)"
            :window="window"
            :flags="flags"
            :detections="fieldDetections(f.code)"
            :selecting="selecting"
          />
          <div v-if="loader.data.value.wind && (f.code === 'WS' || f.code === 'WD')">
            <WindRose :wind="loader.data.value.wind" />
          </div>
        </div>
        <section v-if="flags.length" class="mt-2 border-t border-line pt-2" :aria-label="t('flags.inWindow')">
          <h4 class="eyebrow mb-1.5">{{ t('flags.inWindow') }}</h4>
          <FlagList :flags="flags" :can-edit="auth.isAdmin" @edit="(id) => emit('editFlag', id)" />
        </section>
        <section
          v-if="fieldDetections(f.code).length"
          class="mt-2 border-t border-line pt-2"
          :aria-label="t('detections.inWindow')"
        >
          <h4 class="eyebrow mb-1.5">{{ t('detections.inWindow') }}</h4>
          <DetectionList
            :system-code="systemCode"
            :detections="fieldDetections(f.code)"
            :fields="fields"
            :can-review="auth.isAdmin"
          />
        </section>
      </div>
    </div>
    <GustPanel
      v-if="loader.data.value?.wind"
      :wind="loader.data.value.wind"
      :from="window.from"
      :to="window.to"
    />
  </section>
</template>
