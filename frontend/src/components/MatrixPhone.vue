<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { MatrixResponse, MatrixRow, SystemInfo } from '@/api/types'
import { useTerms } from '@/composables/useTerms'
import type { Locale } from '@/i18n'
import { useDisplayStore } from '@/stores/display'
import { figureLevel, int, LEVEL_BG, LEVEL_TEXT, matrixLost, pct } from '@/utils/format'

// The board's grid on a phone: 31 days don't fit as 31 buttons, so a whole row is one large button that opens the
// row's calendar. Components at the 'good' level or better fold
// into one line, so what needs attention stands out; one without a figure is never folded away as if it were fine.
const props = defineProps<{ matrix: MatrixResponse; info: SystemInfo }>()
const emit = defineEmits<{ row: [MatrixRow] }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const display = useDisplayStore()
const { tt, cdpName } = useTerms(() => props.info)
const open = ref<Record<string, boolean>>({})

const lost = (r: MatrixRow) => matrixLost(props.matrix.rows, r, 'total')
const total = (r: MatrixRow) => figureLevel(r.total, display.thresholds, lost(r))
const calm = (r: MatrixRow) => ['full', 'good'].includes(total(r))
const groups = computed(() => {
  const rows = props.matrix.rows
  const system = ['sla', 'ola'].map((k) => rows.find((r) => r.key === k)).filter((r): r is MatrixRow => !!r)
  system.push(...rows.filter((r) => r.kind === 'cdp'))
  return [
    { key: 'system', label: t('board.system'), rows: system, quiet: [] as MatrixRow[] },
    ...props.info.sites.map((s) => {
      const parts = rows.filter((r) => r.kind === 'component' && r.site === s.slug)
      return {
        key: s.slug,
        label: s.name[lc.value],
        rows: [...rows.filter((r) => r.key === `site:${s.slug}`), ...parts.filter((r) => !calm(r))],
        quiet: parts.filter(calm),
      }
    }),
  ]
})
const shown = (g: { key: string; rows: MatrixRow[]; quiet: MatrixRow[] }) =>
  open.value[g.key] ? [...g.rows, ...g.quiet] : g.rows

function name(r: MatrixRow): string {
  if (r.kind === 'sla') return tt('kpi.slaShort')
  if (r.kind === 'ola') return tt('kpi.olaShort')
  if (r.kind === 'cdp') return cdpName(r.cdp ?? '')
  if (r.kind === 'site') return t('board.siteTotal')
  const c = props.info.sites.find((s) => s.slug === r.site)?.components.find((x) => x.type === r.type)
  return c?.name[lc.value] ?? r.type ?? ''
}
const anyLost = (g: { quiet: MatrixRow[] }) => g.quiet.some((r) => lost(r) > 0)
const quietText = (g: { rows: MatrixRow[]; quiet: MatrixRow[] }) => {
  const level = anyLost(g) ? `≥ ${display.thresholds.good} %` : t('board.quietNone')
  return t(
    g.rows.some((r) => r.kind === 'component') ? 'board.quietOthers' : 'board.quietAll',
    { n: g.quiet.length, level },
    g.quiet.length,
  )
}
const tick = (i: number) => {
  const b = props.matrix.buckets[i]
  if (!b || props.matrix.bucket !== 'day') return ''
  const d = Number(b.start.slice(8, 10))
  return d === 1 || d % 5 === 0 ? String(d) : ''
}
const figure = (r: MatrixRow) => (r.total.pct === null ? '–' : `${pct(r.total.pct, lc.value)} %`)
const spoken = (r: MatrixRow) =>
  r.total.pct === null
    ? `${name(r)}: ${t('board.noCoverage')}`
    : `${name(r)}: ${figure(r)}${r.kind === 'ola' ? '' : `, ${t('board.missing', { n: int(lost(r), lc.value) })}`}`
const lv = (r: MatrixRow, i: number) =>
  figureLevel(r.cells[i], display.thresholds, matrixLost(props.matrix.rows, r, i))
</script>

<template>
  <div class="flex flex-col gap-4" role="group" :aria-label="t('board.matrix')" data-testid="matrix-phone">
    <section v-for="g in groups" :key="g.key" :aria-label="g.label">
      <h2 class="text-sm font-semibold">{{ g.label }}</h2>
      <div class="phone-row pt-1 text-[0.6875rem] leading-none text-ink-3" aria-hidden="true">
        <span class="flex gap-px">
          <span
            v-for="(b, i) in matrix.buckets"
            :key="b.start"
            class="num flex min-w-0 flex-1 justify-center whitespace-nowrap"
            >{{ tick(i) }}</span
          >
        </span>
        <span class="text-right whitespace-nowrap">{{ t('board.minLost') }}</span>
        <span />
      </div>
      <button
        v-for="r in shown(g)"
        :key="r.key"
        type="button"
        class="phone-row min-h-13 w-full gap-y-1.5 border-b border-line py-2 text-left last:border-b-0"
        :aria-label="spoken(r)"
        data-testid="phone-row"
        @click="emit('row', r)"
      >
        <span class="text-sm leading-tight" :class="r.kind === 'component' ? '' : 'font-semibold'">{{
          name(r)
        }}</span>
        <span class="num text-right text-sm font-semibold" :class="LEVEL_TEXT[total(r)]">{{
          figure(r)
        }}</span>
        <span class="row-span-2 self-center text-right text-lg leading-none text-ink-3" aria-hidden="true"
          >›</span
        >
        <span class="flex gap-px self-center" aria-hidden="true">
          <i
            v-for="(_, i) in r.cells"
            :key="i"
            class="h-3.5 min-w-0 flex-1 rounded-[2px]"
            :class="LEVEL_BG[lv(r, i)]"
          />
        </span>
        <span class="num text-right text-xs text-ink-3">{{
          r.kind === 'ola' || r.total.pct === null ? '' : int(lost(r), lc)
        }}</span>
      </button>
      <button
        v-if="g.quiet.length"
        type="button"
        class="flex min-h-11 w-full items-center gap-2 py-2 text-left text-sm text-ink-2"
        :aria-expanded="!!open[g.key]"
        data-testid="phone-quiet"
        @click="open[g.key] = !open[g.key]"
      >
        <span
          class="h-3 w-3 shrink-0 rounded-[2px]"
          :class="anyLost(g) ? 'bg-good' : 'bg-full'"
          aria-hidden="true"
        />
        <span class="flex-1">{{ open[g.key] ? t('board.quietHide') : quietText(g) }}</span>
        <span class="w-3 shrink-0 text-right text-ink-3" aria-hidden="true">{{
          open[g.key] ? '▴' : '▾'
        }}</span>
      </button>
    </section>
  </div>
</template>

<style scoped>
/* name and strip, then the figure and its minutes, then the arrow; the figures line up from row to row */
.phone-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 5.25rem 0.75rem;
  column-gap: 0.5rem;
}
</style>
