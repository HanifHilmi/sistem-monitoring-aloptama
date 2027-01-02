<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { api } from '@/api/client'
import type { MatrixResponse, NetworkResponse, ReportEntry, StatusResponse, SystemSummary } from '@/api/types'
import SimolaMark from '@/components/SimolaMark.vue'
import WallColumn from '@/components/wall/WallColumn.vue'
import { useLoader } from '@/composables/useLoader'
import { usePolling } from '@/composables/usePolling'
import type { Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { useDisplayStore } from '@/stores/display'
import { useLiveStore } from '@/stores/live'
import { clock, when } from '@/utils/network'
import { periodContaining } from '@/utils/time'
import {
  clockOffset,
  lamps,
  lasted,
  LINES_OLD_MS,
  metarLine,
  OLD_MS,
  RENEW_MS,
  splitProblems,
  wallColumns,
  wallTone,
  type LampTone,
} from '@/utils/wall'

// The wall screen (FR-DSH-015): every system on one screen that is read from across the room and that nobody touches.
// Each system keeps its place; only what is wrong now has colour. Without a sign-in it shows what the public may see;
// signed in, the newest METARs and the station's network lines stand at the foot.
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const auth = useAuthStore()
const display = useDisplayStore()
const live = useLiveStore()

// ---- time: SIMOLA's, whatever this screen's own clock says
const own = ref(Date.now())
const offset = ref(0)
const now = computed(() => own.value + offset.value)
watch(
  () => live.updatedAt,
  (at) => {
    if (at && live.status) offset.value = clockOffset(live.status.generated_at, at.getTime())
  },
  { immediate: true },
)
const started = Date.now()
let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => (timer = setInterval(tick, 1000)))
onUnmounted(() => clearInterval(timer))
function tick() {
  own.value = Date.now()
  if (own.value - started > RENEW_MS) void renew()
}
let renewing = false
/** Starts the page afresh, only once SIMOLA has answered: a screen must never end on the browser's own error page. */
async function renew() {
  if (renewing || lost.value) return
  renewing = true
  const ok = await fetch(location.pathname, { method: 'HEAD', cache: 'no-store' }).then(
    (r) => r.ok && !r.redirected,
    () => false,
  )
  if (ok) location.reload()
  else setTimeout(() => (renewing = false), 10 * 60_000)
}
const dayName = computed(() =>
  new Intl.DateTimeFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', { weekday: 'long', timeZone: 'UTC' }).format(
    now.value,
  ),
)
const date = computed(() =>
  new Intl.DateTimeFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(now.value),
)

// ---- what is shown
const systems = useLoader<SystemSummary[]>(() => api.systems())
usePolling(() => systems.load({ silent: true }), 60_000)
const list = computed(() => systems.data.value ?? [])

const months = shallowRef<Record<string, MatrixResponse>>({})
async function loadMonths() {
  const p = periodContaining('month', new Date(now.value))
  const got = await Promise.all(
    list.value.map((s) => api.matrix(s.code, p.from, p.to, 'day').catch(() => null)),
  )
  // a failed read keeps what was known
  months.value = {
    ...months.value,
    ...Object.fromEntries(list.value.flatMap((s, i) => (got[i] ? [[s.code, got[i]]] : []))),
  }
}
usePolling(() => void loadMonths(), 300_000)
watch(
  () => list.value.map((s) => s.code).join(),
  () => void loadMonths(),
)

// The app shell reads every system's status and problems each 30 s. A failed read leaves no status there; this screen
// keeps the last one and says since when it's old.
const seen = shallowRef<Record<string, StatusResponse>>({})
watch(
  () => list.value.map((s) => live.statusFor(s.code)),
  (got) => {
    const fresh = got.flatMap((st, i) => (st ? [[list.value[i]!.code, st] as const] : []))
    if (fresh.length) seen.value = { ...seen.value, ...Object.fromEntries(fresh) }
  },
  { immediate: true },
)
// When each system's problems were last read (SIMOLA's time): every read hands over a new list.
const problemsRead = shallowRef<Record<string, number>>({})
watch(
  () => list.value.map((s) => live.problemsFor(s.code)),
  (got, was) => {
    const fresh = got.flatMap((l, i) =>
      l && l !== was?.[i] ? [[list.value[i]!.code, now.value] as const] : [],
    )
    if (fresh.length) problemsRead.value = { ...problemsRead.value, ...Object.fromEntries(fresh) }
  },
  { immediate: true },
)
const lost = computed(() => {
  const last = live.updatedAt?.getTime() ?? null
  if (last === null) return live.error ? { since: null } : null
  return own.value - last > OLD_MS ? { since: last + offset.value } : null
})
function silentSince(code: string): number | null {
  const st = seen.value[code]
  if (lost.value || !st) return null // the banner says it for all of them
  const at = Math.min(Date.parse(st.generated_at), problemsRead.value[code] ?? Infinity)
  return now.value - at > OLD_MS ? at : null
}

// ---- all of it together: the counter at the top
const wrong = computed(() => splitProblems(live.allProblems).now)
const unread = computed(() =>
  list.value.some((s) => live.problemsFor(s.code) === null || silentSince(s.code) !== null),
)
const total = computed(() => wallTone(wrong.value, !unread.value))
const TOTAL = {
  ok: 'bg-ok/15 text-ok',
  unread: 'bg-sunken text-ink-2',
  minor: 'bg-warn text-on-warn',
  major: 'bg-bad text-on-bad',
} as const

// ---- the foot, for signed-in users
const net = useLoader<NetworkResponse>(() => api.network('24h'))
const metars = shallowRef<{ code: string; station: string; newest: ReportEntry | null }[]>([])
async function loadFoot() {
  if (!auth.canView) return
  await Promise.all([
    net.load({ silent: true }),
    Promise.all(
      list.value
        .filter((s) => s.icao && display.systems[s.code]?.logs !== false)
        .map(async (s) => ({
          code: s.code,
          station: s.icao!,
          newest: await api.latestReports(s.code).then(
            (r) => r.metar[0] ?? null,
            () => metars.value.find((m) => m.code === s.code)?.newest ?? null,
          ),
        })),
    ).then((got) => (metars.value = got)),
  ])
  // The sign-in ran out: show what the public sees rather than old figures.
  if (net.error.value === 'not_authenticated') await auth.load(true)
}
usePolling(() => void loadFoot(), 60_000)
watch([() => auth.canView, () => list.value.length], () => void loadFoot())
const foot = computed(() => {
  if (!auth.canView) return null
  const read = net.updatedAt.value?.getTime() ?? 0
  return {
    metars: metars.value.flatMap((m) => {
      const line = metarLine(m.newest, now.value)
      if (!line) return []
      const ago = lasted(Date.parse(m.newest!.logged_at), now.value, t)
      return line.late
        ? [
            {
              code: m.code,
              late: true,
              text: t('wall.lateMetar', {
                kind: m.newest!.kind, // the last one may be a SPECI
                station: m.station,
                time: when(m.newest!.logged_at, now.value, lc.value),
                ago,
              }),
            },
          ]
        : [{ code: m.code, late: false, text: line.text }]
    }),
    lamps: lamps(net.data.value, live.allProblems, own.value - read < LINES_OLD_MS),
  }
})
const DOT: Record<LampTone, string> = {
  ok: 'bg-ok',
  warn: 'bg-warn',
  bad: 'bg-on-bad',
  unknown: 'border-[0.14em] border-ink-3',
}
const LAMP_TEXT: Record<LampTone, string> = {
  ok: '',
  warn: 'text-warn',
  bad: 'rounded-lg bg-bad px-[0.6em] py-[0.25em] font-bold text-on-bad',
  unknown: 'text-ink-3',
}
const grid = computed(() => wallColumns(list.value.map((s) => display.systems[s.code]?.sites.length ?? 1)))
</script>

<template>
  <div class="wall-page flex flex-col bg-bg" data-testid="wall">
    <header class="wall-bar flex items-center border-b border-line bg-surface py-[1.1rem]">
      <RouterLink to="/" class="flex shrink-0 items-center gap-[1.5rem]">
        <SimolaMark class="h-[2.6rem] w-auto text-accent" />
        <h1 class="text-[2.125rem] font-bold tracking-tight">
          SIMOLA<span class="sr-only"> · {{ t('wall.title') }}</span>
        </h1>
      </RouterLink>
      <p
        v-if="list.length"
        class="rounded-xl px-[1.3rem] py-[0.55rem] text-[1.75rem] leading-tight font-semibold"
        :class="[TOTAL[total], lost ? 'opacity-50 grayscale' : '']"
        role="status"
        data-testid="wall-total"
      >
        {{
          wrong.length
            ? t('wall.problems', { n: wrong.length }, wrong.length)
            : unread
              ? t('wall.notRead')
              : `✓ ${t('wall.allNormal')}`
        }}
      </p>
      <p class="ml-auto flex items-center gap-[1.75rem]" data-testid="wall-clock">
        <span class="wall-date text-[1.625rem] leading-[1.35] text-ink-2">{{ dayName }}<br />{{ date }}</span>
        <span class="wall-time num leading-none font-semibold"
          >{{ clock(now) }}<span class="ml-[0.18em] text-[0.45em] text-ink-2">UTC</span></span
        >
      </p>
    </header>

    <div
      v-if="lost"
      class="flex items-center gap-[1.5rem] bg-warn px-[2.25rem] py-[1.35rem] text-on-warn"
      role="alert"
      data-testid="wall-lost"
    >
      <span class="text-[3.25rem] leading-none font-bold" aria-hidden="true">!</span>
      <div>
        <p class="text-[2.25rem] leading-tight font-bold">
          {{ lost.since === null ? t('wall.never') : t('wall.lost', { time: when(lost.since, now, lc) }) }}
        </p>
        <p class="mt-[0.25rem] text-[1.6875rem] leading-tight">
          {{
            lost.since === null
              ? t('wall.neverNote')
              : t('wall.lostNote', { ago: lasted(lost.since, now, t) })
          }}
        </p>
      </div>
    </div>

    <div
      class="wall-grid grid min-h-0 flex-1 gap-[1.4rem] px-[2.25rem] py-[1.4rem]"
      :class="lost ? 'opacity-50 grayscale' : ''"
      :style="{ '--wall-columns': grid }"
    >
      <WallColumn
        v-for="s in list"
        :key="s.code"
        :summary="s"
        :info="display.systems[s.code] ?? null"
        :status="seen[s.code] ?? null"
        :problems="live.problemsFor(s.code)"
        :silent-since="silentSince(s.code)"
        :matrix="months[s.code] ?? null"
        :now="now"
      />
    </div>

    <footer
      v-if="foot && !lost && (foot.metars.length || foot.lamps.length)"
      class="wall-foot flex gap-x-[2rem] gap-y-[0.8rem] border-t border-line bg-surface px-[2.25rem] py-[0.9rem] text-[1.5625rem] leading-tight"
      data-testid="wall-foot"
    >
      <div class="wall-metars flex-1">
        <p
          v-for="m in foot.metars"
          :key="m.code"
          class="num leading-[1.28]"
          :class="m.late ? 'text-warn' : ''"
          data-testid="wall-metar"
        >
          {{ m.text }}
        </p>
      </div>
      <ul class="wall-lamps flex flex-wrap items-center gap-x-[1.6rem] gap-y-[0.5rem]">
        <li
          v-for="l in foot.lamps"
          :key="l.key"
          class="flex items-center gap-[0.4em] whitespace-nowrap"
          :class="LAMP_TEXT[l.tone]"
          :data-tone="l.tone"
          data-testid="wall-lamp"
        >
          <span v-if="l.tone === 'bad'" aria-hidden="true">×</span>
          <i v-else class="h-[0.8em] w-[0.8em] rounded-full" :class="DOT[l.tone]" aria-hidden="true" />
          {{ t(`wall.${l.key}`) }}
          <template v-if="l.tone === 'bad'">{{
            t(l.key === 'aftn' ? 'wall.aftnStopped' : 'wall.down')
          }}</template>
          <template v-else-if="l.unsent">· {{ t('wall.notSent', { n: l.unsent }, l.unsent) }}</template>
          <span v-else-if="l.tone === 'unknown'" class="sr-only">{{ t('wall.notMeasured') }}</span>
        </li>
      </ul>
    </footer>
  </div>
</template>
