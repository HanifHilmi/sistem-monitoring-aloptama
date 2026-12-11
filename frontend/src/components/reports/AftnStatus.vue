<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { AftnStatus } from '@/api/types'

// Whether the AWOS handed this report to AFTN (FR-RPT-005), for Viewers and Admins. Sent shows the filing time, CDP
// and channel ID (a wrong heading is shown beside it, AftnWrongHeading, and named in the title) [D:AFTN-D10]; not
// sent is marked, with AUTO beside it for an automatic report. "compact" is the icon alone, for the short rows under
// the latest report.
const props = withDefaults(defineProps<{ status: AftnStatus; auto?: boolean; compact?: boolean }>(), {
  auto: false,
  compact: false,
})
const { t } = useI18n()
const ICON = { sent: '✓', waiting: '…', not_sent: '✕', unknown: '?', not_checked: '–' } as const
const TONE = {
  sent: 'border-ok/40 text-ok',
  waiting: 'border-line text-ink-3',
  not_sent: 'border-bad/50 bg-bad/10 text-bad',
  unknown: 'border-warn/50 text-warn',
  not_checked: 'border-dashed border-line text-ink-3',
} as const
const time = computed(() => props.status.filed_at?.slice(11, 16) ?? '')
const label = computed(() => {
  const s = props.status
  if (s.state === 'sent') return t('reports.aftn.sent', { time: time.value })
  if (s.state === 'waiting') return t('reports.aftn.waiting')
  if (s.state === 'not_sent') return t('reports.aftn.notSent')
  if (s.state === 'not_checked') return t('reports.aftn.notChecked')
  return t('reports.aftn.unknown')
})
const title = computed(() => {
  const s = props.status
  if (s.state === 'sent')
    return (
      t('reports.aftn.sentTitle', { time: time.value, cdp: s.cdp ?? '', channel: s.channel ?? '' }) +
      (s.copies > 1 ? ` · ${t('reports.aftn.copies', { n: s.copies })}` : '') +
      (s.wrong_heading ? `. ${t('reports.aftn.wrongHeadingTitle', { heading: s.wrong_heading })}` : '')
    )
  if (s.state === 'not_checked') return t('reports.aftn.notCheckedTitle', { cdp: s.cdp ?? '' })
  return t(`reports.aftn.${s.state === 'not_sent' ? 'notSentTitle' : `${s.state}Title`}`)
})
</script>

<template>
  <span
    class="num inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded border px-1.5 py-px text-[0.6875rem]"
    :class="TONE[status.state]"
    :title="title"
    :aria-label="compact ? `${label}. ${title}` : undefined"
    :data-aftn="status.state"
    data-testid="aftn-status"
  >
    <span aria-hidden="true">{{ ICON[status.state] }}</span>
    <template v-if="!compact">
      <span>{{ label }}</span>
      <span v-if="status.state === 'sent'" class="text-ink-3">· {{ status.cdp }} · {{ status.channel }}</span>
      <span v-if="status.state === 'sent' && status.copies > 1" class="text-ink-3"
        >· ×{{ status.copies }}</span
      >
      <span v-if="status.state === 'not_sent' && auto" class="font-semibold">· AUTO</span>
    </template>
  </span>
</template>
