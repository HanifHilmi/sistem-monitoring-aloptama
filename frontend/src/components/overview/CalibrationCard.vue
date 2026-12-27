<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { api } from '@/api/client'
import type { SystemSummary } from '@/api/types'
import { useLoader } from '@/composables/useLoader'
import { usePolling } from '@/composables/usePolling'
import type { Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { laikCounts } from '@/utils/calibration'
import { int } from '@/utils/format'
import { addCounts, calibrationCounts, type CalibrationCounts } from '@/utils/overview'

// How many components of each system are laik operasi today (D:LAIK), every component by its calibration status
// (FR-REG-005), and the next date one falls due. Signed-in users only.
const props = defineProps<{ systems: SystemSummary[] }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const auth = useAuthStore()

const data = useLoader(async () => {
  const each = await Promise.all(
    props.systems.map(async (s) => {
      const assets = await api.assets(s.code)
      const laik = laikCounts(assets.components.flatMap((c) => c.calibration ?? []))
      return { code: s.code, name: s.name, laik, counts: calibrationCounts(assets) }
    }),
  )
  const none: CalibrationCounts = { overdue: 0, due_soon: 0, ok: 0, unknown: 0, next: null }
  return { ...each.map((x) => x.counts).reduce(addCounts, none), systems: each.filter((x) => x.laik.total) }
})
usePolling(() => data.load({ silent: !!data.data.value }), 3_600_000)

const tiles = computed(() => {
  const c = data.data.value
  if (!c) return []
  return [
    { key: 'overdue', n: c.overdue, tone: c.overdue ? 'text-bad' : '' },
    { key: 'due_soon', n: c.due_soon, tone: c.due_soon ? 'text-warn' : '' },
    { key: 'ok', n: c.ok, tone: c.ok ? 'text-ok' : '' },
    { key: 'unknown', n: c.unknown, tone: 'text-ink-3' },
  ]
})
const dateFmt = computed(
  () =>
    new Intl.DateTimeFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      timeZone: 'UTC',
    }),
)
</script>

<template>
  <section
    class="flex flex-col gap-2.5 rounded-lg border border-line bg-surface p-4"
    data-testid="card-calibration"
  >
    <h2 class="text-sm font-semibold">{{ t('calibration.title') }}</h2>
    <p v-if="data.error.value && !data.data.value" class="text-sm text-warn" role="alert">
      {{ t('common.error') }}
      <button type="button" class="icon-btn" @click="data.load()">{{ t('common.retry') }}</button>
    </p>
    <div v-else-if="!data.data.value" class="h-24 animate-pulse rounded bg-sunken" aria-busy="true" />
    <template v-else>
      <ul class="flex flex-col gap-1.5" :aria-label="t('calibration.laik.title')" data-testid="card-laik">
        <li v-for="s in data.data.value.systems" :key="s.code" class="flex flex-col gap-1 text-[0.8125rem]">
          <span class="flex justify-between gap-3">
            <span class="min-w-0 truncate text-ink-2">{{ s.name[lc] }}</span>
            <span class="num shrink-0"
              >{{ t('calibration.laik.title') }}
              <strong class="font-semibold"
                >{{ int(s.laik.laik, lc) }}/{{ int(s.laik.total, lc) }}</strong
              ></span
            >
          </span>
          <span v-if="s.laik.by.tidak_laik" class="text-xs text-bad"
            ><span aria-hidden="true">✕</span> {{ t('calibration.laik.state.tidak_laik') }}
            <strong class="num">{{ int(s.laik.by.tidak_laik, lc) }}</strong></span
          >
          <span class="h-1.5 overflow-hidden rounded-full bg-empty" aria-hidden="true">
            <span class="block h-full bg-ok" :style="{ width: `${(100 * s.laik.laik) / s.laik.total}%` }" />
          </span>
        </li>
      </ul>
      <div class="grid grid-cols-4 gap-1.5">
        <p v-for="x in tiles" :key="x.key" class="flex flex-col rounded-md bg-sunken px-2 py-1.5">
          <span class="num text-lg font-semibold" :class="x.tone">{{ int(x.n, lc) }}</span>
          <span class="text-[0.6875rem] leading-tight text-ink-3">{{
            t(`calibration.status.${x.key}`)
          }}</span>
        </p>
      </div>
      <p v-if="data.data.value.next" class="text-[0.8125rem] text-ink-2">
        {{
          t(
            'overview.calibrationCard.next',
            {
              date: dateFmt.format(new Date(`${data.data.value.next.date}T00:00:00Z`)),
              n: data.data.value.next.sensors,
              days: int(data.data.value.next.days, lc),
            },
            data.data.value.next.sensors,
          )
        }}
      </p>
      <p v-else class="text-[0.8125rem] text-ink-3">{{ t('overview.calibrationCard.none') }}</p>
      <RouterLink
        v-if="auth.isAdmin"
        to="/admin/calibration"
        class="tap mt-auto text-[0.8125rem] text-accent hover:underline"
        >{{ t('overview.calibrationCard.open') }} →</RouterLink
      >
    </template>
  </section>
</template>
