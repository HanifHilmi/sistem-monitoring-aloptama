<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, ApiProblem } from '@/api/client'
import type { CalibrationResult, ComponentRow } from '@/api/types'
import type { Locale } from '@/i18n'
import { counted, laikState } from '@/utils/calibration'
import LaikAfter from './LaikAfter.vue'
import ResultChoice from './ResultChoice.vue'

// What the certificates of one calibration say (FR-REG-005, D:LAIK), entered together when they arrive. Those left
// "in process" stay as they are; the others are saved together, or none.
const props = defineProps<{ rows: ComponentRow[]; today: string }>()
const emit = defineEmits<{ saved: []; cancel: [] }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

// The calibrations still in process, by their date; the newest date with the most components first.
const groups = computed(() => {
  const out = new Map<string, ComponentRow[]>()
  for (const c of props.rows)
    if (c.calibration.pending) out.set(c.calibration.last!, [...(out.get(c.calibration.last!) ?? []), c])
  return [...out.entries()]
    .map(([date, rows]) => ({ date, rows }))
    .sort((a, b) => b.rows.length - a.rows.length || b.date.localeCompare(a.date))
})
const picked = ref('')
const group = computed(() => groups.value.find((g) => g.date === picked.value) ?? groups.value[0] ?? null)
const sites = computed(() => {
  const out = new Map<string, ComponentRow[]>()
  for (const c of group.value?.rows ?? []) out.set(c.site, [...(out.get(c.site) ?? []), c])
  return [...out.values()]
})
const results = ref<Record<number, CalibrationResult>>({})
const validated = ref('')
const certificate = ref('')
function pick(c: ComponentRow, r: CalibrationResult | 'process') {
  const next = { ...results.value }
  if (r === 'process') delete next[c.id]
  else next[c.id] = r
  results.value = next
}
function open(date: string) {
  picked.value = date
  results.value = {}
}
const allLaik = () =>
  (results.value = Object.fromEntries((group.value?.rows ?? []).map((c) => [c.id, 'laik' as const])))
const n = computed(() => Object.keys(results.value).length)
const issue = computed(() => {
  if (!validated.value) return n.value ? 'validated_on_required' : null
  if (validated.value > props.today) return 'date_in_future'
  return group.value && validated.value < group.value.date ? 'validated_before_date' : null
})
const after = (c: ComponentRow) => {
  const result = results.value[c.id]
  return result
    ? counted(laikState({ ...c.calibration, validated_on: validated.value, result }, props.today))
    : c.calibration.laik
}

const busy = ref(false)
const error = ref<string | null>(null)
const errorText = (code: string) =>
  t(`records.error.${code}`) === `records.error.${code}` ? t('common.error') : t(`records.error.${code}`)
async function save() {
  if (issue.value || !n.value || busy.value) return
  busy.value = true
  error.value = null
  try {
    await api.addResults({
      validated_on: validated.value,
      certificate: certificate.value.trim() || null,
      results: (group.value?.rows ?? [])
        .filter((c) => results.value[c.id])
        .map((c) => ({ id: c.calibration.id!, result: results.value[c.id]! })),
    })
    emit('saved')
  } catch (e) {
    error.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <p v-if="!group" class="py-1 text-sm text-ink-2">{{ t('calibration.results.none') }}</p>
  <form
    v-else
    class="flex flex-col gap-4 py-1"
    novalidate
    data-testid="certificate-results"
    @submit.prevent="save"
  >
    <p v-if="error" class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm" role="alert">
      {{ errorText(error) }}
    </p>
    <div v-if="groups.length > 1" class="flex flex-col gap-1.5">
      <span class="label">{{ t('calibration.results.which') }}</span>
      <div class="flex flex-wrap gap-1.5" role="group" :aria-label="t('calibration.results.which')">
        <button
          v-for="g in groups"
          :key="g.date"
          type="button"
          class="num rounded-md border px-2.5 py-1 text-xs"
          :class="
            g === group
              ? 'border-accent bg-accent-soft font-medium text-ink'
              : 'border-line text-ink-2 hover:border-line-strong hover:text-ink'
          "
          :aria-pressed="g === group"
          @click="open(g.date)"
        >
          {{ g.date }} <span class="text-ink-3">{{ g.rows.length }}</span>
        </button>
      </div>
    </div>
    <p class="text-xs text-ink-2">
      {{ t('calibration.results.subtitle', { date: group.date, n: group.rows.length }, group.rows.length) }}
    </p>
    <div class="grid gap-3 sm:grid-cols-2">
      <label class="flex flex-col gap-1.5">
        <span class="label">{{ t('calibration.validatedOn') }}</span>
        <input v-model="validated" type="date" :min="group.date" :max="today" class="input num py-1.5" />
      </label>
      <label class="flex flex-col gap-1.5">
        <span class="label">{{ t('calibration.results.certificate') }}</span>
        <input
          v-model="certificate"
          type="text"
          maxlength="100"
          class="input num py-1.5"
          :placeholder="t('calibration.results.certificateHint')"
        />
      </label>
    </div>
    <div class="flex items-center justify-between gap-3">
      <span class="label">{{ t('calibration.result.label') }}</span>
      <button type="button" class="btn py-1 text-xs" @click="allLaik">
        <span aria-hidden="true">✓</span> {{ t('calibration.results.allLaik') }}
      </button>
    </div>
    <div v-for="s in sites" :key="s[0]!.site" class="flex flex-col">
      <h3 class="mb-1 border-b border-line pb-1 text-xs text-ink-2">{{ s[0]!.site_name[lc] }}</h3>
      <div
        v-for="c in s"
        :key="c.id"
        class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 py-1"
        data-testid="result-line"
      >
        <span class="text-[0.8125rem]">{{ c.name[lc] }}</span>
        <ResultChoice
          :value="results[c.id] ?? 'process'"
          :label="`${c.site_name[lc]} · ${c.name[lc]}`"
          @pick="(r) => pick(c, r)"
        />
      </div>
    </div>
    <p class="text-xs text-ink-3">{{ t('calibration.results.keep') }}</p>
    <p v-if="issue" class="text-xs text-bad">{{ errorText(issue) }}</p>
    <LaikAfter v-if="n && !issue" :rows="rows" :after="after" />
    <div class="flex gap-2">
      <button type="submit" class="btn-primary" :disabled="!!issue || !n || busy">
        {{ t('calibration.results.save', { n }, n) }}
      </button>
      <button type="button" class="btn" @click="emit('cancel')">{{ t('flags.form.cancel') }}</button>
    </div>
  </form>
</template>
