<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { api, ApiProblem } from '@/api/client'
import type { AgreedRule, AgreedRules, JobRow, Rule, SystemInfo } from '@/api/types'
import FieldCode from '@/components/FieldCode.vue'
import { usePolling } from '@/composables/usePolling'
import type { Locale } from '@/i18n'
import { int } from '@/utils/format'
import { ruleText } from '@/utils/rules'

// The agreed rules of a station, counted over the whole history and then turned on together (FR-DQ-010). Nothing
// changes until the Admin approves the check sheet. Counting and the check that follows are jobs, so this page may
// be closed and picks them up again.
const props = defineProps<{
  info: SystemInfo
  /** the rules as the page lists them; the bar looks again when they change */
  rules: Rule[] | null
  refresh: () => Promise<void>
}>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

interface Line extends AgreedRule {
  suspects: number
  withdrawn: number
}

const view = ref<AgreedRules | null>(null)
const reviewing = ref(false) // open the check sheet as soon as there is a count
const busy = ref(false)
const note = ref<'changed' | 'error' | null>(null)
const following = ref<JobRow | null>(null) // the detection run after turning on
const finished = ref<{ ids: number[]; ok: boolean } | null>(null)
const off = ref<string[]>([]) // sensors left out
const open = ref<string[]>([])

const going = (j: JobRow | null | undefined) => j?.status === 'queued' || j?.status === 'running'
const counting = computed(() => (going(view.value?.count) ? view.value!.count : null))

let answered = false
async function load() {
  try {
    const before = view.value?.count
    view.value = await api.agreedRules(props.info.code)
    answered = true
    if (counting.value) reviewing.value = true
    else if (going(before) && !view.value?.result) reviewing.value = false
    if (view.value?.run) following.value = view.value.run
    else if (following.value) await finish(following.value.id)
  } catch {
    /* the bar keeps what it has; the next round tries again */
  }
}
async function finish(id: number) {
  const job = await api.job(id)
  if (going(job)) return
  await props.refresh()
  const { rule_id: one, rule_ids: ids } = job.params
  finished.value = { ids: ids ?? (one === undefined ? [] : [one]), ok: job.status === 'done' }
  following.value = null
}
let tries = 5 // for the first answer; after that it looks again only while a job goes
usePolling(() => {
  if (counting.value || following.value || (!answered && tries-- > 0)) return load()
}, 2_000)
watch(
  () => props.rules,
  (_, before) => {
    if (before) void load()
  },
)

async function ask(fn: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  note.value = null
  try {
    await fn()
  } catch (e) {
    const code = e instanceof ApiProblem ? e.code : ''
    note.value = code === 'rules_changed' || code === 'nothing_waiting' ? 'changed' : 'error'
    if (note.value === 'changed') {
      reviewing.value = false
      await load()
    }
  } finally {
    busy.value = false
  }
}
const count = () =>
  ask(async () => {
    finished.value = null
    off.value = []
    view.value = await api.countAgreedRules(props.info.code)
    reviewing.value = true
  })
const turnOn = () =>
  ask(async () => {
    const types = picked.value.map((s) => s.type)
    following.value = (await api.turnOnAgreedRules(props.info.code, types, view.value!.key)).job
    reviewing.value = false
    await props.refresh()
  })

// ---- what is waiting, and what the count says about it -------------------------------------------------
const isWaiting = (r: AgreedRule) => r.action === 'on' || r.action === 'limit'
const waiting = computed(() => (view.value?.rules ?? []).filter(isWaiting))
const limits = computed(() => waiting.value.filter((r) => r.action === 'limit').length)
const ready = computed(() => {
  const n = waiting.value.length - limits.value
  if (!limits.value) return t('rules.agreed.readyAll')
  return n ? t('rules.agreed.readyLimits', { n, m: limits.value }) : t('rules.agreed.readyOld')
})
const step = computed(() => {
  if (following.value) return 'turning'
  if (counting.value) return 'counting'
  if (reviewing.value && view.value?.result && waiting.value.length) return 'review'
  return waiting.value.length ? 'closed' : null
})

/** The sensors with a waiting rule, each with its whole list, in the list's order. */
const sensors = computed(() => {
  const counted = view.value?.result?.sensors ?? []
  return [...new Set(waiting.value.map((r) => r.component_type))].map((type) => {
    const c = counted.find((x) => x.component_type === type)
    const rules = view
      .value!.rules.filter((r) => r.component_type === type)
      .map((r): Line => {
        const n = c?.rules.find((x) => x.field === r.field && x.type === r.type && x.site === r.site)
        return { ...r, suspects: n?.suspects ?? 0, withdrawn: n?.withdrawn ?? 0 }
      })
    return { type, rules, todo: rules.filter(isWaiting), marks: c?.days ?? [], minutes: c?.minutes ?? 0 }
  })
})
type Sensor = (typeof sensors.value)[number]

const picked = computed(() => sensors.value.filter((s) => !off.value.includes(s.type)))
const lines = computed(() => picked.value.flatMap((s) => s.todo))
const sum = (list: Line[], k: 'suspects' | 'withdrawn') => list.reduce((n, r) => n + r[k], 0)
const suspects = computed(() => sum(lines.value, 'suspects'))
const withdrawn = computed(() => sum(lines.value, 'withdrawn'))
const newLimits = computed(() => lines.value.filter((r) => r.action === 'limit').length)
const days = computed(() => new Set(picked.value.flatMap((s) => s.marks.map((m) => m[0]))).size)
const minutes = computed(() => picked.value.reduce((n, s) => n + s.minutes, 0))

const progress = computed(() => (counting.value ?? following.value)?.progress ?? 0)
const checked = computed(() => Math.floor(progress.value * sensors.value.length + 1e-6))
/** Suspects waiting now of the rules just turned on. */
const found = computed(() =>
  (props.rules ?? []).filter((r) => finished.value?.ids.includes(r.id)).reduce((n, r) => n + r.suspects, 0),
)

const name = (type: string) =>
  props.info.sites.flatMap((s) => s.components).find((c) => c.type === type)?.name[lc.value] ?? type
const siteName = (slug: string) => props.info.sites.find((s) => s.slug === slug)?.name[lc.value] ?? slug
const unit = (f: string) => props.info.fields[f]?.unit ?? null
const mandatory = (type: string, f: string) =>
  props.info.sites.some((s) => s.components.some((c) => c.type === type && c.mandatory.includes(f)))
const fields = (s: Sensor) =>
  [...new Set(s.rules.map((r) => r.field))].map((f) => ({
    code: f,
    rules: s.rules.filter((r) => r.field === f),
  }))
const flip = (list: string[], v: string) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v])

// ---- the strip: when the suspects lie, over the whole history -------------------------------------------
const from = computed(() => Date.parse(view.value?.result?.from ?? view.value?.from ?? ''))
const span = computed(
  () => Math.max(1, Date.parse(view.value?.result?.to ?? view.value?.to ?? '') - from.value) || 1,
)
const at = (d: string) => (100 * (Date.parse(d) - from.value)) / span.value
const most = computed(() => Math.max(1, ...sensors.value.flatMap((s) => s.marks.map((m) => m[1]))))
const height = (n: number) => 30 + 70 * Math.sqrt(n / most.value)
const tag = computed(() => (lc.value === 'id' ? 'id-ID' : 'en-GB'))
const months = computed(() => {
  const out: { x: number; label: string }[] = []
  const a = from.value
  if (Number.isNaN(a)) return out
  const every = span.value > 450 * 86_400_000 ? 4 : 2
  const d = new Date(a)
  let m = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1))
  while (m.getTime() < a + span.value) {
    out.push({
      x: at(m.toISOString()),
      label: m.toLocaleDateString(tag.value, {
        month: 'short',
        timeZone: 'UTC',
        ...(m.getUTCMonth() === 0 || !out.length ? { year: '2-digit' } : {}),
      }),
    })
    m = new Date(Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + every, 1))
  }
  return out
})
const day = (d: string) =>
  new Date(d).toLocaleDateString(tag.value, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  })
</script>

<template>
  <!-- done; what was left out stays in the bar below -->
  <div
    v-if="finished"
    class="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-lg border px-4 py-3 text-sm"
    :class="finished.ok ? 'border-ok/50 bg-ok/10' : 'border-warn/50 bg-warn/10'"
    role="status"
    data-testid="agreed-done"
  >
    <div class="min-w-60 flex-1">
      <p class="font-semibold">
        <span :class="finished.ok ? 'text-ok' : 'text-warn'" aria-hidden="true">{{
          finished.ok ? '✓' : '!'
        }}</span>
        {{
          t(
            finished.ok ? 'rules.agreed.done' : 'rules.agreed.unfinished',
            { n: finished.ids.length },
            finished.ids.length,
          )
        }}
      </p>
      <p class="text-ink-2">
        {{ finished.ok ? t('rules.agreed.doneHint', { n: found }, found) : t('rules.agreed.unfinishedHint') }}
      </p>
    </div>
    <RouterLink v-if="!finished.ok" to="/admin/jobs" class="btn">{{ t('rules.agreed.toJobs') }}</RouterLink>
    <RouterLink v-else-if="found" to="/admin/review?status=suspect" class="btn">{{
      t('rules.agreed.toQueue')
    }}</RouterLink>
  </div>

  <!-- closed: what is waiting -->
  <div
    v-if="step === 'closed'"
    class="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-lg border border-accent/40 bg-accent-soft px-4 py-3 text-sm"
    data-testid="agreed-banner"
  >
    <div class="min-w-60 flex-1">
      <p class="font-semibold">{{ t('rules.agreed.ready', { n: waiting.length }, waiting.length) }}</p>
      <p class="text-ink-2">{{ ready }} {{ t('rules.agreed.nothingYet') }}</p>
      <p v-if="note" class="text-warn" role="alert">
        {{ note === 'changed' ? t('rules.agreed.changed') : t('common.error') }}
      </p>
      <p v-else-if="view?.count && view.count.status !== 'done'" class="text-ink-2">
        {{ t('rules.agreed.stopped') }}
      </p>
    </div>
    <button type="button" class="btn btn-primary" :disabled="busy" data-testid="agreed-start" @click="count">
      {{ t('rules.agreed.start') }}
    </button>
  </div>

  <!-- counting goes sensor by sensor; the check after turning on goes month by month, all rules at once -->
  <div
    v-else-if="step === 'counting' || step === 'turning'"
    class="flex flex-col gap-3 rounded-lg border border-line bg-surface px-4 py-3 text-sm"
    aria-live="polite"
    data-testid="agreed-progress"
  >
    <div>
      <p class="font-semibold">{{ t(`rules.agreed.${step}`) }}</p>
      <p class="text-ink-2">
        {{ counting?.status === 'queued' ? t('rules.agreed.queued') : t(`rules.agreed.${step}Hint`) }}
      </p>
    </div>
    <div v-if="step === 'counting'" class="flex flex-wrap gap-x-4 gap-y-1.5 text-xs">
      <span
        v-for="(s, i) in sensors"
        :key="s.type"
        :class="i < checked ? 'text-ink-2' : i === checked ? 'font-medium text-ink' : 'text-ink-3'"
      >
        <span :class="i < checked ? 'text-ok' : i === checked ? 'text-accent' : ''" aria-hidden="true">{{
          i < checked ? '✓' : i === checked ? '●' : '○'
        }}</span>
        {{ name(s.type) }}
      </span>
    </div>
    <div class="h-1.5 overflow-hidden rounded-full bg-empty">
      <div
        class="h-full rounded-full bg-accent transition-[width]"
        :style="{ width: `${100 * progress}%` }"
      />
    </div>
  </div>

  <!-- review: what turning them on does -->
  <section
    v-else-if="step === 'review' && view?.result"
    class="overflow-hidden rounded-lg border border-accent/50 bg-surface"
    :aria-label="t('rules.agreed.title')"
    data-testid="agreed-review"
  >
    <header class="border-b border-line px-4 py-3">
      <h3 class="text-sm font-semibold">{{ t('rules.agreed.title') }}</h3>
      <p class="text-xs text-ink-3">
        {{
          t('rules.agreed.basis', {
            agreed: day(view.agreed_on),
            from: day(view.result.from),
            to: day(view.result.to),
          })
        }}
      </p>
    </header>

    <dl class="grid grid-cols-1 gap-x-6 gap-y-3 border-b border-line px-4 py-3 sm:grid-cols-3">
      <div>
        <dd class="text-2xl font-semibold">
          <span class="num">{{ int(lines.length, lc) }}</span>
        </dd>
        <dt class="text-sm">{{ t('rules.agreed.factRules', lines.length) }}</dt>
        <dd v-if="newLimits" class="text-xs text-ink-3">
          {{ t('rules.agreed.factLimits', { n: newLimits }, newLimits) }}
        </dd>
      </div>
      <div>
        <dd class="text-2xl font-semibold text-detect">
          <span class="num">{{ int(suspects, lc) }}</span>
        </dd>
        <dt class="text-sm">{{ t('rules.agreed.factSuspects', suspects) }}</dt>
        <dd class="text-xs text-ink-3">
          {{ t('rules.agreed.factDays', { n: days }, days)
          }}<template v-if="withdrawn">
            · {{ t('rules.agreed.factWithdrawn', { n: withdrawn }, withdrawn) }}</template
          >
        </dd>
      </div>
      <div>
        <dd class="text-2xl font-semibold"><span class="num">0</span></dd>
        <dt class="text-sm">{{ t('rules.agreed.factFigures') }}</dt>
        <dd class="text-xs text-ink-3">
          {{ minutes ? t('rules.agreed.factIfAll', { n: int(minutes, lc) }) : t('rules.agreed.factNone') }}
        </dd>
      </div>
    </dl>

    <ul>
      <li
        v-for="s in sensors"
        :key="s.type"
        class="border-b border-line px-4 py-2.5"
        :class="off.includes(s.type) ? 'opacity-55' : ''"
        data-testid="agreed-sensor"
      >
        <div class="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-2 sm:grid-cols-[15rem_1fr_6.5rem]">
          <span class="flex min-w-0 items-start gap-2.5">
            <input
              :checked="!off.includes(s.type)"
              type="checkbox"
              class="mt-0.5 h-4 w-4 shrink-0 accent-[var(--s-accent)]"
              :aria-label="t('rules.agreed.include', { sensor: name(s.type) })"
              @change="off = flip(off, s.type)"
            />
            <button
              type="button"
              class="min-w-0 text-left text-sm font-medium hover:underline"
              :aria-expanded="open.includes(s.type)"
              @click="open = flip(open, s.type)"
            >
              {{ name(s.type) }}
              <span class="block text-xs font-normal text-ink-3"
                >{{ t('rules.agreed.nRules', { n: s.todo.length }, s.todo.length) }}
                <span aria-hidden="true">{{ open.includes(s.type) ? '▴' : '▾' }}</span></span
              >
            </button>
          </span>
          <span
            class="relative order-last col-span-2 h-7 rounded bg-empty sm:order-none sm:col-span-1"
            role="img"
            :aria-label="t('rules.agreed.strip', { sensor: name(s.type), n: sum(s.todo, 'suspects') })"
          >
            <span
              v-for="m in months"
              :key="m.x"
              class="absolute inset-y-0 border-l border-line"
              :style="{ left: `${m.x}%` }"
            />
            <span
              v-for="[d, n] in s.marks"
              :key="d"
              class="absolute bottom-0 w-1 rounded-t-sm bg-detect"
              :style="{ left: `min(${at(d)}%, calc(100% - 4px))`, height: `${height(n)}%` }"
              :title="`${day(d)} · ${t('detections.chipSuspect', { n }, n)}`"
            />
          </span>
          <span class="text-right text-xs" :class="s.marks.length ? 'text-detect' : 'text-ink-3'">{{
            s.marks.length
              ? t('detections.chipSuspect', { n: sum(s.todo, 'suspects') }, sum(s.todo, 'suspects'))
              : t('rules.agreed.none')
          }}</span>
        </div>

        <div v-if="open.includes(s.type)" class="mt-2.5 flex flex-col gap-2 sm:pl-6.5">
          <div v-for="f in fields(s)" :key="f.code" class="flex flex-col gap-1.5 sm:flex-row sm:items-start">
            <span class="w-40 shrink-0 text-xs">
              {{ info.fields[f.code]?.name[lc] }}
              <span class="num inline-block max-w-full text-ink-3"
                ><FieldCode :code="f.code" />{{ mandatory(s.type, f.code) ? '*' : '' }}</span
              >
            </span>
            <span class="flex min-w-0 flex-1 flex-wrap gap-1.5">
              <span
                v-for="r in f.rules"
                :key="`${r.type}|${r.site ?? ''}`"
                class="rounded-md border px-2 py-1 text-xs"
                :class="isWaiting(r) ? 'border-line bg-surface' : 'border-line bg-sunken text-ink-3'"
              >
                <span class="font-medium">{{ t(`rules.type.${r.type}`) }}</span>
                <template v-if="r.site"> · {{ siteName(r.site) }}</template> ·
                <span class="num">{{ ruleText(r.type, r.params, unit(f.code), lc, t) }}</span>
                <span v-if="r.action === 'none'"> · {{ t('rules.agreed.already') }}</span>
                <span v-if="r.action === 'kept'"> · {{ t('rules.agreed.kept') }}</span>
                <span v-if="r.suspects" class="text-detect">
                  · {{ t('detections.chipSuspect', { n: r.suspects }, r.suspects) }}</span
                >
                <span v-if="r.action === 'limit' && r.old" class="block text-[0.6875rem] text-ink-2">
                  {{ t('rules.agreed.was', { rule: ruleText(r.type, r.old, unit(f.code), lc, t) })
                  }}<template v-if="r.withdrawn">
                    · {{ t('rules.agreed.factWithdrawn', { n: r.withdrawn }, r.withdrawn) }}</template
                  >
                </span>
              </span>
            </span>
          </div>
        </div>
      </li>
    </ul>
    <div
      class="grid gap-x-4 px-4 pt-1.5 text-[0.6875rem] text-ink-3 sm:grid-cols-[15rem_1fr_6.5rem]"
      aria-hidden="true"
    >
      <span class="hidden sm:block" />
      <span class="relative h-4">
        <span
          v-for="m in months"
          :key="m.x"
          :class="m.x < 4 ? '' : '-translate-x-1/2'"
          class="absolute whitespace-nowrap"
          :style="{ left: `${m.x}%` }"
          >{{ m.label }}</span
        >
      </span>
    </div>

    <footer class="flex flex-col gap-3 px-4 py-3">
      <p v-if="note" class="text-sm text-warn" role="alert">{{ t('common.error') }}</p>
      <p class="max-w-3xl text-xs text-ink-2">{{ t('rules.agreed.after') }}</p>
      <div class="flex flex-wrap gap-2">
        <button
          type="button"
          class="btn btn-primary"
          :disabled="!lines.length || busy"
          data-testid="agreed-on"
          @click="turnOn"
        >
          {{ t('rules.agreed.approve', { n: lines.length }, lines.length) }}
        </button>
        <button type="button" class="btn" @click="reviewing = false">{{ t('rules.agreed.cancel') }}</button>
      </div>
    </footer>
  </section>
</template>
