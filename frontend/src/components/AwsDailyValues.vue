<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type {
  DailyNumbers,
  DailyReason,
  DailyValuesDay,
  DailyValuesResponse,
  MatrixBucket,
} from '@/api/types'
import { usePhone } from '@/composables/usePhone'
import { useLoader } from '@/composables/useLoader'
import type { Locale } from '@/i18n'
import { int } from '@/utils/format'
import { isoWeek } from '@/utils/time'

// An AWS's daily values (FR-DSH-014 [D:DIGI-D8] [D:DIGI-D12]), worked out from the minutes SIMOLA holds, so a restart
// doesn't set the day back to zero as it does the server's own columns. Drawn as strips under the availability grid,
// one column per column of the grid, so a day sits under the same day there; no table (tables are for exports). The
// card below reads out the day (or week, or month) pointed at or selected: its values, the server's own figures where
// a restart made them differ, its gaps, and what was left out [D:DIGI-D11] or isn't available [D:DIGI-P9].
const props = defineProps<{
  code: string
  from: Date
  to: Date
  /** the availability grid's columns: days, weeks or months */
  bucket?: MatrixBucket
  buckets?: { start: string; end: string }[]
}>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

type Key = keyof DailyNumbers
type Reason = DailyReason['reason']
const KEYS: Key[] = ['rain', 'tmax', 'tmin', 'evaporation', 'sunshine', 'radiation']
const UNIT: Record<Key, string> = {
  rain: 'mm',
  tmax: '°C',
  tmin: '°C',
  evaporation: 'mm',
  sunshine: 'h',
  radiation: 'J/cm²',
}
const DIGITS: Record<Key, number> = { rain: 1, tmax: 1, tmin: 1, evaporation: 1, sunshine: 1, radiation: 0 }
const STRIPS = ['rain', 'temperature', 'evaporation', 'sunshine', 'radiation'] as const
type Strip = (typeof STRIPS)[number]

const hover = ref<number | null>(null)
const picked = ref<number | null>(null)
const loader = useLoader<DailyValuesResponse>(() => api.daily(props.code, props.from, props.to))
watch(
  () => `${props.code}|${props.from.toISOString()}|${props.to.toISOString()}`,
  () => {
    picked.value = null
    void loader.load()
  },
  { immediate: true },
)

const DAY = 86_400_000
const isoDay = (ms: number) => new Date(ms).toISOString().slice(0, 10)
/** The grid's columns, once they are this period's (the grid can still hold the last period's while it loads). */
const gridCols = computed(() =>
  props.buckets?.length && props.bucket && props.buckets[0]!.start === isoDay(props.from.getTime())
    ? props.buckets
    : null,
)
const phone = usePhone()
const bucket = computed<MatrixBucket>(() => (gridCols.value ? props.bucket! : 'day'))
const spans = computed(() => {
  if (gridCols.value) return gridCols.value
  const out: { start: string; end: string }[] = []
  for (let ms = props.from.getTime(); ms < props.to.getTime(); ms += DAY)
    out.push({ start: isoDay(ms), end: isoDay(ms + DAY) })
  return out
})

const isNum = (x: number | null | undefined): x is number => typeof x === 'number'
const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0)

/** From how much the server's own figure is worth showing: it differs because the server restarted. */
const DIFFERS: Partial<Record<Key, (a: number, b: number) => boolean>> = {
  rain: (a, b) => Math.abs(a - b) > 0.15,
  tmax: (a, b) => Math.abs(a - b) > 0.15,
  tmin: (a, b) => Math.abs(a - b) > 0.15,
  sunshine: (a, b) => Math.abs(a - b) > 0.25,
  radiation: (a, b) => Math.abs(a - b) > Math.max(50, 0.05 * Math.max(a, b)),
}
/** The server's own figures that a restart made different from these. */
const serverDiffers = (d: DailyValuesDay): Key[] =>
  d.restarts.length
    ? KEYS.filter((k) => {
        const [ours, its] = [d.values[k], d.server[k]]
        return isNum(ours) && isNum(its) && !!DIFFERS[k]?.(ours, its)
      })
    : []

interface Col {
  start: string
  end: string
  days: DailyValuesDay[]
  /** a day's values; a week's or month's: rain the total, temperatures the extremes, the rest a mean per day */
  v: DailyNumbers
  /** not available on every day of the column, and why */
  na: Partial<Record<Key, Reason>>
  open: boolean
  restart: boolean
  gap: boolean
}

const cols = computed<Col[]>(() => {
  const days = [...(loader.data.value?.days ?? [])].sort((a, b) => (a.day < b.day ? -1 : 1))
  return spans.value.map((s) => {
    const own = days.filter((d) => d.day >= s.start && d.day < s.end)
    const v = {} as DailyNumbers
    const na: Partial<Record<Key, Reason>> = {}
    for (const k of KEYS) {
      const xs = own.map((d) => d.values[k]).filter(isNum)
      if (!xs.length) {
        v[k] = null
        const why = own.map((d) => d.not_available?.[k]?.reason)
        if (own.length && why.every((r) => r))
          na[k] = why.includes('bad_minutes') ? 'bad_minutes' : (why[why.length - 1] as Reason)
        continue
      }
      v[k] =
        k === 'rain'
          ? sum(xs)
          : k === 'tmax'
            ? Math.max(...xs)
            : k === 'tmin'
              ? Math.min(...xs)
              : sum(xs) / xs.length
    }
    return {
      ...s,
      days: own,
      v,
      na,
      open: own.some((d) => !d.over),
      restart: own.some((d) => serverDiffers(d).length > 0),
      gap: own.some((d) => d.stops.length > 0),
    }
  })
})

// ---- scales: the same for the whole period, never smaller than a usual day, so a quiet month looks quiet ----------
const scale = computed(() => {
  const vals = (k: Key) => cols.value.map((c) => c.v[k]).filter(isNum)
  const top = (k: Key, floor: number) => Math.max(floor, ...vals(k))
  const temps = [...vals('tmin'), ...vals('tmax')]
  const day = bucket.value === 'day'
  return {
    rain: top('rain', day ? 10 : bucket.value === 'week' ? 30 : 100),
    evaporation: top('evaporation', 8),
    sunshine: top('sunshine', 12),
    radiation: top('radiation', 2500),
    lo: temps.length ? Math.floor(Math.min(...temps)) - 1 : 20,
    hi: temps.length ? Math.ceil(Math.max(...temps)) + 1 : 35,
  }
})
const barHeight = (v: number | null, k: 'rain' | 'evaporation' | 'sunshine' | 'radiation') =>
  isNum(v) && v > 0 ? `max(2px, ${Math.min(100, (v / scale.value[k]) * 100)}%)` : '0'
const tempBar = (c: Col) => {
  const { lo, hi } = scale.value
  const a = c.v.tmin ?? c.v.tmax
  const b = c.v.tmax ?? c.v.tmin
  if (!isNum(a) || !isNum(b)) return null
  return {
    bottom: `${((a - lo) / (hi - lo)) * 100}%`,
    height: `max(2px, ${((b - a) / (hi - lo)) * 100}%)`,
  }
}

const stripKey = (s: Strip): Key => (s === 'temperature' ? 'tmax' : s)
const stripUnit = (s: Strip) => UNIT[stripKey(s)]
/** A strip with no value on any day of the period, for one reason: said once across it. */
const allNa = (s: Strip) => {
  const k = stripKey(s)
  const withDays = cols.value.filter((c) => c.days.length)
  return withDays.length > 0 && withDays.every((c) => c.na[k])
}

// ---- the period's figures, in the grid's last columns ----------------------------------------------------------
const summary = computed(() => {
  const days = loader.data.value?.days ?? []
  const xs = (k: Key) => days.map((d) => d.values[k]).filter(isNum)
  const mean = (a: number[]) => (a.length ? sum(a) / a.length : null)
  return {
    rain: xs('rain').length ? sum(xs('rain')) : null,
    tmax: xs('tmax').length ? Math.max(...xs('tmax')) : null,
    tmin: xs('tmin').length ? Math.min(...xs('tmin')) : null,
    evaporation: mean(xs('evaporation')),
    sunshine: mean(xs('sunshine')),
    radiation: mean(xs('radiation')),
  } as DailyNumbers
})
const CAPTION: Record<Strip, string> = {
  rain: 'total',
  temperature: 'extremes',
  evaporation: 'perDay',
  sunshine: 'perDay',
  radiation: 'perDay',
}

// ---- formatting -----------------------------------------------------------------------------------------------
const nf = (digits: number) =>
  new Intl.NumberFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
const fmt = (v: number | null | undefined, k: Key) =>
  isNum(v) ? nf(Math.abs(v) >= 1000 ? 0 : DIGITS[k]).format(v) : '—'
const dateFmt = (opts: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', { timeZone: 'UTC', ...opts })
const at = (day: string) => new Date(`${day}T00:00:00Z`)

function colLabel(c: Col): string {
  const d = at(c.start)
  if (bucket.value === 'day') return String(d.getUTCDate())
  // twelve months or thirteen weeks are narrow columns on a phone: the month's initial, the week's bare number
  if (bucket.value === 'week') return phone.value ? String(isoWeek(d)) : `W${isoWeek(d)}`
  // (three letters, 'Sep' too, so that every month fits its column)
  return dateFmt({ month: phone.value ? 'narrow' : 'short' })
    .format(d)
    .slice(0, 3)
}
/** Column labels stand clear of each other: the selected one always shows, its neighbours give way where it's narrow. */
const labelClass = (i: number) => {
  const away = Math.abs(i - (focusIdx.value ?? -9))
  if (away === 0 || bucket.value === 'month') return ''
  if (bucket.value === 'week') return i % 2 || away === 1 ? 'max-sm:invisible' : ''
  return (i === 0 || (i + 1) % 5 === 0) && away > 2 ? '' : 'max-xl:invisible'
}
function colName(c: Col): string {
  if (bucket.value === 'day')
    return dateFmt({ weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(at(c.start))
  if (bucket.value === 'month') return dateFmt({ month: 'long', year: 'numeric' }).format(at(c.start))
  const last = new Date(at(c.end).getTime() - DAY)
  return `${dateFmt({ day: 'numeric', month: 'short' }).format(at(c.start))} – ${dateFmt({ day: 'numeric', month: 'short', year: 'numeric' }).format(last)}`
}
const shortDay = (day: string) => dateFmt({ day: 'numeric', month: 'short' }).format(at(day))

// ---- the read-out card ------------------------------------------------------------------------------------------
const lastWithData = computed(() => {
  for (let i = cols.value.length - 1; i >= 0; i--) if (cols.value[i]!.days.length) return i
  return null
})
const focusIdx = computed(() => hover.value ?? picked.value ?? lastWithData.value)
const focus = computed(() => (focusIdx.value === null ? null : (cols.value[focusIdx.value] ?? null)))
const focusDay = computed(() =>
  bucket.value === 'day' && focus.value?.days.length === 1 ? focus.value.days[0]! : null,
)

const why = (u: DailyReason) =>
  u.reason === 'bad_minutes'
    ? t('daily.notAvailableTitle', { n: int(u.minutes, lc.value) }, u.minutes)
    : t(`daily.reason.${u.reason}`)
/** Minutes confirmed as bad that made a value not available on these days. */
const badMinutes = (days: DailyValuesDay[], k: Key) =>
  sum(
    days.map((d) => {
      const u = d.not_available?.[k]
      return u?.reason === 'bad_minutes' ? u.minutes : 0
    }),
  )
/** Why a column has no value; a week's or month's minutes are its days' together. */
const naOf = (c: Col, k: Key): DailyReason | undefined => {
  const r = c.na[k]
  if (!r) return undefined
  return r === 'bad_minutes' ? { reason: r, minutes: badMinutes(c.days, k) } : { reason: r }
}

interface Stat {
  key: Key
  label: string
  value: string
  unit: string
  note?: string
  warn?: boolean
}
const stats = computed<Stat[]>(() => {
  const c = focus.value
  if (!c) return []
  const d = focusDay.value
  const differs = d ? serverDiffers(d) : []
  return KEYS.map((k) => {
    const s: Stat = { key: k, label: t(`daily.${k}`), value: fmt(c.v[k], k), unit: UNIT[k] }
    if (!d && bucket.value !== 'day')
      s.label = `${s.label} · ${t(`daily.caption.${k === 'rain' ? 'total' : k === 'tmax' ? 'highest' : k === 'tmin' ? 'lowest' : 'perDay'}`)}`
    const u = d?.not_available?.[k] ?? naOf(c, k)
    if (u && !isNum(c.v[k])) {
      s.value = t('daily.notAvailable')
      s.unit = ''
      s.note = why(u)
      s.warn = u.reason === 'bad_minutes'
    } else if (d && differs.includes(k)) {
      s.note = t('daily.serverFigure', { value: `${fmt(d.server[k], k)} ${UNIT[k]}` })
    } else if (!d && c.days.length > 1) {
      const n = c.days.filter((x) => x.not_available?.[k]).length
      if (n) s.note = t('daily.naDays', { n: int(n, lc.value) }, n)
    }
    return s
  })
})

const notes = computed<{ text: string; warn?: boolean }[]>(() => {
  const c = focus.value
  if (!c) return []
  const out: { text: string; warn?: boolean }[] = []
  const d = focusDay.value
  if (d) {
    if (d.stops.length)
      out.push({
        text: t('daily.noData', { ranges: d.stops.map((s) => `${s.from}–${s.to}`).join(', ') }),
        warn: true,
      })
    const n = d.restarts.length
    if (n && serverDiffers(d).length)
      out.push({ text: t('daily.restartedShort', { n, time: d.restarts[n - 1]! }, n) })
    for (const group of ['temperature', 'solar'] as const) {
      const m = d.left_out?.[group]
      if (m) out.push({ text: t(`daily.leftOut.${group}`, { n: int(m, lc.value) }, m) })
    }
    return out
  }
  const gaps = c.days.filter((x) => x.stops.length).map((x) => shortDay(x.day))
  const restarts = c.days.filter((x) => serverDiffers(x).length).map((x) => shortDay(x.day))
  if (gaps.length) out.push({ text: t('daily.gapDays', { days: gaps.join(', ') }), warn: true })
  if (restarts.length) out.push({ text: t('daily.restartDays', { days: restarts.join(', ') }) })
  return out
})
const minutes = computed(() => {
  const c = focus.value
  if (!c?.days.length) return null
  return { got: sum(c.days.map((d) => d.minutes)), of: sum(c.days.map((d) => d.expected)) }
})

/** The days without an evaporation because of the pan, by reason, for the legend. */
const panNote = computed(() => {
  const count = { pan_low: 0, pan_full: 0, no_reading: 0 }
  for (const d of loader.data.value?.days ?? []) {
    const u = d.not_available?.evaporation
    if (u && u.reason !== 'bad_minutes') count[u.reason]++
  }
  const days = count.pan_low + count.pan_full + count.no_reading
  if (!days) return ''
  const reasons = (['pan_low', 'pan_full', 'no_reading'] as const)
    .filter((r) => count[r])
    .map((r) => `${t(`daily.reason.${r}`)} (${int(count[r], lc.value)})`)
  return t('daily.panNote', { n: int(days, lc.value), reasons: reasons.join(', ') }, days)
})
/** Minutes confirmed as bad that made a strip's value not available, over the period. */
const badNa = (s: Strip) => badMinutes(loader.data.value?.days ?? [], stripKey(s))
const allNaText = (s: Strip) => {
  if (s === 'evaporation' && panNote.value) return panNote.value
  const n = badNa(s)
  return n ? t('daily.notAvailableTitle', { n: int(n, lc.value) }, n) : t('daily.notAvailable')
}

const ariaCol = (c: Col) =>
  `${colName(c)}: ${KEYS.map((k) => `${t(`daily.${k}`)} ${c.na[k] ? t('daily.notAvailable') : `${fmt(c.v[k], k)} ${UNIT[k]}`}`).join(', ')}`
const pick = (i: number) => (picked.value = picked.value === i ? null : i)
</script>

<template>
  <section
    class="min-w-0 rounded-lg border border-line bg-surface p-3 sm:p-4"
    :aria-label="t('daily.title')"
    data-testid="daily-values"
  >
    <div class="mb-2 flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
      <h3 class="eyebrow">{{ t('daily.title') }}</h3>
      <p class="text-[0.6875rem] text-ink-3">{{ t('daily.hint') }}</p>
    </div>
    <div v-if="loader.loading.value && !loader.data.value" class="h-56 animate-pulse rounded bg-sunken" />
    <p v-else-if="loader.error.value" class="text-xs text-warn" role="alert">
      {{ t('common.error') }}
      <button type="button" class="icon-btn" @click="loader.load()">{{ t('common.retry') }}</button>
    </p>
    <p v-else-if="!loader.data.value?.days.length" class="text-xs text-ink-3">{{ t('daily.none') }}</p>
    <template v-else>
      <div class="relative overflow-x-auto" @mouseleave="hover = null">
        <div class="day-grid grid items-stretch gap-x-px" :style="{ '--n': cols.length }">
          <!-- day numbers, as in the grid above; each one selects its column -->
          <div class="sticky left-0 z-[1] bg-surface pb-1 text-[0.6875rem] text-ink-3">
            {{ t(`board.bucket.${bucket}`) }}
          </div>
          <button
            v-for="(c, i) in cols"
            :key="`h${i}`"
            type="button"
            class="num rounded-t-[2px] pb-1 text-center text-[0.6875rem]"
            :class="[
              i === focusIdx ? 'bg-accent-soft font-semibold text-accent' : 'text-ink-3',
              labelClass(i),
            ]"
            :aria-label="ariaCol(c)"
            :aria-pressed="picked === i"
            data-testid="daily-col"
            @mouseenter="hover = i"
            @focus="hover = i"
            @blur="hover = null"
            @click="pick(i)"
          >
            {{ colLabel(c) }}
          </button>
          <div class="pb-1 pl-2 text-right text-[0.6875rem] text-ink-3">{{ t('daily.period') }}</div>
          <div class="pb-1 max-sm:hidden" />

          <!-- the server: its restarts that changed its own figures, and its gaps -->
          <div class="sticky left-0 z-[1] flex items-center bg-surface pr-2 text-[0.6875rem] text-ink-3">
            {{ t('daily.server') }}
          </div>
          <div
            v-for="(c, i) in cols"
            :key="`m${i}`"
            class="flex h-4 items-center justify-center gap-0.5 max-sm:h-6 max-sm:flex-col max-sm:gap-px"
            :class="i === focusIdx ? 'bg-accent-soft' : ''"
            aria-hidden="true"
            @mouseenter="hover = i"
            @click="pick(i)"
          >
            <svg
              v-if="c.restart"
              viewBox="0 0 24 24"
              class="h-2.5 w-2.5 shrink-0 text-ink-2"
              fill="none"
              stroke="currentColor"
              stroke-width="3"
              stroke-linecap="round"
              data-testid="daily-restart"
            >
              <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
              <path d="M3 3v5h5" />
            </svg>
            <span v-if="c.gap" class="h-1.5 w-1.5 shrink-0 rounded-full bg-warn" data-testid="daily-gap" />
          </div>
          <div />
          <div class="max-sm:hidden" />

          <template v-for="s in STRIPS" :key="s">
            <div
              class="sticky left-0 z-[1] flex min-w-0 flex-col justify-center border-t border-line/60 bg-surface pr-2"
            >
              <span class="truncate text-xs text-ink-2 max-sm:hidden">{{ t(`daily.${s}`) }}</span>
              <span class="truncate text-xs text-ink-2 sm:hidden">{{ t(`daily.short.${s}`) }}</span>
              <span class="text-[0.6875rem] text-ink-3">{{ stripUnit(s) }}</span>
            </div>
            <div
              v-if="allNa(s)"
              class="flex items-center justify-center border-t border-line/60 px-2 text-center text-[0.6875rem]"
              :class="
                badNa(s) && !(s === 'evaporation' && panNote) ? 'hatch-warn text-warn' : 'hatch text-ink-3'
              "
              :style="{ gridColumn: `span ${cols.length}` }"
              :data-testid="`daily-all-na-${s}`"
            >
              <span class="rounded bg-surface px-1.5">{{ allNaText(s) }}</span>
            </div>
            <template v-else>
              <div
                v-for="(c, i) in cols"
                :key="`${s}${i}`"
                class="relative border-t border-line/60"
                :class="[s === 'temperature' ? 'h-14' : 'h-9', i === focusIdx ? 'bg-accent-soft' : '']"
                aria-hidden="true"
                @mouseenter="hover = i"
                @click="pick(i)"
              >
                <div
                  v-if="c.na[stripKey(s)]"
                  class="bar absolute inset-y-0.5 rounded-[1px]"
                  :class="c.na[stripKey(s)] === 'bad_minutes' ? 'hatch-warn' : 'hatch'"
                />
                <div
                  v-else-if="s === 'temperature' && tempBar(c)"
                  class="bar absolute rounded-[2px]"
                  :class="[i === focusIdx ? 'bg-accent' : 'bg-ink-3', c.open ? 'opacity-50' : '']"
                  :style="tempBar(c)!"
                />
                <div
                  v-else-if="s !== 'temperature'"
                  class="bar absolute bottom-0 rounded-t-[2px]"
                  :class="[
                    s === 'rain' || i === focusIdx ? 'bg-accent' : 'bg-ink-3',
                    c.open ? 'opacity-50' : '',
                  ]"
                  :style="{ height: barHeight(c.v[s], s) }"
                />
              </div>
            </template>
            <div
              class="num flex flex-col items-end justify-center border-t border-line/60 pl-2 text-xs"
              :data-testid="`daily-period-${s}`"
            >
              <template v-if="s === 'temperature'">
                <span>{{ fmt(summary.tmax, 'tmax') }}</span>
                <span class="text-ink-2">{{ fmt(summary.tmin, 'tmin') }}</span>
              </template>
              <span v-else>{{ fmt(summary[s], s) }}</span>
            </div>
            <div
              class="flex items-center border-t border-line/60 pl-1.5 text-[0.6875rem] leading-tight text-ink-3 max-sm:hidden"
            >
              {{ t(`daily.caption.${CAPTION[s]}`) }}
            </div>
          </template>
        </div>
      </div>

      <!-- the read-out: the day pointed at, or selected, or the latest -->
      <div
        v-if="focus"
        class="mt-3 rounded-md border border-line bg-sunken/60 p-3"
        aria-live="polite"
        data-testid="daily-card"
      >
        <div class="mb-2 flex flex-wrap items-baseline justify-between gap-x-3">
          <p class="text-sm font-medium">
            {{ colName(focus) }}
            <span v-if="focus.open" class="font-normal text-ink-3">· {{ t('daily.soFar') }}</span>
            <span v-if="picked === focusIdx" class="ml-1 text-[0.6875rem] font-normal text-accent">{{
              t('daily.pinned')
            }}</span>
          </p>
          <span class="order-last flex w-full gap-2 pt-2 sm:hidden">
            <button type="button" class="btn flex-1" :disabled="!focusIdx" @click="pick((focusIdx ?? 1) - 1)">
              ‹ {{ t('common.previous') }}
            </button>
            <button
              type="button"
              class="btn flex-1"
              :disabled="focusIdx === lastWithData"
              @click="pick((focusIdx ?? 0) + 1)"
            >
              {{ t('common.next') }} ›
            </button>
          </span>
          <p
            v-if="minutes"
            class="num text-[0.6875rem]"
            :class="minutes.got < minutes.of ? 'text-warn' : 'text-ink-3'"
          >
            {{ t('daily.minutesOf', { got: int(minutes.got, lc), of: int(minutes.of, lc) }) }}
          </p>
        </div>
        <p v-if="!focus.days.length" class="text-xs text-ink-3">{{ t('daily.none') }}</p>
        <template v-else>
          <dl class="grid grid-cols-3 gap-x-4 gap-y-2.5 sm:grid-cols-6">
            <div v-for="st in stats" :key="st.key" class="min-w-0" :data-testid="`daily-stat-${st.key}`">
              <dt class="text-[0.6875rem] text-ink-3 sm:truncate">{{ st.label }}</dt>
              <dd>
                <span class="num text-lg leading-tight" :class="st.unit ? '' : 'text-ink-3'">{{
                  st.value
                }}</span>
                <span v-if="st.unit" class="ml-0.5 text-[0.6875rem] text-ink-3">{{ st.unit }}</span>
              </dd>
              <dd
                v-if="st.note"
                class="text-[0.6875rem] leading-snug"
                :class="st.warn ? 'text-warn' : 'text-ink-2'"
              >
                {{ st.note }}
              </dd>
            </div>
          </dl>
          <ul v-if="notes.length" class="mt-2.5 space-y-0.5 border-t border-line pt-2 text-[0.6875rem]">
            <li v-for="(n, j) in notes" :key="j" :class="n.warn ? 'text-warn' : 'text-ink-2'">
              {{ n.text }}
            </li>
          </ul>
        </template>
      </div>

      <div class="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[0.6875rem] text-ink-2">
        <span class="flex items-center gap-1.5"
          ><span class="h-2.5 w-1.5 rounded-[1px] bg-accent" />{{ t('daily.rain') }}</span
        >
        <span class="flex items-center gap-1.5"
          ><span class="hatch h-2.5 w-2.5 rounded-[1px]" />{{ t('daily.legend.na') }}</span
        >
        <span class="flex items-center gap-1.5"
          ><svg
            viewBox="0 0 24 24"
            class="h-2.5 w-2.5"
            fill="none"
            stroke="currentColor"
            stroke-width="3"
            stroke-linecap="round"
          >
            <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
            <path d="M3 3v5h5" /></svg
          >{{ t('daily.legend.restart') }}</span
        >
        <span class="flex items-center gap-1.5"
          ><span class="h-1.5 w-1.5 rounded-full bg-warn" />{{ t('daily.legend.gap') }}</span
        >
        <span v-if="panNote && !allNa('evaporation')" class="text-ink-3" data-testid="daily-pan">{{
          panNote
        }}</span>
      </div>
    </template>
  </section>
</template>

<style scoped>
/* bars keep a column's middle, never wider than a thumb, so a year's twelve columns still read as bars */
.bar {
  left: 50%;
  width: min(58%, 1.1rem);
  transform: translateX(-50%);
}
.hatch {
  background-image: repeating-linear-gradient(135deg, var(--s-line-strong) 0 1.5px, transparent 1.5px 5px);
}
.hatch-warn {
  background-image: repeating-linear-gradient(
    135deg,
    color-mix(in srgb, var(--s-warn) 75%, transparent) 0 1.5px,
    transparent 1.5px 5px
  );
}
</style>
