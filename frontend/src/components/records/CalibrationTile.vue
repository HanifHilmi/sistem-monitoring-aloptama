<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { ComponentRow } from '@/api/types'
import type { Locale } from '@/i18n'
import { dueShare } from '@/utils/calibration'

// One component on the calibration board (FR-REG-005, D:LAIK): whether it is laik operasi, and a line from its latest
// calibration to its due date with today on it. A mark and words, never colour alone (UX-005).
const props = defineProps<{ component: ComponentRow; today: string }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const cal = computed(() => props.component.calibration)
const MARK = {
  laik: { mark: '✓', cls: 'border-ok text-ok' },
  process: { mark: '✓', cls: 'border-dashed border-ok text-ok' },
  tidak_laik: { mark: '✕', cls: 'border-bad text-bad' },
  overdue: { mark: '!', cls: 'border-bad text-bad' },
  replaced: { mark: '!', cls: 'border-warn text-warn' },
  none: { mark: '–', cls: 'border-line-strong text-ink-3' },
  out: { mark: '○', cls: 'border-dashed border-line-strong text-ink-3' },
}
// out of service today: listed, not counted
const shown = computed(() => (cal.value.in_service ? cal.value.state : 'out'))
const stateText = computed(() =>
  cal.value.in_service ? t(`calibration.laik.state.${cal.value.state}`) : t('calibration.laik.tile.out'),
)
const share = computed(() =>
  cal.value.last && cal.value.next_due
    ? dueShare(cal.value.last, cal.value.next_due, props.today) * 100
    : null,
)
const note = computed(() => {
  const c = cal.value
  const n = Math.abs(c.days_left ?? 0)
  if (!c.in_service) return { text: t('calibration.laik.tile.out'), tone: 'text-ink-2' }
  if (c.state === 'replaced')
    return { text: t('calibration.laik.tile.replaced'), tone: 'font-medium text-ink' }
  if (c.state === 'none') return { text: t('calibration.laik.tile.none'), tone: 'text-ink-3' }
  if (c.state === 'tidak_laik') return { text: t('calibration.laik.tile.tidak_laik'), tone: 'text-bad' }
  if (c.state === 'overdue') return { text: t('calibration.laik.tile.overdue', { n }, n), tone: 'text-bad' }
  if (c.status === 'due_soon')
    return {
      text: n ? t('calibration.laik.tile.dueSoon', { n }, n) : t('calibration.laik.tile.dueToday'),
      mark: '◷ ',
      tone: 'font-medium text-ink',
    }
  return c.state === 'process' ? { text: t('calibration.laik.tile.process'), tone: 'text-ink-2' } : null
})
</script>

<template>
  <button
    type="button"
    class="grid w-full grid-cols-[1.375rem_minmax(0,1fr)_auto] items-center gap-x-2 gap-y-0.5 rounded-md border border-line bg-sunken px-2.5 py-2 text-left hover:border-line-strong"
    :title="stateText"
    data-testid="calibration-tile"
    :data-state="shown"
  >
    <span
      class="grid h-[1.375rem] w-[1.375rem] place-items-center rounded-full border-[1.5px] text-xs font-bold"
      :class="MARK[shown].cls"
      aria-hidden="true"
      >{{ MARK[shown].mark }}</span
    >
    <span class="truncate text-sm">{{ component.name[lc] }}</span>
    <span class="num text-[0.6875rem] text-ink-3">{{ component.type }}</span>
    <span class="sr-only">{{ stateText }}</span>
    <span class="relative col-span-2 col-start-2 mt-1 h-[5px] rounded-full bg-empty" aria-hidden="true">
      <template v-if="share !== null">
        <span class="absolute inset-y-0 left-0 rounded-full bg-line-strong" :style="{ width: `${share}%` }" />
        <span
          class="absolute -top-[3px] h-[11px] w-0.5 bg-ink"
          :style="{ left: `min(${share}%, 100% - 2px)` }"
        />
      </template>
    </span>
    <span class="num col-span-2 col-start-2 flex justify-between gap-2 text-[0.6875rem] text-ink-3">
      <span v-if="cal.last">{{ cal.last }}</span>
      <span v-if="note" :class="note.tone"
        ><span v-if="note.mark" class="text-warn" aria-hidden="true">{{ note.mark }}</span
        >{{ note.text }}</span
      >
      <span v-if="cal.next_due">{{ cal.next_due }}</span>
    </span>
  </button>
</template>
