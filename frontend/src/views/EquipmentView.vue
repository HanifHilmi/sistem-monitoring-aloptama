<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRouter } from 'vue-router'
import { api } from '@/api/client'
import { SERVER_PLACE, type Equipment, type Part, type PartDraft } from '@/api/types'
import EquipmentForm from '@/components/records/EquipmentForm.vue'
import PartHistory from '@/components/records/PartHistory.vue'
import PartsSection from '@/components/records/PartsSection.vue'
import RecordFacts from '@/components/records/RecordFacts.vue'
import RecordPage from '@/components/records/RecordPage.vue'
import SidePanel from '@/components/SidePanel.vue'
import { useLoader } from '@/composables/useLoader'
import { useServiceText } from '@/composables/useServiceText'
import type { Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { useDisplayStore } from '@/stores/display'
import { equipmentParts } from '@/utils/parts'
import { adminPath, boardPath, equipmentPath } from '@/utils/paths'

// One piece of supporting equipment (FR-REG-008), for signed-in users. It is in no count. An Admin changes it here; a
// Viewer reads. Other applications link to this address, so it doesn't name the place, which can change; with an earlier
// code it goes on to the present one.
const props = defineProps<{ code: string; item: string }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const auth = useAuthStore()
const router = useRouter()
const serviceText = useServiceText()
const loader = useLoader<Equipment>(() => api.equipmentItem(props.code, props.item))
const e = computed(() => loader.data.value)
const system = ref<string | null>(null)
const editing = ref(false)
watch(
  () => [props.code, props.item],
  () => {
    editing.value = false
    loader.data.value = null
    void loader.load()
    void useDisplayStore()
      .system(props.code)
      .then((s) => (system.value = s.name[lc.value]))
      .catch(() => (system.value = null))
  },
  { immediate: true },
)
watch(e, (now) => {
  if (now && now.code !== props.item) void router.replace(equipmentPath(props.code, now.code))
})
const usual = computed(() => (e.value ? equipmentParts(e.value) : []))
const reload = () => loader.load({ silent: true })
const addPart = (draft: PartDraft) => api.addEquipmentPart(props.code, props.item, draft)
function saved(now: Equipment) {
  editing.value = false
  loader.data.value = now
}
const removePart = (part: Part) => api.deletePart(part.id)

const place = computed(() =>
  e.value ? (e.value.place === SERVER_PLACE ? t('equipment.server') : e.value.place_name) : '',
)
const back = computed(() =>
  auth.isAdmin
    ? { to: adminPath(props.code, 'components', { list: 'equipment' }), label: t('records.title') }
    : { to: boardPath(props.code), label: system.value ?? props.code },
)
const period = computed(() => (e.value ? serviceText(e.value).text || t('components.always') : ''))
const details = computed(() =>
  e.value
    ? [
        { label: t('equipment.name'), value: e.value.name },
        { label: t('equipment.place'), value: place.value },
        { label: t('components.period'), value: period.value },
        { label: t('records.meta.notes'), value: e.value.notes ?? '—' },
      ]
    : [],
)
</script>

<template>
  <div v-if="loader.error.value === 'equipment_not_found'" class="flex flex-col items-start gap-3">
    <p class="text-sm text-ink-2" role="alert">{{ t('records.error.equipment_not_found') }}</p>
    <RouterLink :to="back.to" class="btn">{{ back.label }}</RouterLink>
  </div>
  <p v-else-if="loader.error.value && !e" class="text-sm text-warn" role="alert">
    {{ t('common.error') }}
    <button type="button" class="icon-btn" @click="loader.load()">{{ t('common.retry') }}</button>
  </p>
  <div v-else-if="!e" class="h-60 animate-pulse rounded-lg bg-sunken" aria-busy="true" />
  <RecordPage v-else :title="e.name" :subtitle="[e.code, place, system ?? code].join(' · ')" :back="back">
    <template #status>
      <span class="inline-flex items-center gap-1.5 text-xs text-ink-2" data-testid="equipment-service">
        <span
          class="h-2 w-2 rounded-full"
          :class="e.in_service ? 'bg-ok' : 'border border-line-strong'"
          aria-hidden="true"
        />{{ e.in_service ? t('components.always') : t('equipment.notInService') }}
      </span>
    </template>
    <PartsSection
      :parts="e.parts"
      :usual="usual"
      :editable="auth.isAdmin"
      :add="addPart"
      :remove="removePart"
      @changed="reload"
    />
    <PartHistory
      :parts="e.parts"
      :usual="usual"
      :remove="auth.isAdmin ? removePart : undefined"
      @changed="reload"
    />
    <template #aside>
      <RecordFacts
        :title="t('equipment.details')"
        :facts="details"
        :editable="auth.isAdmin"
        @edit="editing = true"
      />
      <section class="rounded-lg border border-line bg-surface px-3.5 py-3">
        <h2 class="eyebrow">{{ t('equipment.code') }}</h2>
        <p class="num mt-1.5 text-sm font-semibold">{{ e.code }}</p>
        <p class="mt-1 text-xs text-ink-3">{{ t('equipment.codeNote') }}</p>
      </section>
      <p class="px-1 text-xs text-ink-3">{{ t('equipment.notCounted') }}</p>
    </template>
    <SidePanel
      :open="editing"
      :title="t('equipment.edit', { name: e.name })"
      :subtitle="e.code"
      @close="editing = false"
    >
      <EquipmentForm
        :key="e.code"
        :system="code"
        :value="e"
        @done="saved"
        @deleted="router.replace(back.to)"
        @cancel="editing = false"
      />
    </SidePanel>
  </RecordPage>
</template>
