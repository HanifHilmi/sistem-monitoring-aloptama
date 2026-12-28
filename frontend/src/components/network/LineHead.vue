<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { NetLine } from '@/api/types'
import type { Locale } from '@/i18n'
import { pct } from '@/utils/format'
import { share, STATE_MARK, STATE_TEXT, when } from '@/utils/network'

// A line's name, its state now and the share of the measured time it was up.
const props = defineProps<{ line: NetLine; now: number }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const since = computed(() => {
  if (!props.line.since) return ''
  const time = when(props.line.since, props.now, lc.value)
  return t(props.line.since_exact ? 'network.since' : 'network.sinceAtLeast', { time })
})
const state = computed(() =>
  props.line.state === 'none'
    ? t(`network.state.none_${props.line.line}`)
    : t(`network.state.${props.line.state}`),
)
</script>

<template>
  <div class="flex items-start justify-between gap-3">
    <div class="min-w-0">
      <slot />
      <p class="text-xs" :class="STATE_TEXT[line.state]" :data-state="line.state">
        <span aria-hidden="true">{{ STATE_MARK[line.state] }}</span> {{ state }}
        <span v-if="since" class="text-ink-3">{{ since }}</span>
      </p>
    </div>
    <p v-if="line.measured" class="shrink-0 text-right">
      <span class="num text-2xl font-semibold"
        >{{ pct(share(line.up, line.measured), lc) }}<span class="text-sm text-ink-2">%</span></span
      >
      <span class="block text-[0.6875rem] text-ink-3">{{ t('network.upTime') }}</span>
    </p>
  </div>
</template>
