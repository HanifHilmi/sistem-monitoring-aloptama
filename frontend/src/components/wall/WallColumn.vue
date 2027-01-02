<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type {
  ComponentStatus,
  MatrixResponse,
  Problem,
  StatusResponse,
  SystemInfo,
  SystemSummary,
} from '@/api/types'
import { useFit } from '@/composables/useFit'
import { useTerms } from '@/composables/useTerms'
import type { Locale } from '@/i18n'
import { useDisplayStore } from '@/stores/display'
import { LEVEL_BG, pct } from '@/utils/format'
import { when } from '@/utils/network'
import { dayCells } from '@/utils/overview'
import { columnMessage, lasted, splitProblems, wallTone, type WallTone } from '@/utils/wall'

// One system on the wall screen (FR-DSH-015): its state in the largest type, its CDPs and sensors as lamps, and the
// month so far. What is wrong now fills the top of the column; the rest stays calm.
const props = defineProps<{
  summary: SystemSummary
  info: SystemInfo | null
  status: StatusResponse | null
  /** null: not read yet, or the last read failed */
  problems: Problem[] | null
  /** since when this system hasn't been read, while the others have */
  silentSince: number | null
  matrix: MatrixResponse | null
  /** SIMOLA's time, not this screen's */
  now: number
}>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const display = useDisplayStore()
const { tt, cdpName } = useTerms(() => props.summary)

const split = computed(() => splitProblems(props.problems ?? []))
const read = computed(() => props.problems !== null && props.status !== null && props.silentSince === null)
const tone = computed(() => wallTone(split.value.now, read.value))
const first = computed(() => split.value.now[0] ?? null)
const others = computed(() => split.value.now.slice(1, 3))
const more = computed(() => split.value.now.length - 1 - others.value.length)
// Reports not sent have their own place, beside the AFTN lamp at the foot of the screen.
const quiet = computed(() => split.value.quiet.filter((p) => p.code !== 'aftn_not_sent').slice(0, 2))

const at = (v: string | number) => when(v, props.now, lc.value)
function sinceText(p: Problem): string {
  const from = typeof p.params.since === 'string' ? Date.parse(p.params.since) : NaN
  return Number.isNaN(from) ? '' : t('wall.since', { time: at(from), ago: lasted(from, props.now, t) })
}
const lastData = computed(() => props.status?.last_data_minute ?? props.summary.last_data_minute)

interface Cdp {
  code: string
  dot: string
  note: string
  tone: string
}
const cdps = computed<Cdp[]>(() =>
  (props.status?.cdps ?? []).map((c) => {
    const of = (dot: string, note = '', text = '') => ({ code: cdpName(c.code), dot, note, tone: text })
    if (c.contact?.state === 'lost' || c.data_flow === 'unknown')
      return of('border-[0.16em] border-ink-3', t('wall.unknown'), 'text-ink-3')
    if (c.data_flow === 'not_producing') return of('bg-bad', t('wall.noData'), 'text-bad')
    if (c.reachability === 'unreachable') return of('bg-warn', t('wall.unreachable'), 'text-warn')
    return of('bg-ok')
  }),
)

// UX-002: a sign beside the colour, never colour alone.
const LAMP: Record<ComponentStatus, { box: string; sign: string }> = {
  valid: { box: 'bg-sunken text-ink-2', sign: '' },
  field_missing: { box: 'bg-warn font-bold text-on-warn', sign: '!' },
  stale: { box: 'bg-warn font-bold text-on-warn', sign: '!' },
  no_data: { box: 'bg-bad font-bold text-on-bad', sign: '×' },
  not_in_service: { box: 'bg-sunken text-ink-3', sign: '–' },
  unknown: { box: 'bg-sunken text-ink-3', sign: '' },
  flagged: { box: 'bg-flag/20 font-semibold text-flag', sign: '⚑' },
}
const sites = computed(() =>
  (props.info?.sites ?? []).map((s) => {
    const live = props.status?.sites.find((x) => x.slug === s.slug)
    const comps =
      live?.components ?? s.components.map((c) => ({ type: c.type, status: 'unknown' as const, reason: '' }))
    const known = comps.some((c) => c.status !== 'unknown')
    return {
      slug: s.slug,
      name: s.name[lc.value],
      valid: known ? String(comps.filter((c) => c.status === 'valid').length) : '?',
      total: comps.length,
      comps: comps.map((c) => ({
        type: c.type,
        status: c.status,
        word: t(`status.${c.status}`),
        // why a sensor is marked; "broken" says more than "marked"
        reason: c.status === 'flagged' && 'reason' in c && c.reason ? t(`flags.reason.${c.reason}`) : '',
      })),
    }
  }),
)

const figures = computed(() => [
  { name: tt('kpi.slaShort'), pct: props.summary.sla_month.pct },
  { name: tt('kpi.olaShort'), pct: props.summary.ola_month.pct },
])
const days = computed(() =>
  props.matrix
    ? dayCells(
        props.matrix,
        props.matrix.rows.find((r) => r.kind === 'sla'),
        display.thresholds,
        new Date(props.now),
      )
    : [],
)
const monthName = computed(() =>
  new Intl.DateTimeFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', { month: 'long', timeZone: 'UTC' }).format(
    props.now,
  ),
)

const FRAME: Record<WallTone, string> = {
  ok: 'border-line',
  unread: 'border-line-strong',
  minor: 'border-warn ring-2 ring-warn',
  major: 'border-bad ring-2 ring-bad',
}
const HEAD: Record<WallTone, string> = {
  ok: 'border-b border-line',
  unread: 'border-b border-line bg-sunken',
  minor: 'bg-warn text-on-warn',
  major: 'bg-bad text-on-bad',
}

const box = ref<HTMLElement | null>(null)
const body = ref<HTMLElement | null>(null)
useFit(box, body)
</script>

<template>
  <section
    ref="box"
    class="flex min-h-0 min-w-0 flex-col overflow-hidden rounded-2xl border bg-surface"
    :class="FRAME[tone]"
    :aria-labelledby="`wall-${summary.code}`"
    :data-tone="tone"
    data-testid="wall-column"
  >
    <div
      class="wall-head flex min-h-[11.6rem] flex-col gap-[0.5em] px-[1.6rem] py-[1.2rem]"
      :class="HEAD[tone]"
    >
      <h2
        :id="`wall-${summary.code}`"
        class="flex items-center gap-[0.5em] text-[1.875em] leading-tight font-semibold"
        :class="first ? '' : 'text-ink-2'"
      >
        {{ summary.name[lc] }}
        <span
          v-if="first"
          class="ml-auto shrink-0 rounded-lg border-2 border-current px-[0.6em] py-[0.1em] text-[0.8em]"
          >{{ t(`problems.severity.${first.severity}`) }}</span
        >
      </h2>
      <template v-if="first">
        <p class="text-[2.125em] leading-[1.22] font-bold" data-testid="wall-problem">
          {{ columnMessage(first, t, lc) }}
        </p>
        <p v-if="sinceText(first)" class="num text-[1.5625em] leading-tight">{{ sinceText(first) }}</p>
        <ul v-if="others.length" class="flex flex-col gap-[0.25em] border-t border-current/40 pt-[0.5em]">
          <li
            v-for="(p, i) in others"
            :key="i"
            class="text-[1.5em] leading-tight font-semibold"
            data-testid="wall-problem"
          >
            {{ columnMessage(p, t, lc) }}
          </li>
          <li v-if="more > 0" class="text-[1.5em] leading-tight">{{ t('wall.more', { n: more }, more) }}</li>
        </ul>
      </template>
      <template v-else-if="tone === 'unread'">
        <p class="text-[2.625em] leading-[1.1] font-bold text-ink-2" data-testid="wall-state">
          ? {{ t('wall.notRead') }}
        </p>
        <p v-if="silentSince" class="num text-[1.5625em] leading-tight text-ink-2">
          {{ t('wall.notReadSince', { time: at(silentSince) }) }}
        </p>
      </template>
      <template v-else>
        <p class="text-[3.625em] leading-[1.1] font-bold text-ok" data-testid="wall-state">
          ✓ {{ t('wall.normal') }}
        </p>
        <p class="text-[1.5625em] leading-tight text-ink-2">
          {{ lastData ? t('wall.lastData', { time: at(lastData) }) : t('wall.noDataYet') }}
        </p>
      </template>
    </div>

    <div
      ref="body"
      class="wall-body flex min-h-0 flex-1 flex-col gap-[1.1rem] overflow-hidden px-[1.6rem] py-[1.1rem]"
      :class="silentSince ? 'opacity-50 grayscale' : ''"
    >
      <ul class="flex flex-wrap gap-x-[1.6em] gap-y-[0.3em] text-[1.6875em] leading-tight font-medium">
        <li v-for="c in cdps" :key="c.code" class="flex items-center gap-[0.45em]" :class="c.tone">
          <i class="h-[0.75em] w-[0.75em] shrink-0 rounded-full" :class="c.dot" aria-hidden="true" />
          {{ c.code }}
          <span v-if="c.note" class="text-[0.89em] font-normal">{{ c.note }}</span>
          <span v-else class="sr-only">{{ t('cdp.flow.producing') }}</span>
        </li>
      </ul>

      <div v-for="s in sites" :key="s.slug" data-testid="wall-site">
        <h3 class="mb-[0.3em] flex items-baseline text-[1.5625em] leading-tight font-semibold">
          {{ s.name }}
          <span class="num ml-auto font-normal text-ink-3">{{ s.valid }}/{{ s.total }}</span>
        </h3>
        <ul
          class="flex flex-wrap"
          :class="sites.length === 1 ? 'gap-[0.4em] text-[1.75em]' : 'gap-[0.2em] text-[1.375em]'"
        >
          <li
            v-for="c in s.comps"
            :key="c.type"
            class="flex items-center gap-[0.28em] rounded-lg py-[0.22em] leading-tight"
            :class="[LAMP[c.status].box, sites.length === 1 ? 'px-[0.5em]' : 'px-[0.34em]']"
            :data-status="c.status"
          >
            <i
              v-if="c.status === 'valid'"
              class="h-[0.55em] w-[0.55em] rounded-full bg-ok"
              aria-hidden="true"
            />
            <i
              v-else-if="c.status === 'unknown'"
              class="h-[0.55em] w-[0.55em] rounded-full border-[0.1em] border-ink-3"
              aria-hidden="true"
            />
            <span v-else aria-hidden="true">{{ LAMP[c.status].sign }}</span>
            {{ c.type }}<span v-if="c.reason" class="text-[0.82em] font-medium">{{ c.reason }}</span>
            <span v-else class="sr-only">{{ c.word }}</span>
          </li>
        </ul>
      </div>

      <div class="mt-auto flex flex-col gap-[1rem]">
        <ul v-if="quiet.length" class="flex flex-col gap-[0.4em] text-[1.5em] leading-tight text-warn">
          <li v-for="(p, i) in quiet" :key="i" class="flex items-start gap-[0.5em]" data-testid="wall-quiet">
            <span
              class="grid h-[1.25em] w-[1.25em] shrink-0 place-items-center rounded-full border-2 border-current text-[0.917em] font-bold"
              aria-hidden="true"
              >i</span
            >
            {{ columnMessage(p, t, lc) }}
          </li>
        </ul>
        <div class="border-t border-line pt-[1rem]" data-testid="wall-month">
          <dl class="mb-[0.7rem] flex flex-wrap items-baseline gap-x-[1.1em]">
            <div v-for="f in figures" :key="f.name" class="flex items-baseline gap-[0.5em]">
              <dt class="text-[1.5em] text-ink-2">{{ f.name }}</dt>
              <dd class="num text-[2.5em] leading-none font-semibold">
                {{ pct(f.pct, lc) }}<span class="text-[0.6em] text-ink-2">%</span>
              </dd>
            </div>
          </dl>
          <div
            v-if="days.length"
            class="grid gap-x-[0.25em]"
            :style="{ gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))` }"
            role="img"
            :aria-label="t('wall.strip', { name: figures[0]!.name })"
          >
            <i
              v-for="d in days"
              :key="d.day"
              class="h-[1.8em] rounded-sm"
              :class="[
                d.state === 'future' ? 'bg-empty' : LEVEL_BG[d.level],
                d.state === 'today' ? 'outline-[0.18em] outline-offset-[0.07em] outline-ink' : '',
              ]"
            />
          </div>
          <div
            v-if="days.length"
            class="num mt-[0.3em] grid gap-x-[0.18em] text-[1.375em] leading-tight whitespace-nowrap text-ink-3"
            :style="{ gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))` }"
            aria-hidden="true"
          >
            <span style="grid-column: 1">1</span><span style="grid-column: 10">10</span
            ><span style="grid-column: 20">20</span>
            <span class="justify-self-end" style="grid-column: 24 / -1"
              >{{ days.length }} {{ monthName }}</span
            >
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
