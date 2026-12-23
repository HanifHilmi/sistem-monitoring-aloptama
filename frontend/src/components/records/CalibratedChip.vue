<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

// What the public may know of a component's calibration (FR-REG-005, D:LAIK): calibrated or not, or no record. No
// date and no reason; signed-in users get CalibrationChip. Words and a mark, never colour alone (UX-005).
const props = defineProps<{ calibrated: boolean | null }>()
const { t } = useI18n()
const kind = computed(() => (props.calibrated === null ? 'unknown' : props.calibrated ? 'yes' : 'no'))
const LOOK = {
  yes: { mark: '✓', tone: 'border-ok/40 bg-ok/10 text-ok' },
  no: { mark: '!', tone: 'border-warn/50 bg-warn/10 text-ink' },
  unknown: { mark: '?', tone: 'border-line bg-sunken text-ink-3' },
}
</script>

<template>
  <span
    class="inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-px text-[0.6875rem] whitespace-nowrap"
    :class="LOOK[kind].tone"
    data-testid="calibrated-chip"
    :data-calibrated="kind"
  >
    <span aria-hidden="true" class="font-semibold">{{ LOOK[kind].mark }}</span>
    {{ t(`calibration.public.${kind}`) }}
  </span>
</template>
