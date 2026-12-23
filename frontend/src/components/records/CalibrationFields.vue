<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CalibrationResult } from '@/api/types'
import { formDue, type CalibrationForm } from '@/utils/calibration'
import ResultChoice from './ResultChoice.vue'

// The fields of a calibration (FR-REG-005): the same for one component and for several at once. The slot holds what
// only one component has: the part its certificate names.
const form = defineModel<CalibrationForm>({ required: true })
const props = defineProps<{ today: string; issue: string | null }>()
const { t } = useI18n()
const due = computed(() => formDue(form.value))
const daysUntil = computed(() =>
  Math.round((Date.parse(`${due.value}T00:00:00Z`) - Date.parse(`${props.today}T00:00:00Z`)) / 86_400_000),
)
const result = computed(() => form.value.result || (form.value.validated_on ? null : 'process'))
function pick(r: CalibrationResult | 'process') {
  form.value.result = r === 'process' ? '' : r
  if (r === 'process') form.value.validated_on = '' // still in process: not validated
}
</script>

<template>
  <div class="grid gap-3 sm:grid-cols-2">
    <label class="flex flex-col gap-1.5">
      <span class="label">{{ t('calibration.date') }}</span>
      <input v-model="form.date" type="date" :max="today" class="input num py-1.5" />
    </label>
    <label class="flex flex-col gap-1.5">
      <span class="label">{{ t('calibration.performedBy') }}</span>
      <input v-model="form.performed_by" type="text" maxlength="100" class="input py-1.5" />
    </label>
  </div>
  <fieldset class="flex flex-col gap-2">
    <legend class="label mb-1">{{ t('calibration.nextDueLabel') }}</legend>
    <div class="flex flex-wrap items-center gap-3 text-sm">
      <label class="flex items-center gap-2">
        <input v-model="form.mode" type="radio" value="interval" class="accent-[var(--s-accent)]" />
        {{ t('calibration.every') }}
        <input
          v-model.number="form.interval"
          type="number"
          min="1"
          max="120"
          class="input num w-20 py-1"
          :disabled="form.mode !== 'interval'"
          :aria-label="t('calibration.months')"
        />
        {{ t('calibration.months') }}
      </label>
      <label class="flex items-center gap-2">
        <input v-model="form.mode" type="radio" value="date" class="accent-[var(--s-accent)]" />
        {{ t('calibration.onDate') }}
        <input
          v-model="form.next_due"
          type="date"
          class="input num py-1"
          :disabled="form.mode !== 'date'"
          :aria-label="t('calibration.nextDueLabel')"
        />
      </label>
    </div>
    <p v-if="due && !issue" class="num text-xs text-ink-2" data-testid="next-due-preview">
      {{ t('calibration.preview', { date: due, n: daysUntil }, daysUntil) }}
    </p>
  </fieldset>
  <div class="flex flex-col gap-1.5">
    <span class="label">{{ t('calibration.result.label') }}</span>
    <ResultChoice :value="result" :label="t('calibration.result.label')" @pick="pick" />
    <span class="text-[0.6875rem] text-ink-3">{{ t('calibration.result.hint') }}</span>
  </div>
  <div class="grid gap-3 sm:grid-cols-2">
    <label class="flex flex-col gap-1.5">
      <span class="label">{{ t('calibration.validatedOn') }}</span>
      <input
        v-model="form.validated_on"
        type="date"
        :min="form.date"
        :max="today"
        class="input num py-1.5"
        aria-describedby="validated-hint"
      />
      <span id="validated-hint" class="text-[0.6875rem] text-ink-3">{{
        t('calibration.validatedHint')
      }}</span>
    </label>
    <label class="flex flex-col gap-1.5">
      <span class="label">{{ t('calibration.certificate') }}</span>
      <input v-model="form.certificate" type="text" maxlength="100" class="input num py-1.5" />
    </label>
  </div>
  <slot />
  <label class="flex flex-col gap-1.5">
    <span class="label">{{ t('records.meta.notes') }}</span>
    <textarea v-model="form.notes" rows="2" maxlength="500" class="input" />
  </label>
</template>
