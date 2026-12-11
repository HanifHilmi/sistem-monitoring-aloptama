<script setup lang="ts">
import { useI18n } from 'vue-i18n'

// Beside a report's AFTN status: it was sent under the heading of another kind of report, e.g. a METAR under the
// SPECI heading SPID32 [D:AFTN-D10]. Still sent; an observer's mistake to look at.
defineProps<{ heading: string }>()
const { t } = useI18n()
</script>

<template>
  <span
    class="num inline-flex shrink-0 items-center whitespace-nowrap rounded border border-warn/50 bg-warn/10 px-1.5 py-px text-[0.6875rem] font-semibold text-warn"
    :title="t('reports.aftn.wrongHeadingTitle', { heading })"
    data-testid="aftn-wrong-heading"
    >{{ heading }} · {{ t('reports.aftn.wrongHeading') }}</span
  >
</template>
