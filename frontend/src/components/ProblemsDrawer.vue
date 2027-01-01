<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import type { Problem } from '@/api/types'
import type { Locale } from '@/i18n'
import { useDisplayStore } from '@/stores/display'
import { useLiveStore } from '@/stores/live'
import { problemMessage, SEVERITY_TONE } from '@/utils/problems'
import { shortName } from '@/utils/systems'
import { formatUtc } from '@/utils/time'
import SidePanel from './SidePanel.vue'

// Every system's problems and the network's in one list, the most severe first, each under its system's name
// (FR-DSH-010), so a fault at one system is seen from any page.
defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()
const live = useLiveStore()
const display = useDisplayStore()
const { t, locale } = useI18n()

const message = (p: Problem) => problemMessage(p, t, locale.value as Locale)
// The API's links (/systems/{code}, /systems/{code}/sites/{slug}) are the app's own paths.
const link = (p: Problem) => p.link
function owner(code: string | null): string {
  if (code === null) return t('nav.network')
  const s = display.systems[code]
  return s ? shortName(s, locale.value as Locale) : code
}
const unread = computed(() => live.problemsUnread.map(owner).join(', '))
</script>

<template>
  <SidePanel
    :open="open"
    :title="t('problems.title')"
    :subtitle="live.updatedAt ? t('common.asOf', { time: formatUtc(live.updatedAt) }) : undefined"
    @close="emit('close')"
  >
    <p v-if="live.error" class="mb-3 text-sm text-warn" role="alert">{{ t('live.unavailable') }}</p>
    <p v-if="unread" class="mb-3 text-sm text-warn" role="alert" data-testid="problems-unread">
      {{ t('problems.unread', { systems: unread }) }}
    </p>
    <p v-if="live.problemsReady && !live.allProblems.length && !unread" class="text-sm text-ink-2">
      ✓ {{ t('problems.noneLong') }}
    </p>
    <ul class="flex flex-col">
      <li
        v-for="(p, i) in live.allProblems"
        :key="i"
        class="flex items-start gap-3 border-b border-line py-2.5"
        data-testid="problem"
      >
        <span
          class="mt-0.5 rounded px-1.5 py-0.5 text-[0.6875rem] font-semibold uppercase"
          :class="SEVERITY_TONE[p.severity]"
        >
          {{ t(`problems.severity.${p.severity}`) }}
        </span>
        <div class="min-w-0 flex-1">
          <p class="text-[0.6875rem] font-medium text-ink-2" data-testid="problem-system">
            {{ owner(p.system) }}
          </p>
          <RouterLink :to="link(p)" class="text-sm hover:text-accent" @click="emit('close')">{{
            message(p)
          }}</RouterLink>
          <p v-if="p.params.since" class="num text-[0.6875rem] text-ink-3">
            {{ t('problems.since', { time: formatUtc(String(p.params.since)) }) }}
          </p>
        </div>
      </li>
    </ul>
  </SidePanel>
</template>
