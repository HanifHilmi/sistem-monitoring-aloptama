<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import { LAIK_STATES, type ComponentRow } from '@/api/types'
import CalibrationBatch from '@/components/records/CalibrationBatch.vue'
import CalibrationTile from '@/components/records/CalibrationTile.vue'
import CertificateResults from '@/components/records/CertificateResults.vue'
import ComponentPanel from '@/components/records/ComponentPanel.vue'
import SidePanel from '@/components/SidePanel.vue'
import { useLoader } from '@/composables/useLoader'
import type { Locale } from '@/i18n'
import { useAdminSystem } from '@/stores/admin'
import { laikCounts } from '@/utils/calibration'
import { int } from '@/utils/format'

// Calibration (FR-REG-005, J5, D:LAIK; approved from mockups on 2026-12-23): how many components are laik operasi
// today, and every component of each site with its latest calibration. A component opens its history; one calibration
// of several components and the results of many certificates are entered at once.
const { t, locale } = useI18n()
const systemCode = useAdminSystem()
const lc = computed(() => locale.value as Locale)
const loader = useLoader<ComponentRow[]>(() => api.components(systemCode))
void loader.load()
const today = new Date().toISOString().slice(0, 10)

const rows = computed(() => loader.data.value ?? [])
const count = computed(() => laikCounts(rows.value.map((c) => c.calibration)))
const pending = computed(() => rows.value.filter((c) => c.calibration.pending).length)
const sites = computed(() => {
  const out = new Map<string, ComponentRow[]>()
  for (const c of rows.value) out.set(c.site, [...(out.get(c.site) ?? []), c])
  return [...out.values()].map((list) => ({
    slug: list[0]!.site,
    name: list[0]!.site_name,
    list,
    count: laikCounts(list.map((c) => c.calibration)),
  }))
})
const BAR = {
  laik: 'bg-ok',
  process: 'laik-process',
  tidak_laik: 'bg-bad',
  overdue: 'laik-overdue',
  replaced: 'border border-dashed border-warn bg-warn/15',
  none: 'border border-line-strong bg-empty',
}
const bar = computed(() => LAIK_STATES.flatMap((s) => Array.from({ length: count.value.by[s] }, () => s)))

type Panel = { kind: 'component'; id: number } | { kind: 'results' } | { kind: 'record' }
const panel = ref<Panel | null>(null)
const openRow = computed(() => {
  const p = panel.value
  return p?.kind === 'component' ? (rows.value.find((c) => c.id === p.id) ?? null) : null
})
const title = computed(() => {
  if (panel.value?.kind === 'results') return t('calibration.results.title')
  if (panel.value?.kind === 'record') return t('calibration.record')
  return openRow.value?.name[lc.value] ?? ''
})
const subtitle = computed(() => {
  if (panel.value?.kind === 'record') return t('calibration.batch.subtitle')
  return openRow.value ? `${openRow.value.site_name[lc.value]} · ${openRow.value.type}` : undefined
})
async function saved() {
  panel.value = null
  await loader.load({ silent: true })
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <header class="max-w-2xl">
      <h2 class="text-base font-semibold">{{ t('calibration.title') }}</h2>
      <p class="text-sm text-ink-2">{{ t('calibration.subtitle') }}</p>
    </header>

    <p v-if="loader.error.value && !loader.data.value" class="text-sm text-warn" role="alert">
      {{ t('common.error') }}
      <button type="button" class="icon-btn" @click="loader.load()">{{ t('common.retry') }}</button>
    </p>
    <div v-else-if="!loader.data.value" class="h-60 animate-pulse rounded-lg bg-sunken" aria-busy="true" />
    <template v-else>
      <section
        class="flex flex-wrap items-center gap-x-7 gap-y-4 rounded-lg border border-line bg-surface p-4"
        :aria-label="t('calibration.laik.title')"
      >
        <p class="flex flex-col gap-1">
          <span class="text-xs text-ink-2">{{ t('calibration.laik.today') }}</span>
          <span class="num text-4xl leading-none font-semibold" data-testid="laik-count"
            >{{ int(count.laik, lc)
            }}<span class="text-[1.375rem] text-ink-3">/{{ int(count.total, lc) }}</span></span
          >
        </p>
        <div class="flex min-w-0 flex-[1_1_20rem] flex-col gap-2">
          <div class="flex h-5.5 gap-[3px]" aria-hidden="true">
            <span v-for="(s, i) in bar" :key="i" class="min-w-0 flex-1 rounded-sm" :class="BAR[s]" />
          </div>
          <ul class="flex flex-wrap gap-x-4 gap-y-1 text-[0.6875rem] text-ink-2" data-testid="laik-legend">
            <li v-for="s in LAIK_STATES" :key="s" class="flex items-center gap-1.5">
              <span class="h-2.5 w-3.5 rounded-sm" :class="BAR[s]" aria-hidden="true" />
              {{ t(`calibration.laik.state.${s}`) }}
              <strong class="num font-semibold text-ink">{{ int(count.by[s], lc) }}</strong>
            </li>
          </ul>
        </div>
        <div class="flex gap-2 max-sm:w-full max-sm:flex-wrap max-sm:*:flex-1">
          <button
            v-if="pending"
            type="button"
            class="btn whitespace-nowrap"
            @click="panel = { kind: 'results' }"
          >
            {{ t('calibration.results.title') }} · <span class="num">{{ int(pending, lc) }}</span>
          </button>
          <button type="button" class="btn-primary whitespace-nowrap" @click="panel = { kind: 'record' }">
            {{ t('calibration.record') }}
          </button>
        </div>
      </section>

      <div class="grid items-start gap-3.5" :class="sites.length > 1 ? 'xl:grid-cols-3' : ''">
        <section
          v-for="s in sites"
          :key="s.slug"
          class="flex flex-col gap-2.5 rounded-lg border border-line bg-surface p-3.5"
          :aria-label="s.name[lc]"
        >
          <header class="flex items-baseline justify-between gap-3">
            <h3 class="text-sm font-semibold">{{ s.name[lc] }}</h3>
            <span class="num text-sm text-ink-2" :title="t('calibration.laik.title')"
              >{{ int(s.count.laik, lc) }}/{{ int(s.count.total, lc) }}</span
            >
          </header>
          <div
            class="grid gap-1.5"
            :class="sites.length > 1 ? 'md:max-xl:grid-cols-2' : 'md:grid-cols-2 xl:grid-cols-3'"
          >
            <CalibrationTile
              v-for="c in s.list"
              :key="c.id"
              :component="c"
              :today="today"
              @click="panel = { kind: 'component', id: c.id }"
            />
          </div>
        </section>
      </div>
      <p class="max-w-3xl text-xs text-ink-3">
        {{ t('calibration.laik.rule') }} {{ t('calibration.laik.trackNote') }}
      </p>
    </template>

    <SidePanel
      :open="panel !== null && (panel.kind !== 'component' || openRow !== null)"
      :title="title"
      :subtitle="subtitle"
      @close="panel = null"
    >
      <ComponentPanel
        v-if="openRow"
        :key="openRow.id"
        :component="openRow"
        tab="calibration"
        @changed="loader.load({ silent: true })"
      />
      <CertificateResults
        v-else-if="panel?.kind === 'results'"
        :rows="rows"
        :today="today"
        @saved="saved"
        @cancel="panel = null"
      />
      <CalibrationBatch
        v-else-if="panel?.kind === 'record'"
        :rows="rows"
        :today="today"
        @saved="saved"
        @cancel="panel = null"
      />
    </SidePanel>
  </div>
</template>

<style scoped>
/* counts, but its certificate is not there yet: the same green, hatched */
.laik-process {
  background: repeating-linear-gradient(
    -45deg,
    var(--s-ok) 0 3px,
    color-mix(in srgb, var(--s-ok) 35%, transparent) 3px 7px
  );
}
.laik-overdue {
  background: repeating-linear-gradient(
    45deg,
    var(--s-bad) 0 3px,
    color-mix(in srgb, var(--s-bad) 35%, transparent) 3px 7px
  );
}
</style>
