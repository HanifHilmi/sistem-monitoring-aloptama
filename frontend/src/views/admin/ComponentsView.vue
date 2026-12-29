<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api } from '@/api/client'
import {
  CALIBRATION_STATUSES,
  type Assets,
  type CalibrationStatus,
  type ComponentRow,
  type Equipment,
} from '@/api/types'
import { partsSummary, sortParts, usualParts } from '@/utils/parts'
import CalibrationChip from '@/components/records/CalibrationChip.vue'
import EquipmentList from '@/components/records/EquipmentList.vue'
import PlaceForm from '@/components/records/PlaceForm.vue'
import SidePanel from '@/components/SidePanel.vue'
import { useLoader } from '@/composables/useLoader'
import { useServiceText } from '@/composables/useServiceText'
import type { Locale } from '@/i18n'
import { useAdminSystem } from '@/stores/admin'
import { componentPath } from '@/utils/paths'

// Registry and records (FR-REG-004/005/006): the station, each site and each sensor with its record, calibration
// status and in-service period. The list can be filtered by calibration status (FR-REG-005.1). Beside the sensors, the
// station's supporting equipment, which is in no count (FR-REG-008). Each opens its own page.
const { t, locale } = useI18n()
const systemCode = useAdminSystem()
const lc = computed(() => locale.value as Locale)
const route = useRoute()
const loader = useLoader<ComponentRow[]>(() => api.components(systemCode))
const assets = useLoader<Assets>(() => api.assets(systemCode))
const equipment = useLoader<Equipment[]>(() => api.equipment(systemCode))
void loader.load()
void assets.load()
void equipment.load()
function reload() {
  void loader.load({ silent: true })
  void assets.load({ silent: true })
}

// which list: in the address, so Back from an item returns to it
const router = useRouter()
const list = computed(() => (route.query.list === 'equipment' ? 'equipment' : 'sensors'))
const show = (which: 'sensors' | 'equipment') =>
  router.replace({ query: { ...route.query, list: which === 'equipment' ? which : undefined } })

const filter = ref<CalibrationStatus | ''>(
  CALIBRATION_STATUSES.includes(route.query.calibration as CalibrationStatus)
    ? (route.query.calibration as CalibrationStatus)
    : '',
)
const counts = computed(() => {
  const out = Object.fromEntries(CALIBRATION_STATUSES.map((s) => [s, 0])) as Record<CalibrationStatus, number>
  for (const c of loader.data.value ?? []) out[c.calibration.status]++
  return out
})
const sites = computed(() => {
  const by = new Map<string, { site: string; name: ComponentRow['site_name']; rows: ComponentRow[] }>()
  for (const c of loader.data.value ?? []) {
    if (filter.value && c.calibration.status !== filter.value) continue
    const g = by.get(c.site) ?? { site: c.site, name: c.site_name, rows: [] }
    g.rows.push(c)
    by.set(c.site, g)
  }
  return [...by.values()]
})
const siteMeta = (slug: string) => assets.data.value?.sites.find((s) => s.slug === slug)?.meta
const coords = (lat: number | null | undefined, lon: number | null | undefined) =>
  lat !== null && lat !== undefined && lon !== null && lon !== undefined
    ? `${lat.toFixed(4)}, ${lon.toFixed(4)}`
    : null
const serviceText = useServiceText()
// R3.7: the main part's model and serial number, and how many more parts the sensor has
const summary = (c: ComponentRow) => partsSummary(sortParts(c.parts, usualParts(c.type)))

// ---- panels -----------------------------------------------------------------------------------------
const place = ref<{ kind: 'station' } | { kind: 'site'; slug: string } | null>(null)
const placeTitle = computed(() => {
  const p = place.value
  if (!p) return ''
  if (p.kind === 'station') return t('records.station.title')
  return loader.data.value?.find((c) => c.site === p.slug)?.site_name[lc.value] ?? p.slug
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <header class="max-w-2xl">
      <h2 class="text-base font-semibold">{{ t('records.title') }}</h2>
      <p class="text-sm text-ink-2">{{ t('records.subtitle') }}</p>
    </header>

    <!-- station -->
    <section
      v-if="assets.data.value"
      class="flex flex-wrap items-start gap-x-6 gap-y-2 rounded-lg border border-line bg-surface px-4 py-3"
      :aria-label="t('records.station.title')"
      data-testid="station"
    >
      <!-- the name takes at least 14rem: on phones the details wrap below it instead of squeezing it -->
      <div class="min-w-0 flex-[1_1_14rem]">
        <p class="eyebrow">{{ t('records.station.title') }}</p>
        <p class="text-sm font-semibold">
          {{ assets.data.value.station.name[lc] }}
          <span class="num font-normal text-ink-3">· {{ assets.data.value.station.icao }}</span>
        </p>
        <p class="text-xs text-ink-2">{{ assets.data.value.station.airport_name }}</p>
      </div>
      <dl class="num grid grid-cols-[auto_auto] gap-x-3 gap-y-0.5 text-xs">
        <dt class="text-ink-3">{{ t('records.place.coords') }}</dt>
        <dd>{{ coords(assets.data.value.station.lat, assets.data.value.station.lon) ?? '—' }}</dd>
        <dt class="text-ink-3">{{ t('records.place.elevation_m') }}</dt>
        <dd>{{ assets.data.value.station.elevation_m ?? '—' }}</dd>
        <dt class="text-ink-3">{{ t('records.station.wmo_number') }}</dt>
        <dd>{{ assets.data.value.station.wmo_number ?? '—' }}</dd>
        <dt class="text-ink-3">{{ t('records.place.procurement_year') }}</dt>
        <dd>{{ assets.data.value.station.procurement_year ?? '—' }}</dd>
      </dl>
      <button type="button" class="btn py-1 text-xs" @click="place = { kind: 'station' }">
        {{ t('flags.edit') }}
      </button>
    </section>

    <div class="seg self-start" role="group" :aria-label="t('equipment.lists')">
      <button type="button" :aria-pressed="list === 'sensors'" @click="show('sensors')">
        {{ t('equipment.sensors') }}
        <span class="num text-ink-3">{{ loader.data.value?.length ?? '' }}</span>
      </button>
      <button type="button" :aria-pressed="list === 'equipment'" @click="show('equipment')">
        {{ t('equipment.title') }}
        <span class="num text-ink-3">{{ equipment.data.value?.length ?? '' }}</span>
      </button>
    </div>

    <template v-if="list === 'equipment'">
      <p v-if="equipment.error.value && !equipment.data.value" class="text-sm text-warn" role="alert">
        {{ t('common.error') }}
        <button type="button" class="icon-btn" @click="equipment.load()">{{ t('common.retry') }}</button>
      </p>
      <EquipmentList
        v-else
        :system="systemCode"
        :system-name="assets.data.value?.station.name[lc] ?? systemCode"
        :items="equipment.data.value"
      />
    </template>

    <div v-if="list === 'sensors'" class="flex flex-wrap items-center gap-2">
      <span class="label">{{ t('calibration.filter') }}</span>
      <div class="seg" role="group" :aria-label="t('calibration.filter')">
        <button type="button" :aria-pressed="filter === ''" @click="filter = ''">
          {{ t('calibration.all') }}
        </button>
        <button
          v-for="s in CALIBRATION_STATUSES"
          :key="s"
          type="button"
          :aria-pressed="filter === s"
          @click="filter = s"
        >
          {{ t(`calibration.status.${s}`) }} <span class="num text-ink-3">{{ counts[s] }}</span>
        </button>
      </div>
    </div>

    <template v-if="list === 'sensors'">
      <p v-if="loader.error.value" class="text-sm text-warn" role="alert">{{ t('common.error') }}</p>
      <div v-else-if="!loader.data.value" class="h-60 animate-pulse rounded-lg bg-sunken" aria-busy="true" />
      <p
        v-else-if="!sites.length"
        class="rounded-lg border border-dashed border-line px-4 py-8 text-center text-sm text-ink-3"
      >
        {{ t('calibration.noneWithStatus') }}
      </p>
      <section
        v-for="g in sites"
        v-else
        :key="g.site"
        class="overflow-hidden rounded-lg border border-line bg-surface"
        :aria-label="g.name[lc]"
      >
        <header
          class="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line bg-sunken/60 px-4 py-2"
        >
          <h3 class="text-sm font-semibold">{{ g.name[lc] }}</h3>
          <span v-if="siteMeta(g.site)" class="num text-xs text-ink-3">
            {{ coords(siteMeta(g.site)!.lat, siteMeta(g.site)!.lon) ?? '' }}
            <template v-if="siteMeta(g.site)!.elevation_m !== null">
              · {{ t('records.place.elevationShort', { m: siteMeta(g.site)!.elevation_m }) }}</template
            >
          </span>
          <button
            type="button"
            class="tap ml-auto text-xs text-accent hover:underline max-sm:px-2"
            @click="place = { kind: 'site', slug: g.site }"
          >
            {{ t('flags.edit') }}
          </button>
        </header>
        <ul>
          <li
            v-for="c in g.rows"
            :key="c.id"
            class="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-line px-4 py-2.5 last:border-0"
            data-testid="component-row"
          >
            <span class="min-w-0 flex-1 text-sm">
              {{ c.name[lc] }} <span class="text-xs text-ink-3">· {{ c.type }}</span>
              <span class="num block text-xs text-ink-2">
                {{ summary(c).model || '—' }}
                <template v-if="summary(c).serial">
                  · {{ t('records.sn', { sn: summary(c).serial }) }}</template
                >
                <template v-if="summary(c).more">
                  · {{ t('parts.more', { n: summary(c).more }, summary(c).more) }}</template
                >
              </span>
              <span v-if="serviceText(c).text" class="block text-xs" :class="serviceText(c).tone">{{
                serviceText(c).text
              }}</span>
            </span>
            <CalibrationChip :calibration="c.calibration" />
            <RouterLink :to="componentPath(systemCode, c.site, c.type)" class="btn py-1 text-xs">{{
              t('records.open')
            }}</RouterLink>
          </li>
        </ul>
      </section>
    </template>

    <SidePanel :open="place !== null" :title="placeTitle" @close="place = null">
      <PlaceForm
        v-if="place?.kind === 'station' && assets.data.value"
        kind="station"
        :system="systemCode"
        :value="assets.data.value.station"
        @done="((place = null), reload())"
        @cancel="place = null"
      />
      <PlaceForm
        v-else-if="place?.kind === 'site' && siteMeta(place.slug)"
        :key="place.slug"
        kind="site"
        :system="systemCode"
        :slug="place.slug"
        :value="siteMeta(place.slug)!"
        @done="((place = null), reload())"
        @cancel="place = null"
      />
    </SidePanel>
  </div>
</template>
