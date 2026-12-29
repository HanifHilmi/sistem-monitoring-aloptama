<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { api, ApiProblem } from '@/api/client'
import type { ComponentMeta, ComponentRow, JobRow } from '@/api/types'

// A sensor as a whole (FR-REG-004) and its in-service period (FR-REG-006); models and numbers belong to its parts. The
// period changes figures, so it is saved on its own and starts a recompute.
const props = defineProps<{ component: ComponentRow }>()
const emit = defineEmits<{ changed: [] }>()
const { t } = useI18n()
const c = computed(() => props.component)
const today = new Date().toISOString().slice(0, 10)
const errorText = (code: string) =>
  t(`records.error.${code}`) === `records.error.${code}` ? t('common.error') : t(`records.error.${code}`)

const KEYS = ['sensor_type', 'installed_on', 'notes'] as const
const meta = reactive({
  sensor_type: c.value.meta.sensor_type ?? '',
  installed_on: c.value.meta.installed_on ?? '',
  notes: c.value.meta.notes ?? '',
})
const metaDirty = computed(() => KEYS.some((k) => meta[k].trim() !== (c.value.meta[k] ?? '')))
const metaIssue = computed(() => (meta.installed_on && meta.installed_on > today ? 'date_in_future' : null))
const metaBusy = ref(false)
const metaError = ref<string | null>(null)
const metaSaved = ref(false)
async function saveMeta() {
  if (metaIssue.value || metaBusy.value) return
  metaBusy.value = true
  metaError.value = null
  try {
    const body = Object.fromEntries(KEYS.map((k) => [k, meta[k].trim() || null])) as unknown as ComponentMeta
    await api.saveComponentMeta(c.value.id, body)
    metaSaved.value = true
    emit('changed')
  } catch (e) {
    metaError.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    metaBusy.value = false
  }
}

const toInput = (iso: string | null) => (iso ? iso.slice(0, 16) : '')
const fromInput = (v: string) => (v ? `${v}:00Z` : null)
const from = ref(toInput(c.value.in_service_from))
const to = ref(toInput(c.value.in_service_to))
const serviceIssue = computed(() => !!from.value && !!to.value && from.value >= to.value)
const serviceUnchanged = computed(
  () => from.value === toInput(c.value.in_service_from) && to.value === toInput(c.value.in_service_to),
)
const serviceBusy = ref(false)
const serviceError = ref(false)
const job = ref<JobRow | null>(null)
async function saveService() {
  if (serviceIssue.value || serviceBusy.value) return
  serviceBusy.value = true
  serviceError.value = false
  try {
    job.value = (await api.saveInService(c.value.id, fromInput(from.value), fromInput(to.value))).job
    emit('changed')
  } catch {
    serviceError.value = true
  } finally {
    serviceBusy.value = false
  }
}
</script>

<template>
  <div class="flex flex-col gap-6 py-1">
    <form class="flex flex-col gap-3" novalidate data-testid="sensor-form" @submit.prevent="saveMeta">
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
      <label class="flex flex-col gap-1.5">
        <span class="label">{{ t('records.meta.notes') }}</span>
        <textarea v-model="meta.notes" rows="2" maxlength="500" class="input" />
      </label>
      <p v-if="metaIssue" class="text-xs text-bad">{{ errorText(metaIssue) }}</p>
      <div class="flex flex-wrap items-center gap-2">
        <button type="submit" class="btn-primary" :disabled="!metaDirty || !!metaIssue || metaBusy">
          {{ t('records.save') }}
        </button>
        <span v-if="metaSaved && !metaDirty" class="text-xs text-ok" role="status">{{
          t('settings.saved')
        }}</span>
      </div>
    </form>

    <form
      class="flex flex-col gap-4 border-t border-line pt-4"
      novalidate
      data-testid="service-form"
      @submit.prevent="saveService"
    >
      <h3 class="eyebrow">{{ t('components.period') }}</h3>
      <p v-if="c.is_dcp" class="text-sm text-ink-3">{{ t('components.dcpHint') }}</p>
      <template v-else>
        <p class="text-sm text-ink-2">{{ t('components.explain') }}</p>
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
        <button
          type="submit"
          class="btn-primary self-start"
          :disabled="serviceIssue || serviceUnchanged || serviceBusy"
        >
          {{ t('components.save') }}
        </button>
      </template>
    </form>
  </div>
</template>
