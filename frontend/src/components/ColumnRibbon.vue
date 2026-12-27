<script setup lang="ts">
// An export's columns as they come in the file's header line, in order and grouped (time and site, each sensor, the
// trailer), with a read-out of the column pointed at or selected: its meaning and an example (FR-EXP-002). No
// table on the page (UX-013, docs/design/ux-013.md); the file itself is the table.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Locale } from '@/i18n'
import { int } from '@/utils/format'

interface RibbonColumn {
  name: string
  meaning: string
  example: string
}
/** a group's test id marks it for the browser tests (each sensor of the 1-minute file) */
const props = defineProps<{ groups: { label: string | null; cols: RibbonColumn[]; testid?: string }[] }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

const flat = computed(() => props.groups.flatMap((g) => g.cols))
const offsets = computed(() => {
  const out: number[] = []
  let n = 0
  for (const g of props.groups) {
    out.push(n)
    n += g.cols.length
  }
  return out
})
const hover = ref<number | null>(null)
const picked = ref<number | null>(null)
watch(flat, () => (picked.value = null))
const focusIdx = computed(() => hover.value ?? picked.value ?? 0)
const focus = computed(() => flat.value[focusIdx.value] ?? null)
const pick = (i: number) => (picked.value = picked.value === i ? null : i)
</script>

<template>
  <div data-testid="export-columns">
    <p class="mb-2 text-xs text-ink-2">{{ t('exports.ribbon.hint') }}</p>
    <div
      class="flex flex-col gap-2 rounded-md border border-line bg-sunken/40 p-2.5"
      @mouseleave="hover = null"
    >
      <div
        v-for="(g, gi) in groups"
        :key="gi"
        class="flex min-w-0 flex-wrap items-center gap-x-1 gap-y-1"
        :data-testid="g.testid"
      >
        <span v-if="g.label" class="mr-1.5 w-full text-[0.6875rem] text-ink-3 sm:w-auto sm:min-w-40">{{
          g.label
        }}</span>
        <button
          v-for="(c, ci) in g.cols"
          :key="c.name"
          type="button"
          class="num max-w-full truncate rounded border px-1.5 py-0.5 text-[0.6875rem] max-sm:min-h-9 max-sm:px-2"
          :class="
            offsets[gi]! + ci === focusIdx
              ? 'border-accent bg-accent text-on-accent'
              : 'border-line bg-surface text-ink-2 hover:border-line-strong hover:text-ink'
          "
          :aria-pressed="picked === offsets[gi]! + ci"
          @mouseenter="hover = offsets[gi]! + ci"
          @focus="hover = offsets[gi]! + ci"
          @blur="hover = null"
          @click="pick(offsets[gi]! + ci)"
        >
          {{ c.name }}
        </button>
      </div>
    </div>
    <div
      v-if="focus"
      class="mt-2 rounded-md border border-line bg-surface px-3 py-2.5"
      aria-live="polite"
      data-testid="export-column-card"
    >
      <div class="flex flex-wrap items-baseline justify-between gap-x-3">
        <p class="num text-sm font-semibold break-all">{{ focus.name }}</p>
        <p class="num text-[0.6875rem] text-ink-3">
          {{ t('exports.ribbon.position', { i: int(focusIdx + 1, lc), n: int(flat.length, lc) }) }}
        </p>
      </div>
      <p class="mt-1 text-sm text-ink-2">{{ focus.meaning }}</p>
      <p v-if="focus.example" class="mt-1 text-xs text-ink-3">
        {{ t('exports.col.example') }}:
        <span class="num rounded bg-sunken px-1.5 py-px text-ink">{{ focus.example }}</span>
      </p>
    </div>
  </div>
</template>
