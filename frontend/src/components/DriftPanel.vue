<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { SiteDrift, SystemInfo } from '@/api/types'
import { useLoader } from '@/composables/useLoader'
import type { Locale } from '@/i18n'
import { useDisplayStore } from '@/stores/display'
import { offsetText } from '@/utils/drift'
import { formatDays } from '@/utils/flags'
import { value } from '@/utils/rules'

// Drift between sites (FR-DQ-009, FR-ADM-004): one strip per sensor with its daily average difference from the
// middle value of the sites over a year, against the warning limit; amber while it was warned, triangles for
// calibrations; a read-out card underneath. Shown for systems with a spatial rule that has a drift limit.
const props = defineProps<{ code: string }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const info = ref<SystemInfo | null>(null)
void useDisplayStore()
  .system(props.code)
  .then((s) => (info.value = s))
const loader = useLoader<SiteDrift>(() => api.siteDrift(props.code))
void loader.load()

type Field = SiteDrift['fields'][number]
interface Row {
  key: string
  f: Field
  s: Field['sites'][number]
  /** first strip of its field */
  first: boolean
}
const rows = computed<Row[]>(() =>
  (loader.data.value?.fields ?? []).flatMap((f) =>
    f.sites.map((s, i) => ({ key: `${f.field}:${s.site}`, f, s, first: i === 0 })),
  ),
)
const DAY = 86_400_000
const from = computed(() => Date.parse(loader.data.value?.from ?? ''))
const to = computed(() => Date.parse(loader.data.value?.to ?? ''))
const dayAt = (i: number) => new Date(from.value + i * DAY).toISOString().slice(0, 10)
/** A day's place on the strip, 0 to 100; days before the first shown one sit at its edge. */
const x = (day: string) =>
  Math.max(0, Math.min(100, ((Date.parse(day) - from.value) / Math.max(DAY, to.value - from.value)) * 100))
/** Half a strip is 1.7 times the limit; anything beyond is cut at the edge. */
const y = (r: Row, v: number) => 50 - (Math.max(-1.7, Math.min(1.7, v / r.f.limit)) / 1.7) * 48
/** The line, broken where a day was not compared; a day on its own is a short dash. */
const path = (r: Row) => {
  let pen = false
  let out = ''
  r.s.offsets.forEach((v, i) => {
    if (v === null) {
      pen = false
      return
    }
    const p = `${x(dayAt(i)).toFixed(2)} ${y(r, v).toFixed(1)}`
    out += pen ? `L${p}` : `M${p}h0.2`
    pen = true
  })
  return out
}
const months = computed(() => {
  const out: { left: number; label: string; k: number }[] = []
  if (Number.isNaN(from.value)) return out
  const fmt = new Intl.DateTimeFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', {
    month: 'short',
    timeZone: 'UTC',
  })
  const a = new Date(from.value)
  for (let k = 1; ; k++) {
    const m = Date.UTC(a.getUTCFullYear(), a.getUTCMonth() + k, 1)
    if (m > to.value) return out
    out.push({ left: ((m - from.value) / (to.value - from.value)) * 100, label: fmt.format(m), k: k - 1 })
  }
})
const siteName = (r: Row) =>
  info.value?.sites.find((s) => s.slug === r.s.site)?.name[lc.value] ?? r.s.site_code
const fieldName = (r: Row) => info.value?.fields[r.f.field]?.name[lc.value] ?? r.f.field
const offset = (r: Row, v: number) => offsetText(v, r.f.field, r.f.unit, lc.value)
const day = (d: string) => formatDays({ from: d, to: d }, lc.value)

const picked = ref<string | null>(null)
const hover = ref<string | null>(null)
const at = ref<number | null>(null)
/** Shown when nothing is picked: a drifting sensor, else the one nearest its limit. */
const worst = computed(() => {
  const near = (r: Row) => Math.abs(r.s.latest?.offset ?? 0) / r.f.limit
  return (
    rows.value.find((r) => r.s.drifting_since) ?? [...rows.value].sort((a, b) => near(b) - near(a))[0] ?? null
  )
})
const focus = computed(() => rows.value.find((r) => r.key === (hover.value ?? picked.value)) ?? worst.value)
/** The day the card reads out: under the pointer, else the newest compared one. */
const readout = computed(() => {
  const r = focus.value
  if (!r) return null
  if (at.value !== null) return { day: dayAt(at.value), offset: r.s.offsets[at.value] ?? null }
  return r.s.latest
})
/** The newest warning that is over. */
const past = computed(() => focus.value?.s.drifts.filter((d) => d.end).pop() ?? null)
function point(e: MouseEvent, r: Row) {
  const b = (e.currentTarget as HTMLElement).getBoundingClientRect()
  const i = Math.round(((e.clientX - b.left) / b.width) * (r.s.offsets.length - 1))
  at.value = Math.max(0, Math.min(r.s.offsets.length - 1, i))
}
</script>

<template>
  <div v-if="rows.length" class="border-t border-line px-3 py-2.5" data-testid="drift">
    <h3 class="eyebrow">{{ t('health.drift.title') }}</h3>
    <p class="mt-1 mb-2 max-w-4xl text-[0.6875rem] text-ink-3">{{ t('health.drift.hint') }}</p>
    <p v-if="!loader.data.value?.from" class="text-xs text-ink-2">{{ t('health.drift.none') }}</p>
    <template v-else>
      <div class="dr px-1 text-[0.6875rem] text-ink-3" aria-hidden="true">
        <span class="max-sm:hidden" />
        <span class="relative h-3.5 max-sm:col-span-full">
          <span
            v-for="m in months"
            :key="m.k"
            class="absolute whitespace-nowrap"
            :class="[m.k % 3 ? 'max-sm:hidden' : '', m.left > 95 ? 'hidden' : '']"
            :style="{ left: `${m.left}%` }"
            >{{ m.label }}</span
          >
        </span>
        <span class="text-right max-sm:hidden">{{ t('health.drift.last') }}</span>
        <span class="max-sm:hidden" />
      </div>
      <button
        v-for="(r, i) in rows"
        :key="r.key"
        type="button"
        class="dr w-full rounded px-1 py-1 text-left text-xs"
        :class="[focus?.key === r.key ? 'bg-accent-soft' : 'hover:bg-sunken', i && r.first ? 'mt-1.5' : '']"
        :aria-pressed="picked === r.key"
        data-testid="drift-row"
        @click="picked = picked === r.key ? null : r.key"
        @mouseenter="hover = r.key"
        @focus="hover = r.key"
        @blur="hover = null"
        @mouseleave="((hover = null), (at = null))"
      >
        <span class="truncate"
          ><span class="num font-medium">{{ r.f.field }}</span>
          <span class="ml-1.5 text-ink-2">{{ siteName(r) }}</span></span
        >
        <span
          class="relative h-7 rounded-[2px] bg-sunken max-sm:order-last max-sm:col-span-full"
          @mousemove="point($event, r)"
        >
          <span
            v-for="d in r.s.drifts"
            :key="d.start"
            class="absolute inset-y-0 rounded-[2px] bg-warn/25"
            :style="{
              left: `${x(d.start)}%`,
              width: `${x(d.end ?? loader.data.value.to!) - x(d.start)}%`,
            }"
          />
          <svg
            class="absolute inset-0 h-full w-full overflow-visible"
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <line
              v-for="side in [1, -1]"
              :key="side"
              x1="0"
              x2="100"
              :y1="y(r, side * r.f.limit)"
              :y2="y(r, side * r.f.limit)"
              stroke="var(--s-warn)"
              stroke-width="1"
              stroke-dasharray="3 3"
              vector-effect="non-scaling-stroke"
              opacity="0.8"
            />
            <line
              x1="0"
              x2="100"
              y1="50"
              y2="50"
              stroke="var(--s-line-strong)"
              stroke-width="1"
              vector-effect="non-scaling-stroke"
            />
            <path
              :d="path(r)"
              fill="none"
              :stroke="focus?.key === r.key ? 'var(--s-accent)' : 'var(--s-ink-2)'"
              stroke-width="1.5"
              vector-effect="non-scaling-stroke"
            />
          </svg>
          <span
            v-for="c in r.s.calibrations.filter((c) => Date.parse(c) >= from && Date.parse(c) <= to)"
            :key="c"
            class="absolute -bottom-0.5 -translate-x-1/2 text-[0.6875rem] leading-none text-ink-2"
            :style="{ left: `${x(c)}%` }"
            aria-hidden="true"
            >▲</span
          >
          <span
            v-if="at !== null && focus?.key === r.key"
            class="absolute inset-y-0 w-px bg-accent"
            :style="{ left: `${x(dayAt(at))}%` }"
          />
        </span>
        <span class="num text-right">{{ r.s.latest ? offset(r, r.s.latest.offset) : '—' }}</span>
        <span
          class="whitespace-nowrap max-sm:text-right"
          :class="r.s.drifting_since ? 'text-warn' : 'text-ok'"
          >{{ r.s.drifting_since ? `! ${t('health.drift.drifting')}` : `✓ ${t('health.drift.ok')}` }}</span
        >
      </button>
      <div
        v-if="focus"
        class="mt-2 rounded-md border border-line bg-sunken/60 px-3 py-2.5 text-xs"
        aria-live="polite"
        data-testid="drift-card"
      >
        <p class="flex flex-wrap items-baseline gap-x-2 text-sm">
          <span class="font-medium">{{ fieldName(focus) }}</span>
          <span class="text-ink-2">{{ siteName(focus) }}</span>
          <span class="text-xs" :class="focus.s.drifting_since ? 'text-warn' : 'text-ok'">{{
            focus.s.drifting_since ? `! ${t('health.drift.drifting')}` : `✓ ${t('health.drift.ok')}`
          }}</span>
        </p>
        <dl class="mt-1.5 grid grid-cols-2 gap-x-4 gap-y-1.5 sm:grid-cols-4">
          <div>
            <dt class="text-[0.6875rem] text-ink-3">
              {{ readout ? t('health.drift.offset', { day: day(readout.day) }) : t('health.drift.last') }}
            </dt>
            <dd class="num">
              {{
                !readout
                  ? '—'
                  : readout.offset === null
                    ? t('health.drift.noDay')
                    : offset(focus, readout.offset)
              }}
            </dd>
          </div>
          <div>
            <dt class="text-[0.6875rem] text-ink-3">{{ t('health.drift.limit') }}</dt>
            <dd class="num">±{{ value(focus.f.limit, focus.f.unit, lc) }}</dd>
          </div>
          <div>
            <dt class="text-[0.6875rem] text-ink-3">
              {{ focus.s.drifting_since || !past ? t('health.drift.warned') : t('health.drift.lastWarned') }}
            </dt>
            <dd class="num" :class="focus.s.drifting_since ? 'text-warn' : ''">
              {{
                focus.s.drifting_since
                  ? day(focus.s.drifting_since)
                  : past
                    ? formatDays({ from: past.start, to: past.end! }, lc)
                    : '—'
              }}
            </dd>
          </div>
          <div>
            <dt class="text-[0.6875rem] text-ink-3">{{ t('health.drift.calibrated') }}</dt>
            <dd class="num">
              {{
                focus.s.calibrations.length
                  ? day(focus.s.calibrations[focus.s.calibrations.length - 1]!)
                  : '—'
              }}
            </dd>
          </div>
        </dl>
        <p class="mt-1.5 text-ink-3">{{ t('health.drift.note') }}</p>
      </div>
    </template>
  </div>
  <p v-else-if="loader.error.value" class="border-t border-line px-3 py-2.5 text-xs text-warn" role="alert">
    {{ t('health.drift.title') }}: {{ t('common.error') }}
  </p>
</template>

<style scoped>
.dr {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: center;
  column-gap: 0.75rem;
  row-gap: 0.25rem;
}
@media (width >= 40rem) {
  .dr {
    grid-template-columns: minmax(7rem, 11rem) minmax(0, 1fr) 6rem 8rem;
  }
}
</style>
