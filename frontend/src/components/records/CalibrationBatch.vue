<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, ApiProblem } from '@/api/client'
import type { ComponentRow } from '@/api/types'
import type { Locale } from '@/i18n'
import {
  counted,
  emptyForm,
  formBody,
  formDue,
  formIssue,
  laikState,
  sensorBefore,
  type CalibrationForm,
} from '@/utils/calibration'
import CalibrationFields from './CalibrationFields.vue'
import LaikAfter from './LaikAfter.vue'

// One calibration of several components (FR-REG-005, D:LAIK): the calibration team usually does a whole site in one
// visit. All are recorded, or none.
const props = defineProps<{ rows: ComponentRow[]; today: string }>()
const emit = defineEmits<{ saved: []; cancel: [] }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

const sites = computed(() => {
  const out = new Map<string, ComponentRow[]>()
  for (const c of props.rows) out.set(c.site, [...(out.get(c.site) ?? []), c])
  return [...out.values()]
})
const chosen = ref(new Set<number>())
function toggle(ids: number[], on: boolean) {
  const next = new Set(chosen.value)
  for (const id of ids)
    if (on) next.add(id)
    else next.delete(id)
  chosen.value = next
}
const all = (site: ComponentRow[]) => site.every((c) => chosen.value.has(c.id))

const form = ref<CalibrationForm>(emptyForm(props.today))
const issue = computed(() => formIssue(form.value, props.today))
// a calibration older than the latest one on record, or of a sensor replaced since (D:SWAP), changes nothing today
const after = (c: ComponentRow) => {
  if (
    !chosen.value.has(c.id) ||
    (c.calibration.last ?? '') > form.value.date ||
    sensorBefore(c, form.value.date)
  )
    return c.calibration.laik
  const { validated_on, result } = formBody(form.value)
  return counted(laikState({ next_due: formDue(form.value) || null, validated_on, result }, props.today))
}

const swapped = computed(() =>
  props.rows.filter((c) => chosen.value.has(c.id) && sensorBefore(c, form.value.date)),
)

const busy = ref(false)
const error = ref<string | null>(null)
const errorText = (code: string) =>
  t(`records.error.${code}`) === `records.error.${code}` ? t('common.error') : t(`records.error.${code}`)
async function save() {
  if (issue.value || !chosen.value.size || busy.value) return
  busy.value = true
  error.value = null
  try {
    await api.addCalibrations({ ...formBody(form.value), component_ids: [...chosen.value] })
    emit('saved')
  } catch (e) {
    error.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="flex flex-col gap-4 py-1" novalidate data-testid="calibration-batch" @submit.prevent="save">
    <p v-if="error" class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm" role="alert">
      {{ errorText(error) }}
    </p>
    <div class="flex flex-col gap-3">
      <span class="label">{{ t('calibration.batch.components', { n: chosen.size }) }}</span>
      <div
        v-for="s in sites"
        :key="s[0]!.site"
        class="flex flex-col gap-1.5"
        role="group"
        :aria-label="s[0]!.site_name[lc]"
      >
        <div class="flex items-baseline justify-between gap-3 text-xs">
          <span>{{ s[0]!.site_name[lc] }}</span>
          <button
            type="button"
            class="text-accent hover:underline"
            @click="
              toggle(
                s.map((c) => c.id),
                !all(s),
              )
            "
          >
            {{ all(s) ? t('calibration.batch.clear') : t('calibration.batch.all', { n: s.length }) }}
          </button>
        </div>
        <div class="flex flex-wrap gap-1.5">
          <button
            v-for="c in s"
            :key="c.id"
            type="button"
            class="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs"
            :class="
              chosen.has(c.id)
                ? 'border-accent bg-accent-soft font-medium text-ink'
                : 'border-line text-ink-2 hover:border-line-strong hover:text-ink'
            "
            :aria-pressed="chosen.has(c.id)"
            :aria-label="c.name[lc]"
            :title="c.name[lc]"
            @click="toggle([c.id], !chosen.has(c.id))"
          >
            <span aria-hidden="true">{{ chosen.has(c.id) ? '✓' : '○' }}</span>
            <span class="num">{{ c.type }}</span>
          </button>
        </div>
      </div>
    </div>
    <CalibrationFields v-model="form" :today="today" :issue="issue" />
    <p v-if="issue && form.performed_by" class="text-xs text-bad">{{ errorText(issue) }}</p>
    <p
      v-if="swapped.length"
      class="rounded border-l-3 border-warn bg-warn/10 px-3 py-2 text-[0.8125rem]"
      role="status"
    >
      {{
        t('calibration.swap.batch', {
          list: swapped.map((c) => `${c.site_name[lc]} ${c.type}`).join(', '),
        })
      }}
    </p>
    <LaikAfter v-if="chosen.size && !issue" :rows="rows" :after="after" />
    <div class="flex gap-2">
      <button type="submit" class="btn-primary" :disabled="!!issue || !chosen.size || busy">
        {{ t('calibration.batch.save', { n: chosen.size }, chosen.size) }}
      </button>
      <button type="button" class="btn" @click="emit('cancel')">{{ t('flags.form.cancel') }}</button>
    </div>
  </form>
</template>
