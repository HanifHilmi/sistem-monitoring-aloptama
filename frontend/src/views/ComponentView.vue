<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRoute } from 'vue-router'
import { api } from '@/api/client'
import type { ComponentRecord, PartDraft } from '@/api/types'
import CalibrationChip from '@/components/records/CalibrationChip.vue'
import CalibrationSection from '@/components/records/CalibrationSection.vue'
import PartHistory from '@/components/records/PartHistory.vue'
import PartsSection from '@/components/records/PartsSection.vue'
import RecordFacts from '@/components/records/RecordFacts.vue'
import RecordPage from '@/components/records/RecordPage.vue'
import SensorForm from '@/components/records/SensorForm.vue'
import SidePanel from '@/components/SidePanel.vue'
import { useLoader } from '@/composables/useLoader'
import { useServiceText } from '@/composables/useServiceText'
import type { Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { useDisplayStore } from '@/stores/display'
import { mainPart, usualParts } from '@/utils/parts'
import { adminPath, boardPath, sitePath } from '@/utils/paths'

// One sensor (FR-REG-008), for signed-in users: its parts and their history, its calibrations and its record. An Admin
// changes them here; a Viewer reads. Other applications link to this address.
const props = defineProps<{ code: string; slug: string; type: string }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const auth = useAuthStore()
const route = useRoute()
const serviceText = useServiceText()
const loader = useLoader<ComponentRecord>(() => api.componentRecord(props.code, props.slug, props.type))
const c = computed(() => loader.data.value?.component ?? null)

const info = ref<Awaited<ReturnType<ReturnType<typeof useDisplayStore>['system']>> | null>(null)
const editing = ref(false)
watch(
  () => [props.code, props.slug, props.type],
  async () => {
    editing.value = false
    loader.data.value = null
    void useDisplayStore()
      .system(props.code)
      .then((s) => (info.value = s))
      .catch(() => (info.value = null)) // the page works without it
    await loader.load()
    if (route.hash !== '#calibration') return
    await nextTick()
    document.getElementById('calibration')?.scrollIntoView()
  },
  { immediate: true },
)
const usual = computed(() => {
  const site = info.value?.sites.find((s) => s.slug === props.slug)
  return usualParts(props.type, site?.components.find((x) => x.type === props.type)?.fields ?? [])
})
const reload = () => loader.load({ silent: true })
const addPart = (draft: PartDraft) => api.addPart(c.value!.id, draft)

// An Admin goes back to the list the page was opened from, everyone else to the sensor's site.
const back = computed(() => {
  const from = String(window.history.state?.back ?? '')
  if (auth.isAdmin && from.startsWith('/admin/calibration'))
    return { to: adminPath(props.code, 'calibration'), label: t('calibration.title') }
  if (auth.isAdmin && from.startsWith('/admin/components'))
    return { to: adminPath(props.code, 'components'), label: t('records.title') }
  return { to: sitePath(props.code, props.slug), label: c.value?.site_name[lc.value] ?? props.slug }
})
const calibration = computed(() => {
  const cal = c.value?.calibration
  if (!cal) return []
  return [
    { label: t('records.meta.last_calibration'), value: cal.last ?? '—' },
    { label: t('records.meta.next_due'), value: cal.next_due ?? '—' },
    {
      label: t('records.meta.result'),
      value: cal.result
        ? t(`calibration.result.${cal.result}`)
        : cal.pending
          ? t('calibration.pendingShort')
          : '—',
    },
  ]
})
const details = computed(() => {
  if (!c.value) return []
  return [
    { label: t('records.meta.sensor_type'), value: c.value.meta.sensor_type ?? '—' },
    { label: t('records.meta.installed_on'), value: c.value.meta.installed_on ?? '—' },
    { label: t('components.period'), value: serviceText(c.value).text || t('components.always') },
    { label: t('records.meta.notes'), value: c.value.meta.notes ?? '—' },
  ]
})
</script>

<template>
  <div v-if="loader.error.value === 'component_not_found'" class="flex flex-col items-start gap-3">
    <p class="text-sm text-ink-2" role="alert">{{ t('records.error.component_not_found') }}</p>
    <RouterLink :to="boardPath(code)" class="btn">{{ info?.name[lc] ?? code }}</RouterLink>
  </div>
  <p v-else-if="loader.error.value && !loader.data.value" class="text-sm text-warn" role="alert">
    {{ t('common.error') }}
    <button type="button" class="icon-btn" @click="loader.load()">{{ t('common.retry') }}</button>
  </p>
  <div v-else-if="!c" class="h-60 animate-pulse rounded-lg bg-sunken" aria-busy="true" />
  <RecordPage
    v-else
    :title="c.name[lc]"
    :subtitle="[c.type, c.site_name[lc], info?.name[lc] ?? code].join(' · ')"
    :back="back"
  >
    <template #status><CalibrationChip :calibration="c.calibration" /></template>
    <PartsSection
      :parts="loader.data.value!.parts"
      :usual="usual"
      :sensor="mainPart(type)"
      :editable="auth.isAdmin"
      :add="addPart"
      complete
      @changed="reload"
    />
    <PartHistory :parts="loader.data.value!.parts" :usual="usual" />
    <CalibrationSection
      id="calibration"
      class="scroll-mt-20"
      :component="c"
      :history="loader.data.value!.calibrations"
      :editable="auth.isAdmin"
      @changed="reload"
    />
    <template #aside>
      <RecordFacts :title="t('calibration.latest')" :facts="calibration" />
      <RecordFacts
        :title="t('records.details')"
        :facts="details"
        :editable="auth.isAdmin"
        @edit="editing = true"
      />
    </template>
    <SidePanel
      :open="editing"
      :title="c.name[lc]"
      :subtitle="`${c.site_name[lc]} · ${c.type}`"
      @close="editing = false"
    >
      <SensorForm :component="c" @changed="reload" />
    </SidePanel>
  </RecordPage>
</template>
