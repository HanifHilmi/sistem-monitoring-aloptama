<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, ApiProblem } from '@/api/client'
import { SERVER_PLACE, type Equipment, type EquipmentDraft } from '@/api/types'
import type { Locale } from '@/i18n'
import { useDisplayStore } from '@/stores/display'
import { suggestCode } from '@/utils/parts'
import { looksLikeAddress } from '@/utils/topology'
import DeleteRecord from './DeleteRecord.vue'

// Adds supporting equipment, changes everything about it, or deletes it (FR-REG-008). A computer SIMOLA reads from can't
// be ended or deleted here.
const props = defineProps<{
  system: string
  value?: Equipment
  /** a new one's name to begin with */ suggested?: string
}>()
const emit = defineEmits<{ done: [saved: Equipment]; deleted: []; cancel: [] }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const errorText = (code: string) =>
  t(`records.error.${code}`) === `records.error.${code}` ? t('common.error') : t(`records.error.${code}`)

const places = ref<{ slug: string; name: string }[]>([])
void useDisplayStore()
  .system(props.system)
  .then((info) => (places.value = info.sites.map((s) => ({ slug: s.slug, name: s.name[lc.value] }))))

const toInput = (iso: string | null | undefined) => (iso ? iso.slice(0, 16) : '')
const fromInput = (v: string) => (v ? `${v}:00Z` : null)
const form = reactive({
  name: props.value?.name ?? props.suggested ?? '',
  place: props.value?.place ?? SERVER_PLACE,
  code: props.value?.code ?? (props.suggested ? suggestCode(props.suggested) : ''),
  from: toInput(props.value?.in_service_from),
  to: toInput(props.value?.in_service_to),
  notes: props.value?.notes ?? '',
})
// a new one's code follows the name until it is typed
const typed = ref(false)
watch(
  () => form.name,
  (name) => {
    if (!props.value && !typed.value) form.code = suggestCode(name)
  },
)
function typeCode(e: Event) {
  typed.value = true
  form.code = (e.target as HTMLInputElement).value.toUpperCase().replace(/\s+/g, '-')
}

const issue = computed(() => {
  if (!form.name.trim()) return 'name_required'
  if (looksLikeAddress(form.name)) return 'name_is_address'
  if (!form.code) return 'code_required'
  if (!/^[A-Z0-9]+(-[A-Z0-9]+)*$/.test(form.code)) return 'invalid_code'
  if (form.from && form.to && form.from >= form.to) return 'invalid_period'
  return null
})
const busy = ref(false)
const error = ref<string | null>(null)
async function submit() {
  if (issue.value || busy.value) return
  busy.value = true
  error.value = null
  const draft: EquipmentDraft = {
    code: form.code,
    name: form.name.trim(),
    place: form.place,
    in_service_from: fromInput(form.from),
    in_service_to: fromInput(form.to),
    notes: form.notes.trim() || null,
  }
  try {
    emit(
      'done',
      props.value
        ? await api.saveEquipment(props.system, props.value.code, draft)
        : await api.addEquipment(props.system, draft),
    )
  } catch (e) {
    error.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="flex flex-col gap-4 py-1" novalidate data-testid="equipment-form" @submit.prevent="submit">
    <p v-if="error" class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm" role="alert">
      {{ errorText(error) }}
    </p>
    <div class="flex flex-col gap-1.5">
      <label for="eq-name" class="label">{{ t('equipment.name') }}</label>
      <input
        id="eq-name"
        v-model="form.name"
        type="text"
        maxlength="60"
        class="input py-1.5"
        aria-describedby="eq-name-hint"
      />
      <span id="eq-name-hint" class="text-[0.6875rem] text-ink-3">{{ t('equipment.nameHint') }}</span>
    </div>
    <div class="flex flex-col gap-1.5">
      <span class="label">{{ t('equipment.place') }}</span>
      <div class="seg flex-wrap self-start" role="group" :aria-label="t('equipment.place')">
        <button type="button" :aria-pressed="form.place === SERVER_PLACE" @click="form.place = SERVER_PLACE">
          {{ t('equipment.server') }}
        </button>
        <button
          v-for="p in places"
          :key="p.slug"
          type="button"
          :aria-pressed="form.place === p.slug"
          @click="form.place = p.slug"
        >
          {{ p.name }}
        </button>
      </div>
    </div>
    <div class="flex flex-col gap-1.5">
      <label for="eq-code" class="label">{{ t('equipment.code') }}</label>
      <input
        id="eq-code"
        :value="form.code"
        type="text"
        maxlength="20"
        autocomplete="off"
        class="input num py-1.5"
        aria-describedby="eq-code-hint"
        @input="typeCode"
      />
      <span id="eq-code-hint" class="text-[0.6875rem] text-ink-3">{{
        value ? `${t('equipment.codeHint')} ${t('equipment.codeOld')}` : t('equipment.codeHint')
      }}</span>
    </div>
    <div class="grid gap-3 sm:grid-cols-2">
      <label class="flex flex-col gap-1.5">
        <span class="label">{{ t('components.from') }}</span>
        <input v-model="form.from" type="datetime-local" class="input num py-1.5" />
        <span class="text-xs text-ink-3">{{ t('equipment.fromHint') }}</span>
      </label>
      <label v-if="value && !value.cdp" class="flex flex-col gap-1.5">
        <span class="label">{{ t('components.to') }}</span>
        <input v-model="form.to" type="datetime-local" class="input num py-1.5" />
        <span class="text-xs text-ink-3">{{ t('components.toHint') }}</span>
      </label>
    </div>
    <p v-if="value?.cdp" class="text-xs text-ink-3">{{ t('equipment.isRead') }}</p>
    <label class="flex flex-col gap-1.5">
      <span class="label">{{ t('records.meta.notes') }}</span>
      <textarea v-model="form.notes" rows="2" maxlength="500" class="input" />
    </label>
    <p v-if="!value" class="text-xs text-ink-3">{{ t('equipment.afterSave') }}</p>
    <p v-if="issue && form.name.trim()" class="text-xs text-bad">{{ errorText(issue) }}</p>
    <div class="flex gap-2 border-t border-line pt-3">
      <button type="submit" class="btn-primary" :disabled="!!issue || busy">{{ t('records.save') }}</button>
      <button type="button" class="btn" @click="emit('cancel')">{{ t('flags.form.cancel') }}</button>
    </div>
    <div
      v-if="value && !value.cdp"
      class="flex flex-col items-start gap-1.5 border-t border-line pt-3"
      data-testid="equipment-delete"
    >
      <p class="text-xs text-ink-3">{{ t('equipment.deleteHint') }}</p>
      <DeleteRecord
        :label="t('equipment.delete')"
        :question="
          t(
            value.parts.length ? 'equipment.deleteAskParts' : 'equipment.deleteAsk',
            { name: value.name, n: value.parts.length },
            value.parts.length,
          )
        "
        :run="() => api.deleteEquipment(system, value!.code)"
        @deleted="emit('deleted')"
      />
    </div>
  </form>
</template>
