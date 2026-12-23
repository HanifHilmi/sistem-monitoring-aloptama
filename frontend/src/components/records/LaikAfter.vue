<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { ComponentRow } from '@/api/types'

// How many components count as laik operasi once a form is saved, before it is (D:LAIK).
const props = defineProps<{ rows: ComponentRow[]; after: (c: ComponentRow) => boolean }>()
const { t } = useI18n()
const before = computed(() => props.rows.filter((c) => c.calibration.laik).length)
const n = computed(() => props.rows.filter((c) => props.after(c)).length)
</script>

<template>
  <p
    class="rounded border-l-3 border-accent bg-accent-soft px-3 py-2 text-[0.8125rem]"
    role="status"
    data-testid="laik-after"
  >
    {{
      t(n === before ? 'calibration.laik.same' : 'calibration.laik.after', { n, before, total: rows.length })
    }}
  </p>
</template>
