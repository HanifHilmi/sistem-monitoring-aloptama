<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { NetLine, NetworkResponse } from '@/api/types'
import Sparkline from '@/components/Sparkline.vue'
import type { Locale } from '@/i18n'
import { formatDuration } from '@/utils/flags'
import { LEVEL_BG, pct } from '@/utils/format'
import { dayLabel, dayTicks, ms, netLevel, share, span, ticks, usual, when } from '@/utils/network'
import TimeStrip from './TimeStrip.vue'

// A line's minutes in the period and how long it takes to answer: the same for the internet lines and the intranet.
const props = defineProps<{ line: NetLine; net: NetworkResponse; name: string }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const now = computed(() => Date.parse(props.net.as_of))
const from = computed(() => Date.parse(props.net.from))
const length = computed(() => Date.parse(props.net.to) - from.value)

const marks = computed(() =>
  props.line.runs.map((r) => ({
    left: ((Date.parse(r.from) - from.value) / length.value) * 100,
    width: ((Date.parse(r.to) - Date.parse(r.from)) / length.value) * 100,
    class: r.kind,
  })),
)
const boxes = computed(() =>
  props.line.days?.map((d) => (d.measured ? LEVEL_BG[netLevel(d.up, d.measured)] : 'off')),
)
const axis = computed(() =>
  props.line.days
    ? dayTicks(
        props.line.days.map((d) => d.day),
        now.value,
        lc.value,
      )
    : ticks(props.net.from, props.net.to, now.value, lc.value, t('network.now')),
)
const label = computed(() =>
  t('network.stripLabel', { name: props.name, period: t(`network.period.${props.net.period}`) }),
)

function read(at: number): string {
  const days = props.line.days
  if (days) {
    const d = days[Math.floor(at * days.length)]!
    const day = dayLabel(`${d.day}T00:00:00Z`, now.value, lc.value)
    if (!d.measured) return `${day} · ${t('network.legend.off')}`
    const lost = d.measured - d.up
    const down = lost ? t('network.downFor', { time: formatDuration(lost, t) }) : t('network.legend.full')
    return `${day} · ${pct(share(d.up, d.measured), lc.value)}% · ${down}`
  }
  const time = from.value + at * length.value
  // a short interruption is drawn a little wider than it is: a place near it counts too
  const near = length.value * 0.004
  const r = props.line.runs.find((x) => time >= Date.parse(x.from) - near && time < Date.parse(x.to) + near)
  if (!r) return `${when(time, now.value, lc.value)} · ${t('network.legend.up')}`
  const minutes = Math.round((Date.parse(r.to) - Date.parse(r.from)) / 60_000)
  const what =
    r.kind === 'off' ? t('network.legend.off') : `${t('network.legend.down')}, ${t(`network.at.${r.cause}`)}`
  return `${span(r.from, r.to, now.value, lc.value, '')} (${formatDuration(minutes, t)}) · ${what}`
}
const most = computed(() => Math.max(1, ...props.line.delays.map((d) => d ?? 0)))
</script>

<template>
  <TimeStrip :label="label" :axis="axis" :marks="marks" :boxes="boxes" :empty="!line.measured" :read="read" />
  <div v-if="line.measured" class="flex items-center gap-3 text-xs text-ink-2">
    <span class="w-20 shrink-0 whitespace-nowrap">{{ t('network.delay') }}</span>
    <Sparkline
      :values="line.delays"
      :width="300"
      :height="24"
      :min="0"
      :max="most"
      class="min-w-0 shrink text-ink-3"
    />
    <span class="num ml-auto text-right whitespace-nowrap">
      <b class="text-ink">{{ line.delay_ms === null ? '—' : `${ms(line.delay_ms, lc)} ms` }}</b>
      <span v-if="line.usual_ms" class="block text-[0.6875rem] text-ink-3">{{
        t('network.usually', { range: usual(line.usual_ms, lc) })
      }}</span>
    </span>
  </div>
</template>
