<script setup lang="ts">
import type { EChartsCoreOption } from 'echarts/core'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { Detection, SystemInfo } from '@/api/types'
import EChart from '@/components/EChart.vue'
import { useLoader } from '@/composables/useLoader'
import type { Locale } from '@/i18n'
import { value } from '@/utils/rules'
import { chartBase, token } from '@/utils/theme'
import type { ChartWindow } from '@/utils/time'

// A spatial suspect (FR-DQ-004): the same field at every site that reports it. The site that was away is drawn
// strong, the others quiet, with the rule's limit as a dashed line on the side it was crossed.
const props = defineProps<{ detection: Detection; info: SystemInfo; window: ChartWindow; name: string }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const themeTick = ref(0)
const bump = () => themeTick.value++
onMounted(() => window.addEventListener('simola-theme', bump))
onUnmounted(() => window.removeEventListener('simola-theme', bump))

const unit = computed(() => props.info.fields[props.detection.field]?.unit ?? null)
const sites = computed(() =>
  props.info.sites.filter((s) =>
    s.components.some(
      (c) => c.type === props.detection.component && c.fields.includes(props.detection.field),
    ),
  ),
)
interface Line {
  slug: string
  t: number[]
  v: (number | null)[]
}
const loader = useLoader<Line[]>(() =>
  Promise.all(
    sites.value.map(async (s) => {
      const { component, field } = props.detection
      const r = await api.series(props.info.code, s.slug, component, props.window.from, props.window.to)
      const series = r.fields.find((f) => f.code === field)?.series
      return { slug: s.slug, t: series?.t ?? [], v: series?.v ?? [] }
    }),
  ),
)
watch(
  () => props.detection.id,
  () => loader.load(),
  { immediate: true },
)

/** The middle value of the sites in each minute that three or more of them report. */
const middle = computed<[number, number][]>(() => {
  const at = new Map<number, number[]>()
  for (const l of loader.data.value ?? [])
    l.t.forEach((x, i) => {
      const v = l.v[i]
      if (v !== null && v !== undefined) at.set(x, [...(at.get(x) ?? []), v])
    })
  return [...at]
    .filter(([, v]) => v.length >= 3)
    .sort(([a], [b]) => a - b)
    .map(([x, v]) => {
      const s = v.sort((a, b) => a - b)
      const m = s.length >> 1
      return [x, s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2]
    })
})
const above = computed(() => (props.detection.evidence.diff ?? 0) > 0)
const limit = computed(() => props.detection.params.max_diff ?? 0)
const limitText = computed(() =>
  t(above.value ? 'detections.limitLineAbove' : 'detections.limitLine', {
    diff: value(limit.value, unit.value, lc.value),
  }),
)
/** How each site is drawn: the one away strong, the others by their order. */
const styles = computed(() => {
  const quiet = [
    { color: 'ink-2', dash: null },
    { color: 'ink-3', dash: [5, 3] },
    { color: 'ink-3', dash: [1, 3] },
  ] as const
  let i = 0
  return sites.value.map((s) => {
    const away = s.slug === props.detection.site
    const q = away ? null : quiet[Math.min(i++, quiet.length - 1)]!
    return {
      slug: s.slug,
      name: s.name[lc.value],
      away,
      color: q?.color ?? 'accent',
      dash: q?.dash ? [...q.dash] : null,
    }
  })
})
const option = computed<EChartsCoreOption>(() => {
  void themeTick.value
  const base = chartBase()
  const det = token('detect')
  const area = [
    {
      xAxis: Date.parse(props.detection.start),
      itemStyle: { color: `${det}14`, borderColor: det, borderWidth: 1, borderType: 'dashed' },
    },
    { xAxis: Date.parse(props.detection.end) },
  ]
  return {
    ...base,
    grid: { left: 52, right: 12, top: 18, bottom: 24 },
    tooltip: { ...base.tooltip, trigger: 'axis' },
    xAxis: {
      type: 'time',
      min: props.window.from.getTime(),
      max: props.window.to.getTime(),
      axisLabel: { ...base.axisLabel, hideOverlap: true },
      axisLine: base.axisLine,
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      scale: true,
      name: unit.value ?? '',
      nameTextStyle: { color: base.axisLabel.color, fontSize: 10 },
      axisLabel: base.axisLabel,
      splitLine: base.splitLine,
    },
    series: [
      ...styles.value.map((s) => {
        const line = loader.data.value?.find((l) => l.slug === s.slug)
        const color = token(s.color)
        return {
          type: 'line',
          name: s.name,
          showSymbol: false,
          connectNulls: false,
          z: s.away ? 5 : 3,
          lineStyle: { width: s.away ? 2.25 : 1.25, color, type: s.dash ?? 'solid' },
          itemStyle: { color },
          data: (line?.t ?? []).map((x, i) => [x, line!.v[i]]),
          ...(s.away ? { markArea: { silent: true, label: { show: false }, data: [area] } } : {}),
        }
      }),
      {
        type: 'line',
        name: limitText.value,
        showSymbol: false,
        z: 2,
        lineStyle: { width: 1, color: det, type: [2, 3] },
        itemStyle: { color: det },
        data: middle.value.map(([x, v]) => [
          x,
          Math.round((v + (above.value ? limit.value : -limit.value)) * 100) / 100,
        ]),
      },
    ],
  }
})
</script>

<template>
  <p v-if="loader.error.value" class="text-sm text-warn" role="alert">{{ t('common.error') }}</p>
  <div v-else-if="!loader.data.value" class="h-[258px] animate-pulse rounded-md bg-sunken" aria-busy="true" />
  <div v-else data-testid="site-compare">
    <ul class="mb-1 flex flex-wrap gap-x-4 gap-y-1 text-[0.6875rem] text-ink-2">
      <li
        v-for="s in styles"
        :key="s.slug"
        class="flex items-center gap-1.5"
        :class="s.away ? 'font-semibold text-ink' : ''"
      >
        <svg width="22" height="8" aria-hidden="true">
          <line
            x1="0"
            x2="22"
            y1="4"
            y2="4"
            :stroke="`var(--s-${s.color})`"
            :stroke-width="s.away ? 2.5 : 1.5"
            :stroke-dasharray="s.dash?.join(' ')"
          />
        </svg>
        {{ s.name }}
      </li>
      <li class="flex items-center gap-1.5 text-detect">
        <svg width="22" height="8" aria-hidden="true">
          <line
            x1="0"
            x2="22"
            y1="4"
            y2="4"
            stroke="var(--s-detect)"
            stroke-width="1.5"
            stroke-dasharray="2 3"
          />
        </svg>
        {{ limitText }}
      </li>
    </ul>
    <EChart :option="option" height="230px" :label="name" />
  </div>
</template>
