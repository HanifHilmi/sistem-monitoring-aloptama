<script setup lang="ts">
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { DailyValuesDay, DailyValuesResponse } from '@/api/types'
import { useLoader } from '@/composables/useLoader'
import type { Locale } from '@/i18n'
import { int } from '@/utils/format'

// An AWS's daily values (FR-DSH-014 [D:DIGI-D8]), worked out from the minutes SIMOLA holds: each stretch between two
// server stops counts to its end, so a restart doesn't set the day back to zero as it does the server's own columns.
// Minutes confirmed as bad are left out of the temperatures, and a running total with one shows "n/a" [D:DIGI-D11].
const props = defineProps<{ code: string; from: Date; to: Date }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

const loader = useLoader<DailyValuesResponse>(() => api.daily(props.code, props.from, props.to))
watch(
  () => `${props.code}|${props.from.toISOString()}|${props.to.toISOString()}`,
  () => void loader.load(),
  { immediate: true },
)

const COLUMNS = [
  { key: 'rain', unit: 'mm', digits: 1 },
  { key: 'tmax', unit: '°C', digits: 1 },
  { key: 'tmin', unit: '°C', digits: 1 },
  { key: 'evaporation', unit: 'mm', digits: 1 },
  { key: 'sunshine', unit: 'h', digits: 1 },
  { key: 'radiation', unit: 'J/cm²', digits: 0 },
] as const

const numFmt = (digits: number) =>
  new Intl.NumberFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
const fmt = (v: number | null, digits: number) => (v === null ? '—' : numFmt(digits).format(v))
const unavailable = (d: DailyValuesDay, key: string) =>
  d.not_available?.[key as keyof DailyValuesDay['values']]
const dayFmt = computed(
  () =>
    new Intl.DateTimeFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
      timeZone: 'UTC',
    }),
)
const dayName = (d: DailyValuesDay) => dayFmt.value.format(new Date(`${d.day}T00:00:00Z`))
const open = (d: DailyValuesDay) => d.expected < 1440
const restart = (d: DailyValuesDay) =>
  d.stops.length
    ? t('daily.restart', {
        from: d.stops[0]!.from,
        to: d.stops[d.stops.length - 1]!.to,
        rain: fmt(d.server.rain, 1),
        tmax: fmt(d.server.tmax, 1),
      })
    : ''
/** What was left out of the day, or made a value not available (D11, P9). */
const badNotes = (d: DailyValuesDay): string[] => {
  const out: string[] = []
  if (d.left_out) out.push(t('daily.leftOut', { n: int(d.left_out, lc.value) }, d.left_out))
  const na = COLUMNS.filter((c) => unavailable(d, c.key))
  if (na.length)
    out.push(
      t('daily.notAvailableNote', {
        values: na
          .map(
            (c) =>
              `${t(`daily.${c.key}`)} (${t('daily.minutesShort', { n: int(unavailable(d, c.key)!.minutes, lc.value) })})`,
          )
          .join(', '),
      }),
    )
  return out
}
</script>

<template>
  <section
    class="min-w-0 rounded-lg border border-line bg-surface p-3 sm:p-4"
    :aria-label="t('daily.title')"
    data-testid="daily-values"
  >
    <h3 class="eyebrow mb-1">{{ t('daily.title') }}</h3>
    <p class="mb-2 max-w-3xl text-xs text-ink-3">{{ t('daily.hint') }}</p>
    <div v-if="loader.loading.value && !loader.data.value" class="h-40 animate-pulse rounded bg-sunken" />
    <p v-else-if="loader.error.value" class="text-xs text-warn" role="alert">
      {{ t('common.error') }}
      <button type="button" class="icon-btn" @click="loader.load()">{{ t('common.retry') }}</button>
    </p>
    <p v-else-if="!loader.data.value?.days.length" class="text-xs text-ink-3">{{ t('daily.none') }}</p>
    <div v-else class="max-h-[28rem] overflow-auto">
      <table class="w-full min-w-[40rem] text-xs">
        <thead class="sticky top-0 bg-surface text-left text-ink-3">
          <tr class="border-b border-line">
            <th scope="col" class="py-1.5 pr-3 font-medium">{{ t('daily.day') }}</th>
            <th v-for="c in COLUMNS" :key="c.key" scope="col" class="py-1.5 pr-3 text-right font-medium">
              {{ t(`daily.${c.key}`) }} <span class="font-normal">{{ c.unit }}</span>
            </th>
            <th scope="col" class="py-1.5 text-right font-medium">{{ t('daily.minutes') }}</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="d in loader.data.value.days" :key="d.day">
            <tr class="border-b border-line/60" data-testid="daily-row">
              <th scope="row" class="py-1.5 pr-3 text-left font-normal whitespace-nowrap text-ink-2">
                {{ dayName(d) }}
                <span v-if="open(d)" class="text-ink-3">· {{ t('daily.soFar') }}</span>
              </th>
              <td v-for="c in COLUMNS" :key="c.key" class="num py-1.5 pr-3 text-right">
                <span
                  v-if="unavailable(d, c.key)"
                  class="text-warn"
                  :title="t('daily.notAvailableTitle', { n: unavailable(d, c.key)!.minutes })"
                  >{{ t('daily.notAvailable') }}</span
                >
                <template v-else>{{ fmt(d.values[c.key], c.digits) }}</template>
              </td>
              <td
                class="num py-1.5 text-right whitespace-nowrap"
                :class="d.minutes < d.expected ? 'font-medium text-warn' : 'text-ink-3'"
              >
                {{ int(d.minutes, lc) }} / {{ int(d.expected, lc) }}
              </td>
            </tr>
            <tr v-if="d.stops.length" class="border-b border-line/60" data-testid="daily-restart">
              <td :colspan="COLUMNS.length + 2" class="pb-2 text-[0.6875rem] text-warn">
                {{ restart(d) }}
              </td>
            </tr>
            <tr v-if="badNotes(d).length" class="border-b border-line/60" data-testid="daily-left-out">
              <td :colspan="COLUMNS.length + 2" class="pb-2 text-[0.6875rem] text-ink-2">
                {{ badNotes(d).join(' ') }}
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </section>
</template>
