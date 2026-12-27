<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import DriftPanel from '@/components/DriftPanel.vue'
import { useLoader } from '@/composables/useLoader'
import { usePolling } from '@/composables/usePolling'
import type { Locale } from '@/i18n'
import { int, num } from '@/utils/format'
import { formatUtc } from '@/utils/time'
import { duration } from '@/utils/weather'

// Viewer-level diagnostics (FR-ADM-004). Protected by Cloudflare Access until accounts exist (R2).
/** A file reader of one CDP: alarms (R3.1) or reports (R3.2). */
interface FileSource {
  cdp: string | null
  available: boolean
  lag_min: number | null
  last_record_time: string | null
  parse_warnings: number
  path: string | null
  last_error: string | null
}
interface Health {
  version: string
  environment: string
  probe_method: string
  workers: { worker: string; version: string; leader: boolean; last_beat: string }[]
  database: { size_bytes: number }
  backups: { started_at: string; ok: boolean | null; size_bytes: number | null; message: string | null }[]
  jobs: {
    id: number
    type: string
    status: string
    progress: number
    message: string | null
    created_at: string
  }[]
  systems: {
    code: string
    ingestion: {
      cdp: string | null
      available: boolean
      lag_min: number | null
      last_record_time: string | null
      parse_warnings: number
      oldest_file_date: string | null
      path: string | null
      last_error: string | null
    }[]
    /** the alarm (R3.1) and report (R3.2) file readers; absent on an older API */
    alarm_files?: FileSource[]
    report_files?: FileSource[]
    /** the AFTN log reader (R3.12); absent on an older API */
    aftn_files?: FileSource[]
    /** a fetched system's AWOS web page (WIDB, FR-ING-016): the last successful fetch and its age */
    fetch?: FileSource[]
    cdps: {
      code: string
      data_flow: string
      reachability: string
      rtt_ms: number | null
      address: string | null
    }[]
  }[]
}

const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const loader = useLoader<Health>(async () => (await api.internalHealth()) as unknown as Health)
usePolling(() => loader.load({ silent: loader.data.value !== null }), 30_000)
const mb = (b: number | null | undefined) => (b == null ? '—' : `${num(b / 1_048_576, lc.value)} MB`)

// ---- feeds (UX-013): one strip per feed, the time since its newest record on a log scale, and a read-out card ----
type Kind = 'data' | 'alarm' | 'report' | 'aftn' | 'fetch'
interface Feed {
  key: string
  kind: Kind
  src: FileSource & { oldest_file_date?: string | null }
}
type System = Health['systems'][number]
const feedsOf = (s: System): Feed[] => [
  ...s.ingestion.map((src) => ({ key: `data:${src.cdp}`, kind: 'data' as const, src })),
  ...(s.alarm_files ?? []).map((src) => ({ key: `alarm:${src.cdp}`, kind: 'alarm' as const, src })),
  ...(s.report_files ?? []).map((src) => ({ key: `report:${src.cdp}`, kind: 'report' as const, src })),
  ...(s.aftn_files ?? []).map((src) => ({ key: `aftn:${src.cdp}`, kind: 'aftn' as const, src })),
  ...(s.fetch ?? []).map((src) => ({ key: `fetch:${src.cdp}`, kind: 'fetch' as const, src })),
]
const LABEL: Record<Kind, string> = {
  data: 'health.feeds.kind.data',
  alarm: 'health.alarmFiles',
  report: 'health.reportFiles',
  aftn: 'health.aftnFiles',
  fetch: 'health.feeds.kind.fetch',
}
const LAST: Record<Kind, string> = {
  data: 'health.lastRecord',
  alarm: 'health.lastAlarm',
  report: 'health.lastReport',
  aftn: 'health.lastAftn',
  fetch: 'health.lastFetch',
}
/** Minute data counts as stopped after this many minutes (the Problems panel's default, FR-DSH-010). */
const STOPPED_MIN = 2
const behind = (f: Feed) => f.kind === 'data' && f.src.available && (f.src.lag_min ?? 0) > STOPPED_MIN
const state = (f: Feed) =>
  !f.src.available
    ? { mark: '✕', word: t('health.feeds.unavailable'), tone: 'text-bad' }
    : behind(f)
      ? { mark: '!', word: t('health.feeds.behind'), tone: 'text-warn' }
      : { mark: '✓', word: t('health.available'), tone: 'text-ok' }
// a log scale from half a minute to a day: a minute's lag and a day's both stay readable
const LO = 0.5
const HI = 1440
const x = (min: number) =>
  Math.min(1, Math.max(0, Math.log(Math.max(min, LO) / LO) / Math.log(HI / LO))) * 100
const TICKS = [1, 2, 10, 60, 1440]
function lagText(min: number | null): string {
  if (min === null) return '—'
  if (min < 1) return t('health.feeds.underMinute')
  if (min < 60) return t('common.durM', { m: Math.round(min) })
  if (min < 1440) return duration(Math.round(min), t)
  return t('common.durD', { d: Math.round(min / 1440) })
}
const hover = ref<Record<string, string | null>>({})
const picked = ref<Record<string, string | null>>({})
/** By default the card reads out the feed most in need of a look: not available, an error, then the most behind. */
function worst(list: Feed[]): Feed | null {
  return (
    list.find((f) => !f.src.available) ??
    list.find((f) => f.src.last_error) ??
    list.find(behind) ??
    list[0] ??
    null
  )
}
function focusOf(s: System): Feed | null {
  const list = feedsOf(s)
  const key = hover.value[s.code] ?? picked.value[s.code]
  return list.find((f) => f.key === key) ?? worst(list)
}
const pick = (s: System, f: Feed) =>
  (picked.value = { ...picked.value, [s.code]: picked.value[s.code] === f.key ? null : f.key })
const setHover = (s: System, f: Feed | null) => (hover.value = { ...hover.value, [s.code]: f?.key ?? null })
</script>

<template>
  <div class="flex flex-col gap-4">
    <header>
      <h1 class="text-lg font-semibold">{{ t('health.title') }}</h1>
      <p class="text-[0.6875rem] text-ink-3">{{ t('health.restricted') }}</p>
    </header>
    <p v-if="loader.error.value" class="text-sm text-warn" role="alert">{{ t('common.error') }}</p>
    <template v-if="loader.data.value">
      <dl
        class="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-4"
      >
        <div class="bg-surface p-3">
          <dt class="eyebrow">{{ t('health.version') }}</dt>
          <dd class="num mt-1 truncate text-sm">{{ loader.data.value.version }}</dd>
        </div>
        <div class="bg-surface p-3">
          <dt class="eyebrow">{{ t('health.environment') }}</dt>
          <dd class="mt-1 text-sm">{{ loader.data.value.environment }}</dd>
        </div>
        <div class="bg-surface p-3">
          <dt class="eyebrow">{{ t('health.database') }}</dt>
          <dd class="num mt-1 text-sm">{{ mb(loader.data.value.database.size_bytes) }}</dd>
        </div>
        <div class="bg-surface p-3">
          <dt class="eyebrow">{{ t('health.probeMethod') }}</dt>
          <dd class="num mt-1 text-sm">{{ loader.data.value.probe_method }}</dd>
        </div>
      </dl>

      <section
        v-for="s in loader.data.value.systems"
        :key="s.code"
        class="rounded-lg border border-line bg-surface"
      >
        <h2 class="eyebrow border-b border-line px-3 py-2">{{ s.code }} · {{ t('health.ingestion') }}</h2>
        <!-- one strip per feed, the time since its newest record on a log scale (UX-013) -->
        <div class="px-3 py-2.5" :data-testid="`health-feeds-${s.code}`" @mouseleave="setHover(s, null)">
          <p class="mb-2 text-[0.6875rem] text-ink-3">{{ t('health.feeds.hint', { n: STOPPED_MIN }) }}</p>
          <div class="feed text-[0.6875rem] text-ink-3" aria-hidden="true">
            <span class="max-sm:hidden" />
            <span class="max-sm:hidden" />
            <span class="relative h-3.5 max-sm:col-span-full">
              <span
                v-for="tk in TICKS"
                :key="tk"
                class="num absolute whitespace-nowrap"
                :class="[
                  tk === 1440 ? '-translate-x-full' : '-translate-x-1/2',
                  tk === 1 ? 'max-sm:hidden' : '',
                ]"
                :style="{ left: `${x(tk)}%` }"
                >{{ lagText(tk) }}</span
              >
            </span>
            <span class="text-right max-sm:hidden">{{ t('health.lastRecord') }}</span>
          </div>
          <button
            v-for="f in feedsOf(s)"
            :key="f.key"
            type="button"
            class="feed w-full rounded px-1 py-1.5 text-left text-xs"
            :class="focusOf(s)?.key === f.key ? 'bg-accent-soft' : 'hover:bg-sunken'"
            :aria-pressed="picked[s.code] === f.key"
            :data-testid="`health-feed-${f.key}`"
            @mouseenter="setHover(s, f)"
            @focus="setHover(s, f)"
            @blur="setHover(s, null)"
            @click="pick(s, f)"
          >
            <span class="flex min-w-0 items-center gap-1.5">
              <span class="truncate">{{ t(LABEL[f.kind]) }}</span>
              <span class="num shrink-0 text-ink-3">{{ f.src.cdp }}</span>
              <span
                v-if="f.src.parse_warnings"
                class="num shrink-0 rounded border border-warn/60 px-1 text-[0.6875rem] text-ink-2"
                :title="t('health.feeds.warnings', { n: f.src.parse_warnings }, f.src.parse_warnings)"
                >! {{ int(f.src.parse_warnings, lc) }}</span
              >
              <span
                v-if="f.src.last_error"
                class="shrink-0 rounded border border-bad/60 px-1 text-[0.6875rem] text-bad"
                >✕ {{ t('health.feeds.errorMark') }}</span
              >
            </span>
            <span class="whitespace-nowrap" :class="state(f).tone"
              >{{ state(f).mark }} {{ state(f).word }}</span
            >
            <span class="relative h-4 rounded-[2px] bg-sunken max-sm:col-span-full">
              <span
                v-if="f.kind === 'data'"
                class="absolute inset-y-0 border-l border-dashed border-ink-3"
                :style="{ left: `${x(STOPPED_MIN)}%` }"
              />
              <span
                v-if="f.src.lag_min !== null"
                class="absolute inset-y-0.5 left-0 rounded-[2px]"
                :class="!f.src.available ? 'bg-bad/70' : behind(f) ? 'bg-warn' : 'bg-ink-3'"
                :style="{ width: `max(3px, ${x(f.src.lag_min)}%)` }"
              />
              <span
                class="num absolute top-1/2 -translate-y-1/2 px-1 text-[0.6875rem] whitespace-nowrap"
                :class="(f.src.lag_min ?? 0) > 400 ? '-translate-x-full text-surface' : 'text-ink-2'"
                :style="{ left: `${f.src.lag_min === null ? 0 : x(f.src.lag_min)}%` }"
                >{{ lagText(f.src.lag_min) }}</span
              >
            </span>
            <span class="num text-right text-[0.6875rem] text-ink-3 max-sm:hidden">{{
              formatUtc(f.src.last_record_time)
            }}</span>
          </button>
          <p v-if="!feedsOf(s).length" class="text-xs text-ink-3">{{ t('health.feeds.none') }}</p>

          <!-- the read-out: the feed pointed at, or selected, or the one most in need of a look -->
          <div
            v-for="f in focusOf(s) ? [focusOf(s)!] : []"
            :key="f.key"
            class="mt-2 rounded-md border border-line bg-sunken/60 px-3 py-2.5 text-xs"
            aria-live="polite"
            :data-testid="`health-card-${s.code}`"
          >
            <p class="flex flex-wrap items-baseline gap-x-2 text-sm">
              <span class="font-medium">{{ t(LABEL[f.kind]) }}</span>
              <span class="num text-ink-2">{{ f.src.cdp }}</span>
              <span class="text-xs" :class="state(f).tone">{{ state(f).mark }} {{ state(f).word }}</span>
              <span v-if="picked[s.code] === f.key" class="text-[0.6875rem] text-accent">{{
                t('day.lanes.pinned')
              }}</span>
            </p>
            <dl class="mt-1.5 grid grid-cols-2 gap-x-4 gap-y-1.5 sm:grid-cols-4">
              <div>
                <dt class="text-[0.6875rem] text-ink-3">{{ t(LAST[f.kind]) }}</dt>
                <dd class="num">{{ formatUtc(f.src.last_record_time) }}</dd>
              </div>
              <div>
                <dt class="text-[0.6875rem] text-ink-3">{{ t('health.lag') }}</dt>
                <dd class="num">{{ lagText(f.src.lag_min) }}</dd>
              </div>
              <div>
                <dt class="text-[0.6875rem] text-ink-3">{{ t('health.parseWarnings') }}</dt>
                <dd class="num" :class="f.src.parse_warnings ? 'text-warn' : ''">
                  {{ int(f.src.parse_warnings, lc) }}
                </dd>
              </div>
              <div v-if="f.kind === 'data'">
                <dt class="text-[0.6875rem] text-ink-3">{{ t('health.oldestFile') }}</dt>
                <dd class="num">{{ f.src.oldest_file_date ?? '—' }}</dd>
              </div>
            </dl>
            <p class="mt-1.5 text-ink-3">
              {{ t('health.path') }}: <span class="num break-all text-ink-2">{{ f.src.path ?? '—' }}</span>
            </p>
            <p v-if="f.src.last_error" class="mt-1 text-bad" role="status">
              {{ t('health.feeds.error') }}: <span class="num break-all">{{ f.src.last_error }}</span>
            </p>
          </div>
        </div>
        <DriftPanel :code="s.code" />
        <h3 class="eyebrow border-t border-line px-3 py-2">{{ t('health.cdps') }}</h3>
        <ul class="num px-3 pb-3 text-xs">
          <li v-for="c in s.cdps" :key="c.code">
            {{ c.code }} · {{ c.address ?? '—' }} · {{ t(`cdp.flow.${c.data_flow}`) }} ·
            {{ t(`cdp.reach.${c.reachability}`) }}
            <span v-if="c.rtt_ms !== null" class="text-ink-3">· {{ num(c.rtt_ms, lc) }} ms</span>
          </li>
        </ul>
      </section>

      <div class="grid gap-4 md:grid-cols-3">
        <section class="rounded-lg border border-line bg-surface p-3">
          <h2 class="eyebrow mb-2">{{ t('health.workers') }}</h2>
          <ul class="text-xs">
            <li v-for="w in loader.data.value.workers" :key="w.worker" class="num">
              {{ w.worker }} · {{ w.leader ? t('health.leader') : '—' }} ·
              {{ formatUtc(w.last_beat, { seconds: true }) }}
            </li>
          </ul>
        </section>
        <section class="rounded-lg border border-line bg-surface p-3">
          <h2 class="eyebrow mb-2">{{ t('health.backups') }}</h2>
          <p v-if="!loader.data.value.backups.length" class="text-xs text-ink-3">
            {{ t('health.noBackups') }}
          </p>
          <ul class="text-xs">
            <li
              v-for="b in loader.data.value.backups"
              :key="b.started_at"
              :class="b.ok ? '' : 'text-bad'"
              class="num"
            >
              {{ formatUtc(b.started_at) }} · {{ b.ok ? '✓' : '✕' }} · {{ mb(b.size_bytes) }}
            </li>
          </ul>
        </section>
        <section class="rounded-lg border border-line bg-surface p-3">
          <h2 class="eyebrow mb-2">{{ t('health.jobs') }}</h2>
          <p v-if="!loader.data.value.jobs.length" class="text-xs text-ink-3">{{ t('health.noJobs') }}</p>
          <ul class="flex flex-col gap-1 text-xs">
            <li v-for="j in loader.data.value.jobs" :key="j.id">
              <span class="num">#{{ j.id }}</span> {{ j.type }} · {{ j.status }} ·
              {{ Math.round(j.progress * 100) }} %
              <span v-if="j.message" class="block truncate text-[0.6875rem] text-ink-3">{{ j.message }}</span>
            </li>
          </ul>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
/* a feed's strip: name, state, the time since its newest record, the newest record's time; on phones the bar
   takes a line of its own */
.feed {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  column-gap: 0.75rem;
  row-gap: 0.25rem;
}
@media (width >= 40rem) {
  .feed {
    grid-template-columns: minmax(8rem, 13rem) 8.5rem minmax(0, 1fr) 9.5rem;
  }
}
</style>
