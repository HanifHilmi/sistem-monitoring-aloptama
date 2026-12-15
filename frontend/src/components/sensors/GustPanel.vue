<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { WindSummary } from '@/api/types'
import type { Locale } from '@/i18n'
import { int, num } from '@/utils/format'
import { formatUtc } from '@/utils/time'
import { compassPoint, duration } from '@/utils/weather'
import GustBars from './GustBars.vue'

// Gusts as events (unbroken minutes with a gust): how many, the strongest and when, then each event on the
// window's time axis.
const props = defineProps<{ wind: WindSummary; from?: Date; to?: Date }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const g = computed(() => props.wind.gust)
const dir = (d: number | null) => (d === null ? '—' : `${num(d, lc.value, 0)}° ${compassPoint(d)}`)
</script>

<template>
  <section class="border-t border-line px-3 py-2.5" :aria-label="t('gust.title')">
    <h4 class="text-xs font-semibold">{{ t('gust.title') }}</h4>
    <p v-if="!g.event_count" class="mt-1 text-xs text-ink-3">{{ t('gust.none') }}</p>
    <template v-else>
      <dl class="mt-1.5 grid grid-cols-2 gap-2 text-xs sm:max-w-md">
        <div class="rounded-md bg-sunken px-2.5 py-1.5">
          <dt class="text-[0.6875rem] text-ink-3">{{ t('gust.events') }}</dt>
          <dd class="num text-base font-semibold">{{ int(g.event_count, lc) }}</dd>
          <dd class="text-[0.6875rem] text-ink-3">
            {{ t('gust.total', { d: duration(g.minutes ?? 0, t) }) }}
          </dd>
        </div>
        <div v-if="g.strongest" class="rounded-md bg-sunken px-2.5 py-1.5">
          <dt class="text-[0.6875rem] text-ink-3">{{ t('gust.strongest') }}</dt>
          <dd class="num text-base font-semibold">
            {{
              t('gust.speedFrom', { kt: num(g.strongest.max_kt, lc, 0), dir: dir(g.strongest.direction_deg) })
            }}
          </dd>
          <dd class="num text-[0.6875rem] text-ink-3">{{ formatUtc(g.strongest.start) }}</dd>
        </div>
      </dl>
      <!-- each gust event on the window's time axis (UX-013) -->
      <GustBars
        v-if="from && to"
        class="mt-2.5"
        :events="g.events ?? []"
        :from="from"
        :to="to"
        :strongest="g.strongest"
      />
    </template>
  </section>
</template>
