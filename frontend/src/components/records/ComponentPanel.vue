<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { api, ApiProblem } from '@/api/client'
import type { Calibration, CalibrationDraft, ComponentMeta, ComponentRow, JobRow } from '@/api/types'
import { useLoader } from '@/composables/useLoader'
import { emptyForm, formBody, formIssue, sensorBefore, type CalibrationForm } from '@/utils/calibration'
import { formatUtc } from '@/utils/time'
import CalibrationChip from './CalibrationChip.vue'
import CalibrationFields from './CalibrationFields.vue'
import PartsTab from './PartsTab.vue'

// One sensor in the registry (FR-REG-004/005/006): its record, its parts (R3.7), its calibration history (status
// derived from the latest record), and its in-service period. Every change is audited on the server.
export type PanelTab = 'details' | 'parts' | 'calibration' | 'service'
const props = defineProps<{ component: ComponentRow; tab?: PanelTab }>()
const emit = defineEmits<{ changed: [] }>()
const { t } = useI18n()
const tab = ref<PanelTab>(props.tab ?? 'details')
const TABS: PanelTab[] = ['details', 'parts', 'calibration', 'service']
const c = computed(() => props.component)
const today = new Date().toISOString().slice(0, 10)
const errorText = (code: string) =>
  t(`records.error.${code}`) === `records.error.${code}` ? t('common.error') : t(`records.error.${code}`)

// ---- details (FR-REG-004): the sensor as a whole; models and numbers belong to its parts (R3.7) ---------------
const META_KEYS = ['sensor_type', 'installed_on', 'notes'] as const
const meta = reactive<Record<(typeof META_KEYS)[number], string>>(
  Object.fromEntries(META_KEYS.map((k) => [k, ''])) as Record<(typeof META_KEYS)[number], string>,
)
function resetMeta() {
  for (const k of META_KEYS) meta[k] = (c.value.meta[k] as string | null | undefined) ?? ''
}
resetMeta()
const metaDirty = computed(() =>
  META_KEYS.some((k) => meta[k].trim() !== ((c.value.meta[k] as string | null | undefined) ?? '')),
)
const metaIssue = computed(() => (meta.installed_on && meta.installed_on > today ? 'date_in_future' : null))
const metaBusy = ref(false)
const metaError = ref<string | null>(null)
const metaSaved = ref(false)
async function saveMeta() {
  metaBusy.value = true
  metaError.value = null
  try {
    const body = Object.fromEntries(
      META_KEYS.map((k) => [k, meta[k].trim() || null]),
    ) as unknown as ComponentMeta
    await api.saveComponentMeta(c.value.id, body)
    metaSaved.value = true
    emit('changed')
  } catch (e) {
    metaError.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    metaBusy.value = false
  }
}

// ---- calibration (FR-REG-005) ------------------------------------------------------------------------
const history = useLoader<Calibration[]>(() => api.calibrations(c.value.id))
void history.load()
const editing = ref<Calibration | 'new' | null>(null)
const draft = ref<CalibrationForm>(emptyForm(today))
// R3.7: which installed part the certificate covers; the last calibration's part is the usual answer
const part = ref<number | ''>('')
const partChoices = computed(() => c.value.parts)
function startNew() {
  const lastPart = history.data.value?.[0]?.part?.id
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
    await history.load({ silent: true })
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
    await history.load({ silent: true })
    emit('changed')
  } catch (e) {
    calError.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    calBusy.value = false
  }
}

// ---- in-service period (FR-REG-006, from R2.2) --------------------------------------------------------
const toInput = (iso: string | null) => (iso ? iso.slice(0, 16) : '')
const fromInput = (v: string) => (v ? `${v}:00Z` : null)
const from = ref(toInput(c.value.in_service_from))
const to = ref(toInput(c.value.in_service_to))
watch(
  () => c.value.id,
  () => {
    from.value = toInput(c.value.in_service_from)
    to.value = toInput(c.value.in_service_to)
    resetMeta()
  },
)
const serviceIssue = computed(() => (from.value && to.value && from.value >= to.value ? 'order' : null))
const serviceUnchanged = computed(
  () =>
    fromInput(from.value) === (c.value.in_service_from ? toInput(c.value.in_service_from) + ':00Z' : null) &&
    fromInput(to.value) === (c.value.in_service_to ? toInput(c.value.in_service_to) + ':00Z' : null),
)
const serviceBusy = ref(false)
const serviceError = ref<string | null>(null)
const job = ref<JobRow | null>(null)
async function saveService() {
  if (serviceIssue.value || serviceBusy.value) return
  serviceBusy.value = true
  serviceError.value = null
  try {
    const r = await api.saveInService(c.value.id, fromInput(from.value), fromInput(to.value))
    job.value = r.job
    emit('changed')
  } catch (e) {
    serviceError.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    serviceBusy.value = false
  }
}
</script>

<template>
  <div class="flex flex-col gap-4 py-1">
    <div class="seg self-start" role="group" :aria-label="t('records.tabs')">
      <button v-for="k in TABS" :key="k" type="button" :aria-pressed="tab === k" @click="tab = k">
        {{ t(`records.tab.${k}`) }}
      </button>
    </div>

    <!-- details -->
    <form v-if="tab === 'details'" class="flex flex-col gap-3" novalidate @submit.prevent="saveMeta">
      <p v-if="metaError" class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm" role="alert">
        {{ errorText(metaError) }}
      </p>
      <div class="grid gap-3 sm:grid-cols-2">
        <label class="flex flex-col gap-1.5">
          <span class="label">{{ t('records.meta.sensor_type') }}</span>
          <input v-model="meta.sensor_type" type="text" maxlength="100" class="input py-1.5" />
        </label>
        <label class="flex flex-col gap-1.5">
          <span class="label">{{ t('records.meta.installed_on') }}</span>
          <input v-model="meta.installed_on" type="date" :max="today" class="input num py-1.5" />
        </label>
      </div>
      <p class="-mt-1 text-xs text-ink-3">
        {{ t('parts.detailsHint', { n: c.parts.length }, c.parts.length) }}
        <button type="button" class="text-accent hover:underline" @click="tab = 'parts'">
          {{ t('parts.open') }}
        </button>
      </p>
      <label class="flex flex-col gap-1.5">
        <span class="label">{{ t('records.meta.notes') }}</span>
        <textarea v-model="meta.notes" rows="2" maxlength="500" class="input" />
      </label>
      <p v-if="metaIssue" class="text-xs text-bad">{{ errorText(metaIssue) }}</p>
      <div class="flex flex-wrap items-center gap-2 border-t border-line pt-3">
        <button type="submit" class="btn-primary" :disabled="!metaDirty || !!metaIssue || metaBusy">
          {{ t('records.save') }}
        </button>
        <span v-if="metaSaved && !metaDirty" class="text-xs text-ok" role="status">{{
          t('settings.saved')
        }}</span>
      </div>
    </form>

    <!-- parts (R3.7) -->
    <PartsTab v-else-if="tab === 'parts'" :component="c" @changed="emit('changed')" />

    <!-- calibration -->
    <section
      v-else-if="tab === 'calibration'"
      class="flex flex-col gap-3"
      :aria-label="t('records.tab.calibration')"
    >
      <div class="flex flex-wrap items-center gap-2">
        <CalibrationChip :calibration="c.calibration" />
        <span v-if="c.calibration.next_due" class="num text-xs text-ink-2">{{
          t('calibration.nextDue', { date: c.calibration.next_due })
        }}</span>
        <button
          v-if="editing === null"
          type="button"
          class="btn-primary ml-auto py-1 text-xs"
          @click="startNew"
        >
          {{ t('calibration.record') }}
        </button>
      </div>

      <form
        v-if="editing !== null"
        class="flex flex-col gap-3 rounded-md border border-line bg-sunken/60 p-3"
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

      <h3 class="eyebrow mt-1">{{ t('calibration.history') }}</h3>
      <div v-if="!history.data.value" class="h-16 animate-pulse rounded bg-sunken" aria-busy="true" />
      <p v-else-if="!history.data.value.length" class="text-sm text-ink-3">{{ t('calibration.none') }}</p>
      <ol v-else class="flex flex-col" data-testid="calibration-history">
        <li
          v-for="(r, i) in history.data.value"
          :key="r.id"
          class="flex gap-3 border-t border-line py-2 text-sm"
        >
          <span class="num w-24 shrink-0" :class="i ? 'text-ink-3' : 'font-semibold'">{{ r.date }}</span>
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
          <span v-if="editing === null && confirmRemove !== r.id" class="flex shrink-0 gap-2 text-xs">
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

    <!-- in-service period -->
    <form v-else class="flex flex-col gap-4" novalidate @submit.prevent="saveService">
      <p class="text-sm text-ink-2">{{ t('components.explain') }}</p>
      <p v-if="c.is_dcp" class="text-sm text-ink-3">{{ t('components.dcpHint') }}</p>
      <template v-else>
        <p
          v-if="serviceError"
          class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm"
          role="alert"
        >
          {{ t('common.error') }}
        </p>
        <label class="flex flex-col gap-1.5">
          <span class="label">{{ t('components.from') }}</span>
          <input v-model="from" type="datetime-local" class="input py-1.5" />
          <span class="text-xs text-ink-3">{{ t('components.fromHint') }}</span>
        </label>
        <label class="flex flex-col gap-1.5">
          <span class="label">{{ t('components.to') }}</span>
          <input v-model="to" type="datetime-local" class="input py-1.5" />
          <span class="text-xs text-ink-3">{{ t('components.toHint') }}</span>
        </label>
        <p v-if="serviceIssue" class="text-xs text-bad">{{ t('components.order') }}</p>
        <p class="rounded-md border border-line bg-sunken/60 p-3 text-xs text-ink-2">
          {{ t('components.effect') }}
        </p>
        <p v-if="job" class="text-xs text-ink-2" role="status">
          {{ t('mandatory.saved') }}
          <RouterLink to="/admin/jobs" class="text-accent hover:underline">{{
            t('mandatory.jobLink', { id: job.id })
          }}</RouterLink>
        </p>
        <div class="flex gap-2 border-t border-line pt-4">
          <button
            type="submit"
            class="btn-primary"
            :disabled="!!serviceIssue || serviceUnchanged || serviceBusy"
          >
            {{ t('components.save') }}
          </button>
        </div>
      </template>
    </form>
  </div>
</template>
