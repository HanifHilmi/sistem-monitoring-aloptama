<script setup lang="ts">
// Gust events across the chart window: each event is a bar at its time, as wide as it lasted and as tall as its
// strongest gust, with an arrow for the way it blew (downwind from its direction); a read-out card for the event
// pointed at or selected, the strongest by default (FR-DSH-008). No table (UX-013, docs/design/ux-013.md).
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { GustEvent } from '@/api/types'
import type { Locale } from '@/i18n'
import { int, num } from '@/utils/format'
import { formatUtc } from '@/utils/time'
import { compassPoint, duration } from '@/utils/weather'

const props = defineProps<{ events: GustEvent[]; from: Date; to: Date; strongest?: GustEvent | null }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

const list = computed(() => [...props.events].sort((a, b) => (a.start < b.start ? -1 : 1)))
const span = computed(() => props.to.getTime() - props.from.getTime())
const top = computed(() =>
  Math.max(25, Math.ceil((Math.max(0, ...list.value.map((e) => e.max_kt)) + 4) / 5) * 5),
)
const GRID = computed(() => [10, 20, 30, 40, 50].filter((k) => k < top.value))
const strongestIdx = computed(() => {
  let best = -1
  list.value.forEach((e, i) => {
    if (best < 0 || e.max_kt > list.value[best]!.max_kt) best = i
  })
  return best < 0 ? null : best
})
const hover = ref<number | null>(null)
const picked = ref<number | null>(null)
const focusIdx = computed(() => hover.value ?? picked.value ?? strongestIdx.value)
const focus = computed(() => (focusIdx.value === null ? null : (list.value[focusIdx.value] ?? null)))
const pick = (i: number) => (picked.value = picked.value === i ? null : i)
const step = (d: 1 | -1) => {
  const n = list.value.length
  if (n) picked.value = ((focusIdx.value ?? 0) + d + n) % n
}

const leftOf = (e: GustEvent) => `${((Date.parse(e.start) - props.from.getTime()) / span.value) * 100}%`
const widthOf = (e: GustEvent) => `max(4px, ${((e.minutes * 60_000) / span.value) * 100}%)`
const heightOf = (e: GustEvent) => `${(e.max_kt / top.value) * 100}%`
const dir = (d: number | null) => (d === null ? '—' : `${num(d, lc.value, 0)}° ${compassPoint(d)}`)
/** Axis labels: start, three quarters, end; a time, or a date and time once the window passes a day. */
const ticks = computed(() => {
  const long = span.value >= 86_400_000
  return [0, 0.25, 0.5, 0.75, 1].map((p) => {
    const d = new Date(props.from.getTime() + p * span.value)
    const hm = d.toISOString().slice(11, 16)
    return { p, label: long ? `${d.getUTCDate()}/${d.getUTCMonth() + 1} ${hm}` : hm }
  })
})
const aria = (e: GustEvent) =>
  `${formatUtc(e.start)}, ${duration(e.minutes, t)}, ${num(e.max_kt, lc.value, 0)} kt, ${dir(e.direction_deg)}`
</script>

<template>
  <div data-testid="gust-bars">
    <p class="mb-1 text-[0.6875rem] text-ink-3">{{ t('gust.hint') }}</p>
    <div class="grid grid-cols-[2rem_minmax(0,1fr)] gap-x-1.5" @mouseleave="hover = null">
      <!-- kt scale -->
      <div class="relative h-28 text-right text-[0.6875rem] text-ink-3" aria-hidden="true">
        <span
          v-for="k in GRID"
          :key="k"
          class="num absolute right-0 translate-y-1/2"
          :style="{ bottom: `${(k / top) * 100}%` }"
          >{{ k }}</span
        >
        <span class="num absolute top-0 right-0">kt</span>
      </div>
      <div class="relative h-28 border-b border-line-strong bg-sunken/50">
        <span
          v-for="k in GRID"
          :key="k"
          class="absolute inset-x-0 h-px bg-line/80"
          :style="{ bottom: `${(k / top) * 100}%` }"
          aria-hidden="true"
        />
        <button
          v-for="(e, i) in list"
          :key="e.start"
          type="button"
          class="absolute bottom-0 flex flex-col items-center"
          :style="{ left: leftOf(e), width: widthOf(e), height: heightOf(e) }"
          :aria-label="aria(e)"
          :aria-pressed="picked === i"
          @mouseenter="hover = i"
          @focus="hover = i"
          @blur="hover = null"
          @click="pick(i)"
        >
          <svg
            v-if="e.direction_deg !== null && list.length <= 40"
            viewBox="0 0 10 10"
            class="absolute -top-3 h-2.5 w-2.5 overflow-visible"
            :class="i === focusIdx ? 'text-accent' : 'text-ink-2'"
            aria-hidden="true"
          >
            <!-- the arrow points the way the gust blew: from its direction, downwind -->
            <g :transform="`rotate(${e.direction_deg + 180} 5 5)`">
              <path
                d="M5 0.5 L5 9.5 M2 3.5 L5 0.5 L8 3.5"
                fill="none"
                stroke="currentColor"
                stroke-width="1.6"
                stroke-linecap="round"
              />
            </g>
          </svg>
          <span
            class="h-full w-full rounded-t-[2px]"
            :class="i === focusIdx ? 'bg-accent' : 'bg-ink-3 hover:bg-ink-2'"
          />
        </button>
      </div>
      <div />
      <div class="relative h-4 text-[0.6875rem] text-ink-3" aria-hidden="true">
        <span
          v-for="tk in ticks"
          :key="tk.p"
          class="num absolute top-0.5 whitespace-nowrap"
          :class="tk.p === 0 ? '' : tk.p === 1 ? '-translate-x-full' : '-translate-x-1/2 max-sm:hidden'"
          :style="{ left: `${tk.p * 100}%` }"
          >{{ tk.label }}</span
        >
      </div>
    </div>

    <div
      v-if="focus"
      class="mt-2 flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 rounded-md border border-line bg-sunken/60 px-3 py-2"
      aria-live="polite"
      data-testid="gust-card"
    >
      <dl class="flex flex-wrap gap-x-5 gap-y-1 text-xs">
        <div>
          <dt class="text-[0.6875rem] text-ink-3">{{ t('gust.when') }}</dt>
          <dd class="num">{{ formatUtc(focus.start) }}</dd>
        </div>
        <div>
          <dt class="text-[0.6875rem] text-ink-3">{{ t('gust.lasted') }}</dt>
          <dd class="num">{{ duration(focus.minutes, t) }}</dd>
        </div>
        <div>
          <dt class="text-[0.6875rem] text-ink-3">{{ t('gust.max') }}</dt>
          <dd class="num font-semibold">{{ num(focus.max_kt, lc, 0) }} kt</dd>
        </div>
        <div>
          <dt class="text-[0.6875rem] text-ink-3">{{ t('gust.from') }}</dt>
          <dd class="num">{{ dir(focus.direction_deg) }}</dd>
        </div>
      </dl>
      <div class="flex items-center gap-1">
        <span v-if="focusIdx === strongestIdx" class="mr-1 text-[0.6875rem] text-ink-3">{{
          t('gust.strongestShort')
        }}</span>
        <button
          type="button"
          class="icon-btn h-6 min-w-6"
          :aria-label="t('common.previous')"
          @click="step(-1)"
        >
          ‹
        </button>
        <span class="num px-1 text-[0.6875rem] text-ink-3">{{
          t('common.nOfM', { i: int((focusIdx ?? 0) + 1, lc), n: int(list.length, lc) })
        }}</span>
        <button type="button" class="icon-btn h-6 min-w-6" :aria-label="t('common.next')" @click="step(1)">
          ›
        </button>
      </div>
    </div>
  </div>
</template>
