<script setup lang="ts">
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/client'
import type { NetLine, NetPeriod } from '@/api/types'
import AftnCard from '@/components/network/AftnCard.vue'
import EventList from '@/components/network/EventList.vue'
import LineHead from '@/components/network/LineHead.vue'
import LineTime from '@/components/network/LineTime.vue'
import NetworkMap from '@/components/network/NetworkMap.vue'
import SpeedTests from '@/components/network/SpeedTests.vue'
import { useLoader } from '@/composables/useLoader'
import { usePolling } from '@/composables/usePolling'
import type { Locale } from '@/i18n'
import { dayLabel, clock, speedTop, when } from '@/utils/network'

// The station's networks (FR-NET-004): internet over the WLAN and the LAN, the BMKG intranet, and AFTN.
const PERIODS: NetPeriod[] = ['24h', '7d', '30d']
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const route = useRoute()
const router = useRouter()
const period = computed<NetPeriod>(() => PERIODS.find((p) => p === route.query.p) ?? '24h')
const setPeriod = (p: NetPeriod) => void router.replace({ query: p === '24h' ? {} : { p } })

const net = useLoader(() => api.network(period.value))
usePolling(() => net.load({ silent: true }), 60_000)
watch(period, () => void net.load())

const data = computed(() => net.data.value)
const now = computed(() => Date.parse(data.value?.as_of ?? ''))
const VIA = { wlan: 'Indibiz', lan: 'Astinet' } as const
const lines = computed(() =>
  (['wlan', 'lan'] as const).flatMap((code) => {
    const line = data.value?.lines.find((l) => l.line === code)
    return line ? [{ code, via: VIA[code], line }] : []
  }),
)
const intranet = computed(() => data.value?.lines.find((l) => l.line === 'intranet'))
const top = computed(() => speedTop(data.value?.lines ?? []))

/** Which line the traffic leaves through (FR-NET-003). */
function leaves(line: NetLine): { text: string; odd: boolean } | null {
  const e = line.exit
  if (!e || !line.measured) return null
  const own = VIA[line.line as 'lan' | 'wlan']
  const other = line.line === 'lan' ? VIA.wlan : VIA.lan
  if (e.shared) return { text: t('network.exit.shared'), odd: true }
  if (e.now !== 'usual' && e.since) {
    const time = when(e.since, now.value, lc.value)
    return { text: t(`network.exit.now_${e.now}`, { own, other, time }), odd: true }
  }
  if (line.line === 'wlan' && !e.other_line) return { text: own, odd: false }
  const n = e.other_line + e.other
  if (!n) return { text: t('network.exit.usual', { own }), odd: false }
  return {
    text: t(e.other ? 'network.exit.timesOther' : 'network.exit.times', { own, other, n }, n),
    odd: false,
  }
}
const began = computed(() => {
  const d = data.value
  if (!d?.measuring_since || Date.parse(d.measuring_since) <= Date.parse(d.from)) return null
  return `${dayLabel(d.measuring_since, now.value, lc.value)} ${clock(d.measuring_since)}`
})
</script>

<template>
  <div class="mx-auto flex max-w-[80rem] flex-col gap-4">
    <header class="flex flex-wrap items-end gap-x-6 gap-y-3">
      <div class="min-w-0 flex-1 max-sm:basis-full">
        <h1 class="text-xl font-semibold tracking-tight">{{ t('network.title') }}</h1>
        <p class="text-sm text-ink-2">{{ t('network.lead') }}</p>
      </div>
      <div class="seg" role="group" :aria-label="t('period.label')">
        <button
          v-for="p in PERIODS"
          :key="p"
          type="button"
          :aria-pressed="p === period"
          @click="setPeriod(p)"
        >
          {{ t(`network.period.${p}`) }}
        </button>
      </div>
    </header>

    <p v-if="net.error.value" class="flex flex-wrap items-center gap-3 text-sm text-warn" role="alert">
      {{ t('common.error') }}
      <button type="button" class="btn" @click="net.load()">{{ t('common.retry') }}</button>
    </p>
    <div v-if="!data" class="h-96 animate-pulse rounded-lg bg-sunken" :aria-busy="net.loading.value" />

    <template v-else>
      <section
        class="rounded-lg border border-line bg-surface p-4 sm:p-5"
        :aria-label="t('network.nowTitle')"
      >
        <div class="mb-3 flex items-baseline justify-between gap-3">
          <h2 class="text-sm font-semibold">{{ t('network.nowTitle') }}</h2>
          <span class="num text-xs text-ink-3"
            >{{ dayLabel(data.as_of, now, lc) }} {{ clock(data.as_of) }} UTC</span
          >
        </div>
        <NetworkMap :lines="data.lines" :aftn="data.aftn" :now="now" />
      </section>

      <section class="rounded-lg border border-line bg-surface" :aria-label="t('network.internet')">
        <h2 class="border-b border-line px-4 py-3 text-sm font-semibold sm:px-5">
          {{ t('network.internet') }}
        </h2>
        <div class="grid divide-line max-lg:divide-y lg:grid-cols-2 lg:divide-x">
          <div
            v-for="l in lines"
            :key="l.code"
            class="flex min-w-0 flex-col gap-4 p-4 sm:p-5"
            :data-testid="`net-${l.code}`"
          >
            <LineHead :line="l.line" :now="now">
              <h3 class="text-base font-semibold">
                {{ l.code.toUpperCase() }} <span class="font-normal text-ink-2">· {{ l.via }}</span>
              </h3>
            </LineHead>
            <LineTime :line="l.line" :net="data" :name="l.code.toUpperCase()" />
            <p
              v-if="leaves(l.line)"
              class="-mt-1 flex gap-3 text-xs text-ink-2"
              :data-testid="`net-exit-${l.code}`"
            >
              <span class="w-20 shrink-0">{{ t('network.exit.title') }}</span>
              <b class="font-medium" :class="leaves(l.line)!.odd ? 'text-warn' : 'text-ink'">{{
                leaves(l.line)!.text
              }}</b>
            </p>
            <p v-if="l.line.names_ok === false" class="text-xs text-warn">{{ t('network.namesFail') }}</p>
            <SpeedTests
              v-if="l.line.speed"
              :speed="l.line.speed"
              :period="data.period"
              :from="data.from"
              :now="now"
              :top="top"
            />
          </div>
        </div>
      </section>

      <div class="grid gap-4 lg:grid-cols-2">
        <section
          v-if="intranet"
          class="flex min-w-0 flex-col gap-4 rounded-lg border border-line bg-surface p-4 sm:p-5"
          :aria-label="t('network.intranet')"
          data-testid="net-intranet"
        >
          <LineHead :line="intranet" :now="now">
            <h2 class="text-sm font-semibold">
              {{ t('network.intranet') }} <span class="font-normal text-ink-2">· LAN, Astinet</span>
            </h2>
          </LineHead>
          <LineTime
            v-if="intranet.state !== 'none'"
            :line="intranet"
            :net="data"
            :name="t('network.intranet')"
          />
          <p class="text-xs text-ink-3">
            {{ t(intranet.state === 'none' ? 'network.intranetNotSet' : 'network.intranetNote') }}
          </p>
        </section>
        <section
          v-if="data.aftn"
          class="flex min-w-0 flex-col gap-4 rounded-lg border border-line bg-surface p-4 sm:p-5"
          :aria-label="t('network.aftn.title')"
          data-testid="net-aftn"
        >
          <AftnCard :aftn="data.aftn" :net="data" />
        </section>
      </div>

      <section
        class="rounded-lg border border-line bg-surface p-4 sm:p-5"
        :aria-label="t('network.events.title')"
      >
        <h2 class="mb-1 text-sm font-semibold">{{ t(`network.events.in.${data.period}`) }}</h2>
        <EventList :key="data.period" :net="data" />
      </section>

      <p class="flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink-2">
        <template v-if="data.period === '30d'">
          <span class="flex items-center gap-1.5"
            ><i class="key bg-full" />{{ t('network.legend.full') }}</span
          >
          <span class="flex items-center gap-1.5"
            ><i class="key bg-good" />{{ t('network.legend.good') }}</span
          >
          <span class="flex items-center gap-1.5"
            ><i class="key bg-warn" />{{ t('network.legend.warn') }}</span
          >
          <span class="flex items-center gap-1.5"><i class="key bg-bad" />{{ t('network.legend.bad') }}</span>
        </template>
        <template v-else>
          <span class="flex items-center gap-1.5"><i class="key bg-full" />{{ t('network.legend.up') }}</span>
          <span class="flex items-center gap-1.5"
            ><i class="key bg-bad" />{{ t('network.legend.down') }}</span
          >
          <span class="flex items-center gap-1.5"
            ><i class="key bg-warn" />{{ t('network.legend.someMissed') }}</span
          >
        </template>
        <span class="flex items-center gap-1.5"><i class="key off" />{{ t('network.legend.off') }}</span>
        <span class="text-ink-3">
          <template v-if="began">{{ t('network.began', { time: began }) }} </template
          >{{ t('network.footnote') }}
        </span>
      </p>
    </template>
  </div>
</template>

<style scoped>
.key {
  width: 0.75rem;
  height: 0.75rem;
  border-radius: 0.125rem;
}
.off {
  background: repeating-linear-gradient(-45deg, var(--s-line-strong) 0 2px, var(--s-surface) 2px 4px);
}
</style>
