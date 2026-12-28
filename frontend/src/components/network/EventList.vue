<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { NetEvent, NetworkResponse } from '@/api/types'
import type { Locale } from '@/i18n'
import { formatDuration } from '@/utils/flags'
import { eventKey, span } from '@/utils/network'

// What happened in the period, newest first: interruptions, times not measured, and the LAN leaving another way.
const props = defineProps<{ net: NetworkResponse }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const FEW = 8
const all = ref(false)
const shown = computed(() => (all.value ? props.net.events : props.net.events.slice(0, FEW)))
const now = computed(() => Date.parse(props.net.as_of))
const MARK = { down: '✕', aftn: '✕', off: '○', exit: '↷' }
const long = (e: NetEvent) =>
  formatDuration(
    e.to === null ? Math.max(1, Math.floor((now.value - Date.parse(e.from)) / 60_000)) : e.minutes,
    t,
  )
const name = (e: NetEvent) => t(`network.event.${e.kind === 'off' || e.kind === 'aftn' ? e.kind : e.line}`)
</script>

<template>
  <p v-if="!net.events.length" class="py-2 text-sm text-ink-2">✓ {{ t('network.events.none') }}</p>
  <ol v-else data-testid="net-events">
    <li
      v-for="e in shown"
      :key="`${e.kind}-${e.line}-${e.from}`"
      class="grid grid-cols-[1.25rem_minmax(0,1fr)_auto] items-baseline gap-x-2 border-t border-line py-2.5 first:border-t-0"
      :data-event="e.kind"
    >
      <span aria-hidden="true" :class="e.kind === 'down' || e.kind === 'aftn' ? 'text-bad' : 'text-ink-3'">{{
        MARK[e.kind]
      }}</span>
      <span class="min-w-0">
        <b class="text-sm font-medium">{{ name(e) }}</b
        >{{ ' '
        }}<span class="num text-xs text-ink-2">{{ span(e.from, e.to, now, lc, t('network.stillOn')) }}</span>
        <span class="block text-xs text-ink-2">{{ t(eventKey(e), { n: e.reports ?? 0 }) }}</span>
      </span>
      <span class="num text-sm whitespace-nowrap">{{ long(e) }}</span>
    </li>
  </ol>
  <button v-if="!all && net.events.length > FEW" type="button" class="btn mt-2" @click="all = true">
    {{ t('network.events.all', { n: net.events.length }) }}
  </button>
  <p v-if="all && net.events_total > net.events.length" class="mt-2 text-xs text-ink-3">
    {{ t('network.events.newest', { n: net.events.length, total: net.events_total }) }}
  </p>
</template>
