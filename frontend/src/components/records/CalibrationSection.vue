<script setup lang="ts">
import { computed, ref, useTemplateRef } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, ApiProblem } from '@/api/client'
import type { Calibration, CalibrationDraft, ComponentRow } from '@/api/types'
import { useReveal } from '@/composables/useReveal'
import { emptyForm, formBody, formIssue, sensorBefore, type CalibrationForm } from '@/utils/calibration'
import { formatUtc } from '@/utils/time'
import CalibrationFields from './CalibrationFields.vue'

// A sensor's calibrations, newest first (FR-REG-005). An Admin records, corrects and removes them; every change is
// audited on the server.
const props = defineProps<{ component: ComponentRow; history: Calibration[]; editable: boolean }>()
const emit = defineEmits<{ changed: [] }>()
const { t } = useI18n()
const c = computed(() => props.component)
const today = new Date().toISOString().slice(0, 10)
const errorText = (code: string) =>
  t(`records.error.${code}`) === `records.error.${code}` ? t('common.error') : t(`records.error.${code}`)

const editing = ref<Calibration | 'new' | null>(null)
useReveal(useTemplateRef<HTMLElement>('form'), () => editing.value)
const draft = ref<CalibrationForm>(emptyForm(today))
// R3.7: which installed part the certificate covers; the last calibration's part is the usual answer
const part = ref<number | ''>('')
const partChoices = computed(() => c.value.parts)
function startNew() {
  const lastPart = props.history[0]?.part?.id
  draft.value = emptyForm(today)
  part.value = lastPart && partChoices.value.some((p) => p.id === lastPart) ? lastPart : ''
  editing.value = 'new'
  calError.value = null
}
function startEdit(r: Calibration) {
  draft.value = {
    date: r.date,
    performed_by: r.performed_by,
    certificate: r.certificate ?? '',
    mode: r.interval_months ? 'interval' : 'date',
    interval: r.interval_months ?? 12,
    next_due: r.next_due,
    validated_on: r.validated_on ?? '',
    result: r.result ?? '',
    notes: r.notes ?? '',
  }
  part.value = r.part?.id ?? ''
  editing.value = r
  calError.value = null
}
// a certificate entered before the results were kept may stay without one
const withoutResult = computed(
  () =>
    editing.value !== null &&
    editing.value !== 'new' &&
    !!editing.value.validated_on &&
    !editing.value.result,
)
// a date before the sensor now installed went in, without naming it: it is the calibration of the one before
const before = computed(() => sensorBefore(c.value, draft.value.date, part.value || null))
const calIssue = computed(() => formIssue(draft.value, today, withoutResult.value))
const calBusy = ref(false)
const calError = ref<string | null>(null)
const confirmRemove = ref<number | null>(null)
async function saveCal() {
  if (calIssue.value || calBusy.value) return
  calBusy.value = true
  calError.value = null
  const body: CalibrationDraft = {
    ...formBody(draft.value),
    component_id: c.value.id,
    part_id: part.value === '' ? null : part.value,
  }
  try {
    if (editing.value === 'new') await api.addCalibration(body)
    else if (editing.value) await api.updateCalibration(editing.value.id, body)
    editing.value = null
    emit('changed')
  } catch (e) {
    calError.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    calBusy.value = false
  }
}
async function removeCal(id: number) {
  calBusy.value = true
  try {
    await api.removeCalibration(id)
    confirmRemove.value = null
    emit('changed')
  } catch (e) {
    calError.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    calBusy.value = false
  }
}
</script>

<template>
  <section class="flex flex-col gap-3" :aria-label="t('calibration.title')">
    <div class="flex flex-wrap items-center gap-2">
      <h2 class="eyebrow">{{ t('calibration.title') }}</h2>
      <button
        v-if="editable && editing === null"
        type="button"
        class="btn-primary ml-auto py-1 text-xs"
        @click="startNew"
      >
        {{ t('calibration.record') }}
      </button>
    </div>

    <form
      v-if="editing !== null"
      ref="form"
      tabindex="-1"
      class="flex scroll-mt-20 flex-col gap-3 rounded-lg border border-line bg-surface p-3.5 outline-none"
      novalidate
      data-testid="calibration-form"
      @submit.prevent="saveCal"
    >
      <h3 class="text-sm font-semibold">
        {{ editing === 'new' ? t('calibration.record') : t('calibration.edit') }}
      </h3>
      <p v-if="calError" class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm" role="alert">
        {{ errorText(calError) }}
      </p>
      <CalibrationFields v-model="draft" :today="today" :issue="calIssue">
        <div class="flex flex-col gap-1.5">
          <label for="cal-part" class="label">{{ t('parts.calPart') }}</label>
          <select id="cal-part" v-model="part" class="input py-1.5" aria-describedby="cal-part-hint">
            <option value="">{{ t('parts.calWhole') }}</option>
            <option v-for="p in partChoices" :key="p.id" :value="p.id">
              {{ p.role }}{{ p.serial_number ? ` · ${t('records.sn', { sn: p.serial_number })}` : '' }}
            </option>
          </select>
          <span id="cal-part-hint" class="text-[0.6875rem] text-ink-3">{{ t('parts.calPartHint') }}</span>
        </div>
      </CalibrationFields>
      <p
        v-if="before"
        class="rounded border-l-3 border-warn bg-warn/10 px-3 py-2 text-[0.8125rem]"
        role="status"
        data-testid="calibration-before"
      >
        {{ t('calibration.swap.before', { date: before.installed_on, role: before.role }) }}
      </p>
      <p v-if="calIssue && draft.performed_by" class="text-xs text-bad">{{ errorText(calIssue) }}</p>
      <div class="flex gap-2">
        <button type="submit" class="btn-primary" :disabled="!!calIssue || calBusy">
          {{ t('calibration.save') }}
        </button>
        <button type="button" class="btn" @click="editing = null">{{ t('flags.form.cancel') }}</button>
      </div>
    </form>

    <p
      v-if="!history.length"
      class="rounded-lg border border-dashed border-line px-4 py-6 text-center text-sm text-ink-3"
    >
      {{ t('calibration.none') }}
    </p>
    <ol
      v-else
      class="flex flex-col rounded-lg border border-line bg-surface px-3.5 py-1"
      data-testid="calibration-history"
    >
      <li
        v-for="(r, i) in history"
        :key="r.id"
        class="flex flex-wrap gap-x-3 gap-y-1 border-t border-line py-2.5 text-sm first:border-0"
      >
        <span class="num w-24 shrink-0 max-sm:w-full" :class="i ? 'text-ink-3' : 'font-semibold'">{{
          r.date
        }}</span>
        <span class="min-w-0 flex-1">
          {{ r.performed_by }}
          <span v-if="r.certificate" class="num text-ink-3">· {{ r.certificate }}</span>
          <span v-if="r.part" class="num block text-xs text-ink-2" data-testid="calibration-part">
            {{ r.part.role
            }}{{ r.part.serial_number ? ` · ${t('records.sn', { sn: r.part.serial_number })}` : '' }}
          </span>
          <span class="num block text-xs" :class="r.validated_on ? 'text-ink-2' : 'font-medium text-ink'">
            {{
              r.validated_on
                ? t('calibration.validated', { date: r.validated_on })
                : `… ${t('calibration.pending')}`
            }}
            <strong
              v-if="r.validated_on"
              class="font-medium"
              :class="r.result === 'tidak_laik' ? 'text-bad' : r.result ? 'text-ok' : 'text-ink-3'"
              data-testid="calibration-result"
              >·
              {{ r.result ? t(`calibration.result.${r.result}`) : t('calibration.result.missing') }}</strong
            >
          </span>
          <span class="num block text-xs text-ink-2">
            {{ t('calibration.nextDue', { date: r.next_due }) }}
            <template v-if="r.interval_months">
              · {{ t('calibration.interval', { n: r.interval_months }) }}</template
            >
          </span>
          <span
            v-if="r.sensor_removed_on"
            class="num block text-xs font-medium text-ink"
            data-testid="calibration-swapped"
            ><span class="text-warn" aria-hidden="true">!</span>
            {{ t('calibration.swap.history', { date: r.sensor_removed_on }) }}</span
          >
          <span v-if="r.notes" class="block text-xs text-ink-2">{{ r.notes }}</span>
          <span class="block text-xs text-ink-3">{{ r.created_by }} · {{ formatUtc(r.created_at) }}</span>
          <span
            v-if="confirmRemove === r.id"
            class="mt-1 flex flex-wrap items-center gap-2 text-xs"
            role="alertdialog"
          >
            {{ t('calibration.removeConfirm') }}
            <button
              type="button"
              class="btn-danger py-0.5 text-xs"
              :disabled="calBusy"
              @click="removeCal(r.id)"
            >
              {{ t('calibration.remove') }}
            </button>
            <button type="button" class="btn py-0.5 text-xs" @click="confirmRemove = null">
              {{ t('flags.form.keep') }}
            </button>
          </span>
        </span>
        <span
          v-if="editable && editing === null && confirmRemove !== r.id"
          class="flex shrink-0 gap-3 text-xs"
        >
          <button type="button" class="text-accent hover:underline" @click="startEdit(r)">
            {{ t('flags.edit') }}
          </button>
          <button type="button" class="text-bad hover:underline" @click="confirmRemove = r.id">
            {{ t('calibration.remove') }}
          </button>
        </span>
      </li>
    </ol>
  </section>
</template>
