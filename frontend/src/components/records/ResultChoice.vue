<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import type { CalibrationResult } from '@/api/types'

// What a calibration certificate says (FR-REG-005, D:LAIK): still in process, laik or tidak laik. `value` null: a
// certificate entered before the results were kept, so none is chosen.
defineProps<{ value: CalibrationResult | 'process' | null; label: string }>()
const emit = defineEmits<{ pick: [CalibrationResult | 'process'] }>()
const { t } = useI18n()
const CHOICES = [
  { key: 'process', mark: '…', on: '' },
  { key: 'laik', mark: '✓', on: '!bg-ok/15 !text-ok' },
  { key: 'tidak_laik', mark: '✕', on: '!bg-bad/15 !text-bad' },
] as const
</script>

<template>
  <div class="seg shrink-0 self-start" role="group" :aria-label="label">
    <button
      v-for="c in CHOICES"
      :key="c.key"
      type="button"
      class="whitespace-nowrap"
      :class="value === c.key ? c.on : ''"
      :aria-pressed="value === c.key"
      @click="emit('pick', c.key)"
    >
      <span aria-hidden="true">{{ c.mark }}</span> {{ t(`calibration.result.${c.key}`) }}
    </button>
  </div>
</template>
