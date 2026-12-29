<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Part } from '@/api/types'
import { partLanes, partModel, partName } from '@/utils/parts'
import DeleteRecord from './DeleteRecord.vue'

// What was installed when (FR-REG-004, FR-REG-008): one line per part, with the units that followed each other, and the
// replacements in words. The drawing repeats what the words and the cards say, so screen readers skip it.
const props = defineProps<{
  parts: Part[]
  usual: string[]
  /** deletes a record that should not be there */
  remove?: (part: Part) => Promise<unknown>
}>()
const emit = defineEmits<{ changed: [] }>()
const { t } = useI18n()
const today = new Date().toISOString().slice(0, 10)
const lanes = computed(() => partLanes(props.parts, props.usual))

// From the first of January before the oldest date on record up to today.
const known = computed(() =>
  props.parts.flatMap((p) => [p.installed_on, p.removed_on]).filter((d) => d !== null),
)
const firstYear = computed(() => Number([...known.value, today].sort()[0]!.slice(0, 4)))
const start = computed(() => Date.UTC(firstYear.value, 0, 1))
const span = computed(() => Date.parse(today) + 86_400_000 - start.value)
const at = (day: string) =>
  Math.min(100, Math.max(0, ((Date.parse(`${day}T00:00:00Z`) - start.value) / span.value) * 100))
const years = computed(() => {
  const n = Number(today.slice(0, 4)) - firstYear.value + 1
  const step = Math.ceil(n / 8)
  return Array.from({ length: n }, (_, i) => firstYear.value + i)
    .filter((_, i) => i % step === 0)
    .map((year) => ({ year: String(year), left: at(`${year}-01-01`) }))
    .filter((y) => y.left < 94) // no room for its label
})
const drawn = computed(() =>
  lanes.value.map((l) => ({
    role: l.role,
    bars: l.bars.map((b) => {
      const left = b.from ? at(b.from) : 0
      const width = (b.to ? at(b.to) : 100) - left
      const name = b.part.serial_number ?? b.part.model ?? ''
      return {
        id: b.part.id,
        left,
        width,
        now: b.to === null,
        label: width >= 14 ? name : '',
        title: `${name || '—'} · ${b.from ?? '?'} – ${b.to ?? t('components.open')}`,
      }
    }),
  })),
)
const byId = (id: number | null) => props.parts.find((p) => p.id === id)
const removed = computed(() =>
  props.parts
    .filter((p) => p.removed_on !== null)
    .sort((a, b) => b.removed_on!.localeCompare(a.removed_on!) || b.id - a.id)
    .map((p) => ({ part: p, next: byId(p.replaced_by) })),
)
const unit = (p: Part) =>
  [partModel(p), p.serial_number && t('records.sn', { sn: p.serial_number })].filter(Boolean).join(' · ') ||
  '—'
</script>

<template>
  <section
    v-if="parts.length"
    class="rounded-lg border border-line bg-surface px-3.5 py-3"
    :aria-label="t('parts.history.title')"
    data-testid="part-history"
  >
    <h2 class="eyebrow">{{ t('parts.history.title') }}</h2>
    <div
      v-if="known.length"
      class="mt-2.5 grid grid-cols-[minmax(0,8rem)_minmax(0,1fr)] items-center gap-x-3 gap-y-2 sm:grid-cols-[minmax(0,9rem)_minmax(0,1fr)]"
      aria-hidden="true"
      data-testid="part-lanes"
    >
      <template v-for="(l, i) in drawn" :key="i">
        <span class="text-xs break-words text-ink-2">{{ l.role }}</span>
        <span class="relative block h-6.5 rounded bg-sunken">
          <span
            v-for="b in l.bars"
            :key="b.id"
            class="num absolute inset-y-0 overflow-hidden rounded text-[0.6875rem] leading-6 whitespace-nowrap"
            :class="b.now ? 'border border-accent bg-accent-soft text-ink' : 'bg-line leading-6.5 text-ink-2'"
            :style="{ left: `${b.left}%`, width: `max(3px, calc(${b.width}% - 2px))` }"
            :title="b.title"
            ><span v-if="b.label" class="px-2">{{ b.label }}</span></span
          >
        </span>
      </template>
      <span />
      <span class="num relative block h-4 text-[0.6875rem] text-ink-3">
        <span
          v-for="y in years"
          :key="y.year"
          class="absolute border-l border-line-strong pl-1"
          :style="{ left: `${y.left}%` }"
          ><span class="max-sm:hidden">{{ y.year.slice(0, 2) }}</span
          >{{ y.year.slice(2) }}</span
        >
      </span>
    </div>
    <p v-if="!removed.length" class="mt-2.5 text-xs text-ink-3">{{ t('parts.history.none') }}</p>
    <ol
      v-else
      class="mt-2.5 flex flex-col gap-2 border-t border-line pt-2.5 text-xs text-ink-2"
      data-testid="parts-removed"
    >
      <li v-for="r in removed" :key="r.part.id">
        <span class="num text-ink">{{ r.part.removed_on }}</span> ·
        {{ t(r.next ? 'parts.history.replaced' : 'parts.history.removed', { role: r.part.role })
        }}<template v-if="r.part.removed_reason">: {{ r.part.removed_reason }}</template>
        <span class="num block text-ink-3"
          >{{ unit(r.part) }}<template v-if="r.next"> → {{ unit(r.next) }}</template></span
        >
        <span v-if="r.part.notes" class="block text-ink-3">{{ r.part.notes }}</span>
        <DeleteRecord
          v-if="remove"
          quiet
          class="mt-1"
          :label="t('parts.delete')"
          :question="t('parts.deleteAsk', { part: partName(r.part) })"
          :run="() => remove!(r.part)"
          @deleted="emit('changed')"
        />
      </li>
    </ol>
  </section>
</template>
