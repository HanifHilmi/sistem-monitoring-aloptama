<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { api } from '@/api/client'
import type { ComponentStatus, MatrixResponse, MatrixRow } from '@/api/types'
import { useFit } from '@/composables/useFit'
import { useLoader } from '@/composables/useLoader'
import { usePolling } from '@/composables/usePolling'
import { useTerms } from '@/composables/useTerms'
import { useWallClock } from '@/composables/useWallClock'
import { useWallReads } from '@/composables/useWallReads'
import type { Locale } from '@/i18n'
import { useDisplayStore } from '@/stores/display'
import { useLiveStore } from '@/stores/live'
import { figureLevel, int, LEVEL_BG, LEVEL_TEXT, matrixLost, pct } from '@/utils/format'
import { clock, when } from '@/utils/network'
import { dayCells } from '@/utils/overview'
import { boardPath } from '@/utils/paths'
import { componentCount } from '@/utils/systemTone'
import { periodContaining } from '@/utils/time'
import {
  boardSizes,
  cdpState,
  columnMessage,
  lasted,
  LAMP_SIGN,
  sinceOf,
  splitProblems,
  wallTone,
  type CdpState,
  type WallTone,
} from '@/utils/wall'

// One system's month on a wall screen (FR-DSH-015): a line per component with its state now, its days and its figure.
// The band under the head is calm while all is well and filled with colour when something is wrong now.
const props = defineProps<{ code: string }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const tag = computed(() => (lc.value === 'id' ? 'id-ID' : 'en-GB'))
const display = useDisplayStore()
const live = useLiveStore()
const info = computed(() => display.systems[props.code] ?? null)
const { tt, cdpName } = useTerms(() => info.value)
const { own, offset, now, lost } = useWallClock()
const { seen, silentSince } = useWallReads(() => [props.code], now, lost)

// ---- the month, by SIMOLA's clock; read once a minute
const MONTH_OLD_MS = 5 * 60_000
const month = useLoader<MatrixResponse>(() => {
  const p = periodContaining('month', new Date(now.value))
  return api.matrix(props.code, p.from, p.to, 'day')
})
usePolling(() => void month.load({ silent: true }), 60_000)
watch(
  () => new Date(now.value).getUTCMonth(),
  () => void month.load({ silent: true }),
)
const matrix = computed(() => month.data.value)
/** Since when the month's figures couldn't be read again, while the rest of the screen still is. */
const monthOld = computed(() => {
  const read = month.updatedAt.value?.getTime()
  return read && !lost.value && own.value - read > MONTH_OLD_MS ? read + offset.value : null
})
const monthName = computed(() =>
  new Intl.DateTimeFormat(tag.value, { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(
    matrix.value ? Date.parse(matrix.value.period.from) : now.value,
  ),
)
const date = computed(() =>
  new Intl.DateTimeFormat(tag.value, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    timeZone: 'UTC',
  }).format(now.value),
)

// ---- now
const status = computed(() => seen.value[props.code] ?? null)
const problems = computed(() => live.problemsFor(props.code))
const split = computed(() => splitProblems(problems.value ?? []))
const silent = computed(() => silentSince(props.code))
const tone = computed<WallTone | 'lost'>(() =>
  lost.value
    ? 'lost'
    : wallTone(split.value.now, problems.value !== null && status.value !== null && silent.value === null),
)
const at = (v: string | number) => when(v, now.value, lc.value)
/** What the band says: the words, and what stands smaller beside them. */
const band = computed<{ text: string; note: string }>(() => {
  const first = split.value.now[0]
  if (lost.value)
    return lost.value.since === null
      ? { text: `! ${t('wall.never')}`, note: t('wall.neverNote') }
      : {
          text: `! ${t('wall.lost', { time: at(lost.value.since) })}`,
          note: t('wall.lostNote', { ago: lasted(lost.value.since, now.value, t) }),
        }
  if (first) {
    const since = sinceOf(first)
    return {
      text: columnMessage(first, t, lc.value),
      note: since === null ? '' : t('wall.since', { time: at(since), ago: lasted(since, now.value, t) }),
    }
  }
  if (tone.value === 'unread')
    return {
      text: `? ${t('wall.notRead')}`,
      note: silent.value ? t('wall.notReadSince', { time: at(silent.value) }) : '',
    }
  const last = status.value?.last_data_minute
  return {
    text: `✓ ${t('wall.normal')}`,
    note: last ? t('wall.lastData', { time: at(last) }) : t('wall.noDataYet'),
  }
})
const more = computed(() => split.value.now.length - 1)
// Paperwork and what is over by now: one small line, only while there's nothing worse to say.
const quiet = computed(() => (tone.value === 'ok' ? split.value.quiet[0] : undefined))
const count = computed(() => componentCount(status.value))
const counted = computed(
  () => !!status.value && status.value.sites.some((s) => s.components.some((c) => c.status !== 'unknown')),
)
const BAND: Record<WallTone | 'lost', string> = {
  ok: 'border-line bg-surface text-ink-2',
  unread: 'border-line-strong bg-sunken text-ink-2',
  minor: 'border-warn bg-warn text-on-warn',
  major: 'border-bad bg-bad text-on-bad',
  lost: 'border-warn bg-warn text-on-warn',
}

// ---- the lines
interface Mark {
  sign: string
  text: string
  word: string
}
// UX-002: a sign beside the colour, never colour alone. Calm while valid.
const MARK: Record<ComponentStatus, string> = {
  valid: 'text-ink-2',
  field_missing: 'font-bold text-warn',
  stale: 'font-bold text-warn',
  no_data: 'font-bold text-bad',
  not_in_service: 'text-ink-3',
  unknown: 'text-ink-3',
  flagged: 'font-semibold text-flag',
}
const CDP_MARK: Record<CdpState, ComponentStatus> = {
  ok: 'valid',
  unknown: 'unknown',
  no_data: 'no_data',
  unreachable: 'stale',
}
const CDP_WORD: Record<CdpState, string> = {
  ok: 'cdp.flow.producing',
  unknown: 'wall.unknown',
  no_data: 'wall.noData',
  unreachable: 'wall.unreachable',
}
const cdps = computed(() => (status.value?.cdps ?? []).map((c) => ({ code: c.code, state: cdpState(c) })))
function markOf(r: MatrixRow): Mark | null {
  const of = (s: ComponentStatus, word: string): Mark => ({ sign: LAMP_SIGN[s], text: MARK[s], word })
  if (r.kind === 'cdp') {
    const state = cdps.value.find((c) => c.code === r.cdp)?.state ?? 'unknown'
    return of(CDP_MARK[state], t(CDP_WORD[state]))
  }
  if (r.kind !== 'component') return null
  const site = status.value?.sites.find((s) => s.slug === r.site)
  const s = site?.components.find((c) => c.type === r.type)?.status ?? 'unknown'
  return of(s, t(`status.${s}`))
}
function nameOf(r: MatrixRow): string {
  if (r.kind === 'sla') return tt('kpi.slaShort')
  if (r.kind === 'ola') return tt('kpi.olaShort')
  if (r.kind === 'cdp') return cdpName(r.cdp ?? '')
  if (r.kind === 'component') return r.type ?? ''
  const site = info.value?.sites.find((s) => s.slug === r.site)?.name[lc.value] ?? ''
  // AWS Digi's one site has the system's own name, which stands above already
  return site === info.value?.name[lc.value] ? t('wall.allSensors') : site
}
const ORDER = { sla: 0, ola: 1, cdp: 2, site: 3, component: 3 } as const
const rows = computed(() => {
  const m = matrix.value
  if (!m) return []
  const level = (r: MatrixRow) => figureLevel(r.total, display.thresholds, matrixLost(m.rows, r, 'total'))
  return [...m.rows]
    .sort((a, b) => ORDER[a.kind] - ORDER[b.kind]) // the sites stay in the registry's order
    .map((r) => ({
      key: r.key,
      kind: r.kind,
      name: nameOf(r),
      mark: markOf(r),
      strong: r.kind === 'sla' || r.kind === 'ola' || r.kind === 'site',
      days: dayCells(m, r, display.thresholds, new Date(now.value)),
      pct: r.total.pct,
      tone: LEVEL_TEXT[level(r)],
      lost: r.total.pct === null ? undefined : r.total.missing, // no data yet isn't "no minute lost"
    }))
})
const figures = computed(() => rows.value.filter((r) => r.kind === 'sla' || r.kind === 'ola'))
const days = computed(() => rows.value[0]?.days ?? [])
const sites = computed(() => rows.value.filter((r) => r.kind === 'site').length)
const sizes = computed(() => boardSizes(rows.value.length, sites.value))
/** The grid's rows: the day numbers, then each line; a thin one with a rule before every site. */
const template = computed(
  () =>
    `2.125rem ${rows.value.map((r) => (r.kind === 'site' ? '0.6875rem var(--row)' : 'var(--row)')).join(' ')}`,
)
// every fifth day, where there's no room for all the numbers (an upright screen, a phone), and none beside today's
const today = computed(() => days.value.findIndex((d) => d.state === 'today'))
const milestone = (i: number) =>
  (i === 0 || (i + 1) % 5 === 0) && (today.value < 0 || Math.abs(i - today.value) > 2)

const levels = computed(() => {
  const { good, warning } = display.thresholds
  return [
    { cls: 'bg-full', label: t('board.levelFull') },
    { cls: 'bg-good', label: `≥ ${good} %` },
    { cls: 'bg-warn', label: `${warning}–${good} %` },
    { cls: 'bg-bad', label: `< ${warning} %` },
    { cls: 'bg-empty', label: t('wall.noDataYet') },
  ]
})
/** Why sensors are marked, for the purple flag. */
const reasons = computed(() => {
  const found = (status.value?.sites ?? []).flatMap((s) =>
    s.components.flatMap((c) => (c.status === 'flagged' && c.reason ? [c.reason] : [])),
  )
  return [...new Set(found)].map((r) => t(`flags.reason.${r}`)).join(', ')
})

const box = ref<HTMLElement | null>(null)
useFit(box, box)
</script>

<template>
  <div class="wall-page flex flex-col bg-bg" data-testid="wall-board">
    <header class="board-head flex items-center bg-surface">
      <div class="min-w-0">
        <h1 class="text-[2.625rem] leading-[1.1] font-bold">
          <RouterLink :to="boardPath(code)">{{ info?.name[lc] ?? '' }}</RouterLink>
        </h1>
        <p class="mt-[0.3rem] text-[1.5625rem] leading-tight text-ink-2">
          {{ monthName
          }}<span v-if="monthOld" class="text-warn" data-testid="board-month-old">
            · {{ t('wall.notReadSince', { time: at(monthOld) }) }}</span
          >
        </p>
      </div>
      <dl
        class="board-figures flex flex-wrap items-baseline gap-x-[2.75rem]"
        :class="lost || monthOld ? 'opacity-50' : ''"
      >
        <div v-for="f in figures" :key="f.key" class="flex items-baseline gap-[0.875rem]">
          <dt class="text-[1.625rem] text-ink-2">{{ f.name }}</dt>
          <dd class="board-figure num leading-none font-semibold" :class="f.tone" data-testid="board-figure">
            {{ pct(f.pct, lc)
            }}<span v-if="f.pct !== null" class="text-[0.52em] font-normal text-ink-2">%</span>
          </dd>
        </div>
      </dl>
      <p class="board-clock flex items-center gap-[1.375rem]" data-testid="wall-clock">
        <span class="board-time num leading-none font-semibold">{{ clock(now) }}</span>
        <span class="text-[1.5625rem] leading-[1.3] whitespace-nowrap text-ink-2">UTC<br />{{ date }}</span>
      </p>
    </header>

    <div
      ref="box"
      class="board-band flex shrink-0 items-center gap-[1em] overflow-hidden border-y"
      :class="BAND[tone]"
      :role="tone === 'lost' ? 'alert' : 'status'"
      :data-tone="tone"
      data-testid="board-band"
    >
      <p
        class="board-state text-[2.25em] leading-[1.15] font-bold"
        :class="tone === 'ok' ? 'text-ok' : ''"
        data-testid="board-state"
      >
        {{ band.text }}
      </p>
      <p v-if="band.note" class="text-[1.625em] leading-[1.15]">{{ band.note }}</p>
      <ul
        v-if="tone !== 'lost'"
        class="flex shrink-0 items-center gap-[1.3em] text-[1.625em] leading-tight whitespace-nowrap"
      >
        <li v-if="quiet" class="flex items-center gap-[0.4em] text-warn" data-testid="wall-quiet">
          <span
            class="grid h-[1.25em] w-[1.25em] place-items-center rounded-full border-2 border-current text-[0.85em] font-bold"
            aria-hidden="true"
            >i</span
          >
          {{ columnMessage(quiet, t, lc) }}
        </li>
        <li v-if="more > 0" class="font-bold">{{ t('wall.more', { n: more }, more) }}</li>
        <template v-if="tone === 'ok'">
          <li v-for="c in cdps" :key="c.code" class="flex items-center gap-[0.42em]">
            <i
              class="h-[0.72em] w-[0.72em] rounded-full"
              :class="c.state === 'ok' ? 'bg-ok' : 'border-[0.16em] border-ink-3'"
              aria-hidden="true"
            />{{ cdpName(c.code) }}<span class="sr-only">· {{ t(CDP_WORD[c.state]) }}</span>
          </li>
        </template>
        <li v-if="count.total">
          <span class="num">{{ counted ? count.valid : '?' }}/{{ count.total }}</span>
          {{ t('live.components') }}
        </li>
      </ul>
    </div>

    <div
      class="board-main flex min-h-0 flex-1 flex-col"
      :class="lost || silent || monthOld ? 'opacity-50 grayscale' : ''"
      data-testid="board-main"
    >
      <div
        v-if="rows.length"
        class="board-grid grid items-center"
        role="table"
        :aria-label="t('board.matrix')"
        :style="{
          '--board-text': `${sizes.text}rem`,
          '--board-row': `${sizes.row}rem`,
          '--board-lines': rows.length,
          gridTemplateRows: template,
        }"
      >
        <div role="row" class="contents text-ink-3">
          <span role="columnheader"
            ><span class="sr-only">{{ t('board.system') }}</span></span
          >
          <span role="columnheader" class="board-days board-small num">
            <span
              v-for="(d, i) in days"
              :key="d.day"
              class="board-day"
              :class="{ 'is-now': d.state === 'today', 'is-milestone': milestone(i) }"
              >{{ i + 1 }}</span
            >
          </span>
          <span role="columnheader" class="board-small text-right">%</span>
          <span role="columnheader" class="board-lost board-small text-right whitespace-nowrap">{{
            t('board.minLost')
          }}</span>
        </div>
        <template v-for="r in rows" :key="r.key">
          <i v-if="r.kind === 'site'" class="col-span-full h-px bg-line-strong" aria-hidden="true" />
          <div role="row" class="contents" data-testid="board-row">
            <span
              role="rowheader"
              class="flex items-center gap-[0.42em] pr-[0.6em] whitespace-nowrap"
              :class="[
                r.strong ? 'font-bold text-ink' : (r.mark?.text ?? ''),
                r.kind === 'component' ? 'pl-[0.55em]' : '',
              ]"
              data-testid="board-name"
            >
              <template v-if="r.mark">
                <i
                  v-if="!r.mark.sign"
                  class="h-[0.5em] w-[0.5em] shrink-0 rounded-full"
                  :class="r.mark.text === MARK.unknown ? 'border-[0.09em] border-ink-3' : 'bg-ok'"
                  aria-hidden="true"
                />
                <span v-else aria-hidden="true">{{ r.mark.sign }}</span>
              </template>
              {{ r.name }}<span v-if="r.mark" class="sr-only">· {{ r.mark.word }}</span>
            </span>
            <span role="cell" class="h-full">
              <span class="board-days h-full" role="img" :aria-label="t('wall.strip', { name: r.name })">
                <i
                  v-for="d in r.days"
                  :key="d.day"
                  class="h-full rounded-[0.25rem]"
                  :class="d.state === 'future' ? 'bg-empty' : LEVEL_BG[d.level]"
                />
              </span>
            </span>
            <span role="cell" class="num text-right font-semibold" :class="r.tone">{{ pct(r.pct, lc) }}</span>
            <span
              role="cell"
              class="board-lost num text-right"
              :class="r.lost ? 'text-ink-2' : 'text-ink-3'"
              >{{ r.lost === undefined ? '' : r.lost ? int(r.lost, lc) : '·' }}</span
            >
          </div>
        </template>
      </div>
      <p v-else-if="month.error.value && !lost" class="py-[1.5rem] text-[1.625rem] text-warn">
        {{ t('common.error') }}
      </p>

      <ul class="board-legend mt-auto flex shrink-0 items-center gap-x-[2.25rem] text-[1.375rem] text-ink-2">
        <li v-for="l in levels" :key="l.label" class="flex items-center gap-[0.5em] whitespace-nowrap">
          <i class="h-[0.9em] w-[0.9em] rounded-[0.25rem]" :class="l.cls" aria-hidden="true" />{{ l.label }}
        </li>
        <li v-if="reasons" class="ml-auto text-flag" data-testid="board-flag">
          <span aria-hidden="true">{{ LAMP_SIGN.flagged }}</span> {{ t('wall.marked', { reason: reasons }) }}
        </li>
      </ul>
    </div>
  </div>
</template>
