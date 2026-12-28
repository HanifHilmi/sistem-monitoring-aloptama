<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { NetAftn, NetworkResponse } from '@/api/types'
import type { Locale } from '@/i18n'
import { int, LEVEL_BG } from '@/utils/format'
import { dayLabel, dayTicks, netLevel, slotLevel, ticks, when } from '@/utils/network'
import TimeStrip from './TimeStrip.vue'

// AFTN as the AWOS's files tell it (FR-RPT-005): the messages decide, the AWOS alarm is only named.
const props = defineProps<{ aftn: NetAftn; net: NetworkResponse }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const now = computed(() => Date.parse(props.net.as_of))
const total = computed(() => props.aftn.sent + props.aftn.not_sent + props.aftn.unknown)
const month = computed(() => props.net.period === '30d')

const slotTime = (i: number) => Date.parse(props.net.from) + i * props.aftn.slot_minutes * 60_000
const boxes = computed(() =>
  props.aftn.slots.map((s) =>
    s.sent + s.not_sent
      ? LEVEL_BG[(month.value ? netLevel : slotLevel)(s.sent, s.sent + s.not_sent)]
      : s.unknown
        ? 'off'
        : 'bg-empty',
  ),
)
const axis = computed(() =>
  month.value
    ? dayTicks(
        props.aftn.slots.map((_, i) => new Date(slotTime(i)).toISOString().slice(0, 10)),
        now.value,
        lc.value,
      )
    : ticks(props.net.from, props.net.to, now.value, lc.value, t('network.now')),
)
function read(at: number): string {
  const i = Math.floor(at * props.aftn.slots.length)
  const s = props.aftn.slots[i]!
  const time = month.value
    ? dayLabel(slotTime(i), now.value, lc.value)
    : when(slotTime(i), now.value, lc.value)
  const n = s.sent + s.not_sent + s.unknown
  return `${time} · ${n ? t('network.aftn.slot', { sent: s.sent, n }) : t('network.aftn.noReports')}`
}
const missed = computed(() => {
  const n = props.aftn.not_sent
  if (!n) return t('network.aftn.allSent')
  const times = props.aftn.missed.map((m) =>
    month.value ? dayLabel(m.at, now.value, lc.value) : when(m.at, now.value, lc.value),
  )
  const list = [...new Set(times)].join(', ')
  return t(n > props.aftn.missed.length ? 'network.aftn.missedLast' : 'network.aftn.missed', { n, list }, n)
})
const STATE = { sending: 'text-ok', stopped: 'text-bad', unknown: 'text-ink-2' }
const MARK = { sending: '✓', stopped: '✕', unknown: '○' }
const state = computed(() => {
  const a = props.aftn
  if (a.state === 'stopped') return t('network.since', { time: when(a.since!, now.value, lc.value) })
  return a.last ? t('network.aftn.last', { time: when(a.last, now.value, lc.value) }) : ''
})
</script>

<template>
  <div class="flex items-start justify-between gap-3">
    <div class="min-w-0">
      <h2 class="text-sm font-semibold">
        {{ t('network.aftn.title') }}
        <span class="font-normal text-ink-2">· {{ t('network.aftn.from') }}</span>
      </h2>
      <p class="text-xs" :class="STATE[aftn.state]" :data-state="aftn.state">
        <span aria-hidden="true">{{ MARK[aftn.state] }}</span> {{ t(`network.aftn.state.${aftn.state}`) }}
        <span class="text-ink-3">{{ state }}</span>
      </p>
    </div>
    <p v-if="total" class="shrink-0 text-right">
      <span class="num text-2xl font-semibold"
        >{{ int(aftn.sent, lc) }}<span class="text-sm text-ink-2">/{{ int(total, lc) }}</span></span
      >
      <span class="block text-[0.6875rem] text-ink-3">{{ t('network.aftn.reportsSent') }}</span>
    </p>
  </div>
  <TimeStrip
    :label="t('network.aftn.stripLabel', { period: t(`network.period.${net.period}`) })"
    :axis="axis"
    :boxes="boxes"
    :read="read"
  />
  <p class="text-xs text-ink-2">
    {{ t(`network.aftn.box.${net.period}`) }} <span class="text-ink-3">{{ missed }}</span>
  </p>
  <p
    v-if="aftn.alarm_since"
    class="rounded border-l-3 border-line-strong bg-sunken px-3 py-2 text-xs text-ink-2"
    data-testid="aftn-alarm"
  >
    {{
      t(aftn.state === 'sending' ? 'network.aftn.alarmButSent' : 'network.aftn.alarm', {
        time: dayLabel(aftn.alarm_since, now, lc),
      })
    }}
  </p>
</template>
