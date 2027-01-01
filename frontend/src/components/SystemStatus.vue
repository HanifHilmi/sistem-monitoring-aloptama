<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { isAws } from '@/composables/useTerms'
import { useDisplayStore } from '@/stores/display'
import { useLiveStore } from '@/stores/live'
import { componentCount } from '@/utils/systemTone'
import { formatUtc } from '@/utils/time'

// A system's live state (FR-DSH-003): each CDP's data flow, the components with valid data now, and the last data
// minute. Shown at the top of every system's menu, whichever system is on screen; the menu button carries the overall
// colour (systemTone).
const props = defineProps<{ code: string }>()
const live = useLiveStore()
const { t } = useI18n()
const display = useDisplayStore()
const status = computed(() => live.statusFor(props.code))
const components = computed(() => componentCount(status.value))
// an AWS's CDP is its server (PRD §7.3.1 [D:DIGI-D1])
const cdpName = (cdp: string) => (isAws(display.systems[props.code]) ? t('aws.server') : cdp)
const DOT: Record<string, string> = {
  producing: 'bg-ok',
  not_producing: 'bg-bad',
  unknown: 'bg-ink-3',
}
</script>

<template>
  <div v-if="status" class="flex flex-col gap-1 text-xs text-ink-2" data-testid="system-status">
    <p class="flex flex-wrap items-center gap-x-3 gap-y-1">
      <span
        v-for="c in status.cdps"
        :key="c.code"
        class="flex items-center gap-1.5"
        :title="`${t(`cdp.flow.${c.data_flow}`)} · ${t(`cdp.reach.${c.reachability}`)}`"
      >
        <span class="h-2 w-2 rounded-full" :class="DOT[c.data_flow] ?? 'bg-ink-3'" aria-hidden="true" />
        <span class="num">{{ cdpName(c.code) }}</span>
        <span class="sr-only">{{ t(`cdp.flow.${c.data_flow}`) }}</span>
      </span>
      <span class="flex items-center gap-1" :title="t('live.componentsTitle')">
        <span class="num">{{ components.valid }}/{{ components.total }}</span>
        <span>{{ t('live.components') }}</span>
      </span>
    </p>
    <!-- a fetched CDP without connection (WIDB, FR-DSH-003) -->
    <p
      v-for="c in status.cdps.filter((x) => x.contact?.state === 'lost')"
      :key="`lost-${c.code}`"
      class="num text-[0.6875rem] font-medium text-bad"
      data-testid="cdp-no-connection"
    >
      {{
        t(c.contact?.reason === 'sign_in_refused' ? 'cdp.signInRefused' : 'cdp.noConnection', {
          time: formatUtc(c.contact?.since),
        })
      }}
    </p>
    <p class="num text-[0.6875rem] text-ink-3">
      {{ t('live.lastData', { time: formatUtc(status.last_data_minute) }) }}
    </p>
  </div>
  <p v-else-if="live.failedFor(code)" class="text-xs text-warn">{{ t('live.unavailable') }}</p>
</template>
