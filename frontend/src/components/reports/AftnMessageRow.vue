<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import type { AftnMessage } from '@/api/types'
import ReportKind from './ReportKind.vue'

// One message as a CDP's AFTN log has it (FR-RPT-006): filing time and channel ID, the addresses and heading, the
// text as sent, and the issued report it matches. A message without a report is marked, not judged; a heading of
// another kind of report is marked as wrong [D:AFTN-D10].
const props = defineProps<{ message: AftnMessage; sender: string }>()
const { t } = useI18n()
const reportLink = () => {
  const r = props.message.report!
  return {
    query: { tab: 'archive', day: r.logged_at.slice(0, 10), type: r.type === 'metar' ? undefined : r.type },
  }
}
</script>

<template>
  <li
    class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1 border-b border-line px-3 py-2.5 last:border-0 md:grid-cols-[6.5rem_minmax(0,1fr)_15rem]"
    data-testid="aftn-message"
  >
    <p class="flex flex-col gap-0.5">
      <span class="num text-xs text-ink-2" :title="t('reports.aftn.filed')">{{
        message.filed_at?.slice(11, 16) ?? message.filing
      }}</span>
      <span class="num text-[0.6875rem] text-ink-3"
        ><span :title="t('reports.aftn.channel')">{{ message.channel }}</span> ·
        <span
          v-if="message.cdp !== sender"
          class="rounded bg-warn/10 px-1 font-semibold text-warn"
          :title="t('reports.aftn.otherCdpTitle', { cdp: message.cdp, sender })"
          data-testid="aftn-other-cdp"
          >{{ message.cdp }}</span
        ><template v-else>{{ message.cdp }}</template></span
      >
    </p>
    <div class="min-w-0">
      <p class="num text-[0.6875rem] text-ink-3">
        {{ message.priority }} {{ message.addressees.join(' ') }} ·
        {{ t('reports.aftn.from', { originator: message.originator }) }} ·
        <span
          v-if="message.wrong_heading"
          class="rounded bg-warn/10 px-1 font-semibold text-warn"
          :title="t('reports.aftn.wrongHeadingRowTitle')"
          data-testid="aftn-wrong-heading"
          >{{ message.heading }} · {{ t('reports.aftn.wrongHeading') }}</span
        ><template v-else>{{ message.heading }}</template>
      </p>
      <pre class="num whitespace-pre-wrap break-words text-xs leading-snug text-ink">{{ message.text }}</pre>
    </div>
    <p
      class="col-start-2 flex flex-wrap items-center gap-1.5 text-[0.6875rem] md:col-start-auto md:justify-end"
    >
      <template v-if="message.report">
        <ReportKind :kind="message.report.kind" />
        <RouterLink :to="reportLink()" class="num text-ink-2 hover:text-accent">{{
          t('reports.aftn.matches', { time: message.report.logged_at.slice(11, 19) })
        }}</RouterLink>
      </template>
      <span
        v-else
        class="rounded border border-warn/50 bg-warn/10 px-1.5 py-px text-ink-2"
        :title="t('reports.aftn.noReportTitle')"
        data-testid="aftn-no-report"
        >{{ t('reports.aftn.noReport') }}</span
      >
    </p>
  </li>
</template>
