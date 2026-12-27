<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MatrixResponse, MatrixRow } from '@/api/types'
import type { Locale } from '@/i18n'
import { useDisplayStore } from '@/stores/display'
import { figureLevel, int, LEVEL_BG, LEVEL_ON, matrixLost } from '@/utils/format'

// One row of the board as a calendar (UX-006): every day a square large enough for a finger, with the minutes lost.
const props = defineProps<{ matrix: MatrixResponse; row: MatrixRow; colLabel: (i: number) => string }>()
const emit = defineEmits<{ pick: [MatrixRow, number] }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const display = useDisplayStore()
const daily = computed(() => props.matrix.bucket === 'day')
const tag = computed(() => (lc.value === 'id' ? 'id-ID' : 'en-GB'))
const date = (i: number) => new Date(`${props.matrix.buckets[i]!.start}T00:00:00Z`)
const weekdays = computed(() => {
  const f = new Intl.DateTimeFormat(tag.value, { weekday: 'short', timeZone: 'UTC' })
  return Array.from({ length: 7 }, (_, i) => f.format(new Date(Date.UTC(2026, 5, 1 + i))))
})
const blanks = computed(() => (daily.value ? (date(0).getUTCDay() + 6) % 7 : 0))
// the month is named where it starts, when the period runs over more than one
const months = computed(() => new Set(props.matrix.buckets.map((b) => b.start.slice(0, 7))).size)
const label = (i: number) =>
  daily.value && (months.value === 1 || (i > 0 && date(i).getUTCDate() > 1))
    ? String(date(i).getUTCDate())
    : new Intl.DateTimeFormat(tag.value, { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(date(i))
const lost = (i: number) => matrixLost(props.matrix.rows, props.row, i)
const lv = (i: number) => figureLevel(props.row.cells[i], display.thresholds, lost(i))
</script>

<template>
  <div class="grid gap-1" :class="daily ? 'grid-cols-7' : 'grid-cols-4'" data-testid="row-calendar">
    <template v-if="daily">
      <span v-for="w in weekdays" :key="w" class="text-center text-xs text-ink-3" aria-hidden="true">{{
        w
      }}</span>
      <span v-for="i in blanks" :key="`b${i}`" data-blank />
    </template>
    <button
      v-for="(c, i) in row.cells"
      :key="i"
      type="button"
      class="flex h-12 min-w-0 flex-col items-center justify-center rounded-md"
      :class="[LEVEL_BG[lv(i)], LEVEL_ON[lv(i)]]"
      :disabled="c.pct === null"
      :aria-label="`${colLabel(i)} · ${c.pct === null ? t('board.noCoverage') : t('board.missing', { n: int(lost(i), lc) })}`"
      @click="emit('pick', row, i)"
    >
      <span class="text-sm leading-tight font-semibold">{{ label(i) }}</span>
      <span v-if="lost(i) > 0" class="num text-[0.6875rem] leading-tight">{{ int(lost(i), lc) }}</span>
    </button>
  </div>
</template>
