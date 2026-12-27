<script setup lang="ts">
// A day's lost intervals as ranges on a 24-hour UTC axis, one lane per cause (the lane's name says the cause, so
// colour is never the only signal), the lane's total at its end, and a read-out of the interval pointed at or
// selected (FR-DSH-009). No table (UX-013, docs/design/ux-013.md): the exact list is in the 1-minute export.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import type { MinuteInterval } from '@/api/types'
import type { Locale } from '@/i18n'
import { int } from '@/utils/format'
import { adminPath } from '@/utils/paths'
import { duration } from '@/utils/weather'

const props = defineProps<{
  systemCode: string
  intervals: MinuteInterval[]
  day: string
  isAdmin: boolean
  codes?: string
}>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

const CAUSES = ['no_data', 'field_missing', 'flagged', 'detection'] as const
type Cause = (typeof CAUSES)[number]
const FILL: Record<Cause, string> = {
  no_data: 'bg-bad',
  field_missing: 'bg-warn',
  flagged: 'flag-hatch border border-flag',
  detection: 'bg-detect',
}
const dayStart = computed(() => Date.parse(`${props.day}T00:00:00Z`))
const at = (iso: string) => (Date.parse(iso) - dayStart.value) / 60_000

/** In time order. */
const list = computed(() => [...props.intervals].sort((a, b) => (a.start < b.start ? -1 : 1)))
const lanes = computed(() =>
  CAUSES.filter((c) => list.value.some((iv) => iv.cause === c)).map((cause) => {
    const items = list.value.map((iv, i) => ({ iv, i })).filter((x) => x.iv.cause === cause)
    return { cause, items, total: items.reduce((n, x) => n + x.iv.minutes, 0) }
  }),
)
const longest = computed(() => {
  let best = 0
  list.value.forEach((iv, i) => {
    if (iv.minutes > list.value[best]!.minutes) best = i
  })
  return list.value.length ? best : null
})
const hover = ref<number | null>(null)
const picked = ref<number | null>(null)
watch(
  () => props.day,
  () => (picked.value = null),
)
const focusIdx = computed(() => hover.value ?? picked.value ?? longest.value)
const focus = computed(() => (focusIdx.value === null ? null : (list.value[focusIdx.value] ?? null)))
const step = (d: 1 | -1) => {
  const n = list.value.length
  if (!n) return
  picked.value = ((focusIdx.value ?? 0) + d + n) % n
}
const pick = (i: number) => (picked.value = picked.value === i ? null : i)

const hhmm = (iso: string) => iso.slice(11, 16)
const dayEnd = (iso: string) => (iso.slice(11, 16) === '00:00' ? '24:00' : hhmm(iso))
const left = (iv: MinuteInterval) => `${(at(iv.start) / 1440) * 100}%`
const width = (iv: MinuteInterval) => `max(3px, ${(iv.minutes / 1440) * 100}%)`
const HOURS = [0, 3, 6, 9, 12, 15, 18, 21, 24]
/** An open day: from the first of the trailing minutes not counted yet, shaded in every lane. */
const notYet = computed(() => {
  const c = props.codes ?? ''
  const m = c.match(/u+$/)
  return m && m.index !== undefined && m.index > 0 ? m.index : null
})
const ariaOf = (iv: MinuteInterval) =>
  `${hhmm(iv.start)}–${dayEnd(iv.end)} UTC, ${duration(iv.minutes, t)}, ${t(`day.causeName.${iv.cause}`)}`
</script>

<template>
  <section :aria-label="t('day.lanes.title')" data-testid="day-lanes">
    <div class="mb-1.5 flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
      <h3 class="eyebrow">{{ t('day.lanes.title') }}</h3>
      <p class="text-[0.6875rem] text-ink-3">{{ t('day.lanes.hint') }}</p>
    </div>
    <p v-if="!list.length" class="text-xs text-ok">{{ t('day.noIntervals') }}</p>
    <template v-else>
      <div class="lanes grid items-stretch gap-x-2" @mouseleave="hover = null">
        <!-- the 24-hour axis -->
        <div />
        <div class="relative h-4 text-[0.6875rem] text-ink-3" aria-hidden="true">
          <span
            v-for="h in HOURS"
            :key="h"
            class="num absolute top-0 -translate-x-1/2"
            :class="[
              h === 0 ? 'translate-x-0' : '',
              h === 24 ? '-translate-x-full' : '',
              h % 6 ? 'max-sm:hidden' : '',
            ]"
            :style="{ left: `${(h / 24) * 100}%` }"
            >{{ String(h).padStart(2, '0') }}</span
          >
        </div>
        <div class="text-right text-[0.6875rem] text-ink-3">{{ t('day.lanes.total') }}</div>

        <template v-for="l in lanes" :key="l.cause">
          <div class="flex min-w-0 items-center gap-1.5 border-t border-line/60 py-1.5 text-xs text-ink-2">
            <span class="h-2.5 w-2.5 shrink-0 rounded-[1px]" :class="FILL[l.cause]" aria-hidden="true" />
            <span class="truncate">{{ t(`day.causeName.${l.cause}`) }}</span>
          </div>
          <div
            class="relative min-h-7 border-t border-line/60 bg-sunken/50"
            :data-testid="`day-lane-${l.cause}`"
          >
            <span
              v-for="h in HOURS.slice(1, -1)"
              :key="h"
              class="absolute inset-y-0 w-px bg-line/70"
              :style="{ left: `${(h / 24) * 100}%` }"
              aria-hidden="true"
            />
            <span
              v-if="notYet !== null"
              class="hatch absolute inset-y-0 right-0"
              :style="{ left: `${(notYet / 1440) * 100}%` }"
              aria-hidden="true"
            />
            <button
              v-for="x in l.items"
              :key="x.i"
              type="button"
              class="absolute inset-y-1 rounded-[2px]"
              :class="[
                FILL[l.cause],
                x.i === focusIdx
                  ? 'ring-2 ring-accent ring-offset-1 ring-offset-surface'
                  : 'hover:ring-1 hover:ring-ink-2',
              ]"
              :style="{ left: left(x.iv), width: width(x.iv) }"
              :aria-label="ariaOf(x.iv)"
              :aria-pressed="picked === x.i"
              @mouseenter="hover = x.i"
              @focus="hover = x.i"
              @blur="hover = null"
              @click="pick(x.i)"
            />
          </div>
          <div class="num flex flex-col items-end justify-center border-t border-line/60 text-xs">
            <span>{{ duration(l.total, t) }}</span>
            <span class="text-[0.6875rem] text-ink-3">{{
              t('day.lanes.count', { n: l.items.length }, l.items.length)
            }}</span>
          </div>
        </template>
      </div>

      <!-- read-out: the range pointed at, or selected, or the longest -->
      <div
        v-if="focus"
        class="mt-2.5 rounded-md border border-line bg-sunken/60 px-3 py-2.5"
        aria-live="polite"
        data-testid="day-lanes-card"
      >
        <div class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
          <p class="text-sm">
            <span class="num font-medium">{{ hhmm(focus.start) }}–{{ dayEnd(focus.end) }} UTC</span>
            <span class="text-ink-2"> · {{ duration(focus.minutes, t) }}</span>
            <span
              v-if="focusIdx === longest && picked === null && hover === null"
              class="ml-1.5 text-[0.6875rem] text-ink-3"
              >{{ t('day.lanes.longest') }}</span
            >
            <span v-else-if="picked === focusIdx" class="ml-1.5 text-[0.6875rem] text-accent">{{
              t('day.lanes.pinned')
            }}</span>
          </p>
          <div class="flex items-center gap-1">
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
            <button
              type="button"
              class="icon-btn h-6 min-w-6"
              :aria-label="t('common.next')"
              @click="step(1)"
            >
              ›
            </button>
          </div>
        </div>
        <p class="mt-1 flex flex-wrap items-center gap-x-1.5 text-xs text-ink-2">
          <span class="h-2.5 w-2.5 rounded-[1px]" :class="FILL[focus.cause]" aria-hidden="true" />
          {{ t(`day.causeName.${focus.cause}`) }}
          <template v-for="d in focus.detections ?? []" :key="d.id">
            · {{ t(`rules.type.${d.type}`) }} {{ d.field }}
            <RouterLink
              v-if="isAdmin"
              :to="adminPath(systemCode, 'review', { status: 'confirmed', id: d.id })"
              class="num text-accent hover:underline"
              >#{{ d.id }}</RouterLink
            >
          </template>
          <template v-for="f in focus.flags ?? []" :key="f.id">
            · {{ t(`flags.reason.${f.reason}`) }}
            <RouterLink
              v-if="isAdmin"
              :to="adminPath(systemCode, 'flags', { id: f.id })"
              class="num text-accent hover:underline"
              >#{{ f.id }}</RouterLink
            >
          </template>
        </p>
      </div>
    </template>
  </section>
</template>

<style scoped>
.lanes {
  grid-template-columns: minmax(6.5rem, 9.5rem) minmax(0, 1fr) 4.6rem;
}
.hatch {
  background-image: repeating-linear-gradient(135deg, var(--s-line) 0 1.5px, transparent 1.5px 5px);
}
</style>
