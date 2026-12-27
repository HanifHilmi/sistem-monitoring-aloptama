<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { api, ApiProblem } from '@/api/client'
import {
  FLAG_REASONS,
  type ComponentRow,
  type FlagChange,
  type FlagPreview,
  type FlagReason,
  type FlagRow,
} from '@/api/types'
import { useLoader } from '@/composables/useLoader'
import type { Locale } from '@/i18n'
import { int } from '@/utils/format'
import { formatDays, formatDuration, formatSince, fromInput, toInput } from '@/utils/flags'
import { adminPath } from '@/utils/paths'
import { formatUtc } from '@/utils/time'

// Create or edit a manual flag (FR-DQ-006): components, a UTC range to the minute, a reason and a note. Before
// anything is saved, the effect panel shows per component how many valid minutes will count as lost.
const props = defineProps<{
  system: string
  /** the flag being edited; absent for a new one */
  flag?: FlagRow | null
  /** the AWOS alarm a new flag was opened from (FR-ALM-002) */
  alarm?: { message: string; time: string } | null
  /** a new flag started from a sensor chart, the minute map or an alarm */
  initial?: { components?: { site: string; type: string }[]; start?: string; end?: string }
  /** opened with End on a running mark: the end is filled in with now */
  ending?: boolean
}>()
const emit = defineEmits<{ done: [change: FlagChange | null]; cancel: [] }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

const comps = useLoader<ComponentRow[]>(() => api.components(props.system))
void comps.load()

const selected = ref<number[]>([...(props.flag?.component_ids ?? [])].sort((a, b) => a - b))
const from = ref(toInput(props.flag?.start ?? props.initial?.start))
const nowMinute = () => new Date(Math.floor(Date.now() / 60_000) * 60_000).toISOString()
const to = ref(toInput(props.ending ? nowMinute() : (props.flag?.end ?? props.initial?.end)))
// a mark without an end runs on: every new minute counts as lost until an Admin ends it
const running = ref(!!props.flag && !props.flag.end && !props.ending)
const until = computed(() => (running.value ? toInput(nowMinute()) : to.value))
const reason = ref<FlagReason | null>(props.flag?.reason ?? null)
const note = ref(props.flag?.note ?? '')
watch(
  () => comps.data.value,
  (list) => {
    const want = props.initial?.components
    if (!list || props.flag || !want) return
    selected.value = list
      .filter((c) => !c.is_dcp && want.some((w) => w.site === c.site && w.type === c.type))
      .map((c) => c.id)
  },
  { immediate: true },
)

const sites = computed(() => {
  const by = new Map<string, { site: string; name: ComponentRow['site_name']; rows: ComponentRow[] }>()
  for (const c of comps.data.value ?? []) {
    if (c.is_dcp) continue
    const g = by.get(c.site) ?? { site: c.site, name: c.site_name, rows: [] }
    g.rows.push(c)
    by.set(c.site, g)
  }
  return [...by.values()]
})
const byId = computed(() => new Map((comps.data.value ?? []).map((c) => [c.id, c])))
const label = (id: number) => {
  const c = byId.value.get(id)
  return c ? `${c.site_name[lc.value]} · ${c.name[lc.value]}` : `#${id}`
}
function toggle(id: number) {
  selected.value = selected.value.includes(id)
    ? selected.value.filter((x) => x !== id)
    : [...selected.value, id].sort((a, b) => a - b)
}

// ---- range ------------------------------------------------------------------------------------------
const startMs = computed(() => (from.value ? Date.parse(fromInput(from.value)) : NaN))
const endMs = computed(() => (until.value ? Date.parse(fromInput(until.value)) : NaN))
const issue = computed<'order' | 'future' | null>(() => {
  if (!from.value || !until.value) return null
  if (endMs.value <= startMs.value) return 'order'
  if (endMs.value > Math.ceil(Date.now() / 60_000) * 60_000) return 'future'
  return null
})
const minutes = computed(() =>
  from.value && until.value && !issue.value ? (endMs.value - startMs.value) / 60_000 : 0,
)
const long = computed(() => !running.value && !props.ending && minutes.value > 31 * 1440)
const minutesSoFar = computed(() => (Math.floor(Date.now() / 60_000) * 60_000 - startMs.value) / 60_000)
const noteOk = computed(() => note.value.trim().length >= 3)
const ready = computed(() => selected.value.length > 0 && minutes.value > 0 && !!reason.value && noteOk.value)
const unchanged = computed(() => {
  const f = props.flag
  return (
    !!f &&
    [...f.component_ids].sort((x, y) => x - y).join() === selected.value.join() &&
    toInput(f.start) === from.value &&
    (running.value ? !f.end : toInput(f.end) === to.value) &&
    f.reason === reason.value &&
    f.note === note.value.trim()
  )
})

// ---- effect preview ---------------------------------------------------------------------------------
const preview = ref<FlagPreview | 'loading' | 'error' | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined
let seq = 0
watch(
  () => `${selected.value.join()}|${from.value}|${until.value}|${running.value}|${issue.value}`,
  () => {
    clearTimeout(timer)
    // ending shows no effect, so the long count over the whole range isn't asked for
    if (props.ending || !selected.value.length || !minutes.value) {
      preview.value = null
      return
    }
    preview.value = 'loading'
    timer = setTimeout(loadPreview, 250)
  },
  { immediate: true },
)
onBeforeUnmount(() => clearTimeout(timer))
async function loadPreview() {
  const mine = ++seq
  try {
    const p = await api.previewFlag(
      {
        system: props.system,
        component_ids: selected.value,
        start: fromInput(from.value),
        end: fromInput(until.value),
      },
      props.flag?.id,
    )
    if (mine === seq) preview.value = p
  } catch {
    if (mine === seq) preview.value = 'error'
  }
}
const lostTotal = computed(() =>
  typeof preview.value === 'object' && preview.value
    ? preview.value.components.reduce((n, c) => n + c.lost, 0)
    : 0,
)
const alreadyTotal = computed(() =>
  typeof preview.value === 'object' && preview.value
    ? preview.value.components.reduce((n, c) => n + c.already, 0)
    : 0,
)

// ---- save and remove --------------------------------------------------------------------------------
const busy = ref(false)
const error = ref<string | null>(null)
const result = ref<{ kind: 'saved' | 'removed'; change: FlagChange } | null>(null)
const confirming = ref(false)
async function run(kind: 'saved' | 'removed', call: () => Promise<FlagChange>) {
  busy.value = true
  error.value = null
  try {
    result.value = { kind, change: await call() }
  } catch (e) {
    error.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    busy.value = false
    confirming.value = false
  }
}
function save() {
  if (!ready.value || busy.value) return
  const draft = {
    system: props.system,
    component_ids: selected.value,
    start: fromInput(from.value),
    end: running.value ? null : fromInput(to.value),
    reason: reason.value!,
    note: note.value.trim(),
  }
  void run('saved', () => (props.flag ? api.updateFlag(props.flag.id, draft) : api.createFlag(draft)))
}
function remove() {
  if (props.flag) void run('removed', () => api.removeFlag(props.flag!.id))
}
const jobDays = (c: FlagChange) =>
  c.job?.params.from && c.job.params.to
    ? formatDays({ from: c.job.params.from, to: c.job.params.to }, lc.value)
    : ''
// a part of the range, in per cent of it
const share = (n: number, of: number) => (of > 0 ? Math.min(100, (n / of) * 100) : 0)
const errorText = (code: string) =>
  t(`flags.error.${code}`) === `flags.error.${code}` ? t('common.error') : t(`flags.error.${code}`)
</script>

<template>
  <div v-if="result" class="flex flex-col gap-3 py-1" role="status" data-testid="flag-result">
    <p class="rounded-md border border-ok/40 bg-ok/10 px-3 py-2 text-sm">
      {{ t(`flags.form.${result.kind}`, { id: result.change.flag.id }) }}
    </p>
    <p v-if="result.change.job" class="text-sm text-ink-2">
      {{ t('flags.form.recalc', { days: jobDays(result.change) }) }}
      <RouterLink :to="adminPath(system, 'jobs')" class="text-accent hover:underline">{{
        t('mandatory.jobLink', { id: result.change.job.id })
      }}</RouterLink>
    </p>
    <div>
      <button type="button" class="btn-primary" @click="emit('done', result.change)">
        {{ t('flags.form.done') }}
      </button>
    </div>
  </div>

  <form v-else class="flex flex-col gap-4 py-1" novalidate @submit.prevent="save">
    <p v-if="error" class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm" role="alert">
      {{ errorText(error) }}
    </p>

    <p v-if="alarm" class="rounded-md border border-accent/40 bg-accent-soft px-3 py-2 text-xs">
      <span class="font-medium">{{
        t('flags.form.fromAlarm', { message: alarm.message, time: formatUtc(alarm.time) })
      }}</span>
      {{ t('flags.form.alarmEnd') }}
    </p>
    <!-- ending a running mark: what it is, as text; only its end and note can change here -->
    <div
      v-if="ending && flag"
      class="flex gap-3 rounded-md border border-line bg-sunken/60 px-3 py-2.5 text-sm"
      data-testid="flag-ending"
    >
      <span class="flag-hatch w-1 shrink-0 rounded-full border border-flag/60" aria-hidden="true" />
      <span class="min-w-0">
        <span class="font-semibold">{{ t(`flags.reason.${flag.reason}`) }}</span>
        <span class="block">{{ selected.map(label).join('; ') }}</span>
        <span class="num block text-xs text-ink-2"
          >{{ t('flags.since', { time: formatSince(flag.start, lc) }) }} ·
          {{ t('flags.soFar', { d: formatDuration(minutesSoFar, t) }) }}</span
        >
      </span>
    </div>
    <fieldset v-else class="flex flex-col gap-2">
      <legend class="label mb-1.5">{{ t('flags.form.components') }}</legend>
      <div v-if="!comps.data.value" class="h-24 animate-pulse rounded-md bg-sunken" aria-busy="true" />
      <div
        v-for="g in sites"
        v-else
        :key="g.site"
        class="grid grid-cols-[6.5rem_minmax(0,1fr)] items-start gap-2"
      >
        <span class="pt-1 text-xs text-ink-2">{{ g.name[lc] }}</span>
        <span class="flex flex-wrap gap-1" role="group" :aria-label="g.name[lc]">
          <button
            v-for="c in g.rows"
            :key="c.id"
            type="button"
            class="num rounded-md border px-2 py-0.5 text-xs"
            :class="
              selected.includes(c.id)
                ? 'border-flag bg-flag/15 font-medium text-ink'
                : 'border-line text-ink-2 hover:border-line-strong hover:text-ink'
            "
            :aria-pressed="selected.includes(c.id)"
            :title="c.name[lc]"
            :aria-label="`${c.name[lc]} (${c.type})`"
            @click="toggle(c.id)"
          >
            {{ c.type }}
          </button>
        </span>
      </div>
      <p v-if="selected.length" class="text-xs text-ink">
        {{ t('flags.form.selected', { list: selected.map(label).join('; ') }) }}
      </p>
      <p v-else-if="comps.data.value" class="text-xs text-warn">{{ t('flags.form.noneSelected') }}</p>
      <p class="text-xs text-ink-3">{{ t('flags.form.dcp') }}</p>
    </fieldset>

    <div class="grid gap-3 sm:grid-cols-2">
      <label v-if="!ending" class="flex flex-col gap-1.5">
        <span class="label">{{ t('flags.form.from') }}</span>
        <input v-model="from" type="datetime-local" step="60" class="input num py-1.5" />
      </label>
      <div class="flex flex-col gap-1.5">
        <span id="flag-until" class="label">{{ t(ending ? 'flags.form.good' : 'flags.form.to') }}</span>
        <input
          v-if="!running"
          v-model="to"
          type="datetime-local"
          step="60"
          class="input num py-1.5"
          aria-labelledby="flag-until"
        />
        <span
          v-else
          class="flex items-center gap-2 rounded-md border border-flag bg-flag/10 px-3 py-1.5 text-sm font-medium"
          ><span class="flag-hatch h-3 w-3 rounded-[2px] border border-flag" aria-hidden="true" />{{
            t('flags.form.running')
          }}</span
        >
      </div>
    </div>
    <label v-if="!ending" class="-mt-1 flex items-start gap-2 text-sm">
      <input
        v-model="running"
        type="checkbox"
        class="mt-0.5 h-4 w-4 accent-[var(--s-flag)]"
        data-testid="flag-running"
      />
      <span
        >{{ t('flags.form.runningLabel') }}
        <span class="block text-xs text-ink-3">{{ t('flags.form.runningHint') }}</span></span
      >
    </label>
    <p v-if="issue" class="-mt-2 text-xs text-bad">{{ t(`flags.form.${issue}`) }}</p>
    <p v-else-if="ending && minutes" class="-mt-2 text-xs text-ink-2" data-testid="flag-end-effect">
      {{ t('flags.form.endEffect') }}
    </p>
    <p v-else-if="minutes" class="-mt-2 text-xs text-ink-2">
      <template v-if="running">{{ t('flags.form.soFar', { d: formatDuration(minutes, t) }) }}</template>
      <template v-else
        >{{ t('flags.form.duration', { d: formatDuration(minutes, t) }) }} ·
        <span class="text-ink-3">{{ t('flags.form.toHint') }}</span></template
      >
    </p>
    <p v-if="long" class="-mt-2 rounded-md border border-warn/40 bg-warn/10 px-3 py-2 text-xs">
      {{ t('flags.form.long') }}
    </p>

    <fieldset v-if="!ending">
      <legend class="label mb-1.5">{{ t('flags.form.reason') }}</legend>
      <div class="flex flex-wrap gap-1.5" role="radiogroup" :aria-label="t('flags.form.reason')">
        <button
          v-for="r in FLAG_REASONS"
          :key="r"
          type="button"
          role="radio"
          :aria-checked="reason === r"
          class="rounded-md border px-2.5 py-1 text-sm"
          :class="
            reason === r
              ? 'border-flag bg-flag/15 font-medium text-ink'
              : 'border-line text-ink-2 hover:border-line-strong hover:text-ink'
          "
          @click="reason = r"
        >
          {{ t(`flags.reason.${r}`) }}
        </button>
      </div>
      <p v-if="reason" class="mt-1.5 text-xs text-ink-3">{{ t(`flags.reasonHint.${reason}`) }}</p>
    </fieldset>

    <label class="flex flex-col gap-1.5">
      <span class="label">{{ t('flags.form.note') }}</span>
      <textarea v-model="note" rows="3" maxlength="500" class="input" />
      <span class="flex justify-between gap-3 text-xs text-ink-3">
        <span>{{ t('flags.form.noteHint') }}</span>
        <span class="num shrink-0">{{ note.length }}/500</span>
      </span>
    </label>

    <section
      v-if="preview && !ending"
      class="rounded-md border border-line bg-sunken/60 p-3 text-xs"
      :aria-label="t('flags.form.effect')"
      data-testid="flag-effect"
    >
      <h3 class="eyebrow mb-2">{{ t('flags.form.effect') }}</h3>
      <div v-if="preview === 'loading'" class="h-14 animate-pulse rounded bg-sunken" aria-busy="true" />
      <p v-else-if="preview === 'error'" class="text-warn">{{ t('common.error') }}</p>
      <template v-else>
        <!-- per component, the range as a bar: what will count as lost, what is already lost, what isn't counted
             (UX-013) -->
        <ul class="flex flex-col gap-2.5" data-testid="flag-effect-bars">
          <li v-for="c in preview.components" :key="c.id" class="flex flex-col gap-1">
            <div class="flex items-baseline justify-between gap-3">
              <span class="min-w-0 truncate text-ink-2"
                >{{ label(c.id) }} <span class="num text-ink-3">{{ c.type }}</span></span
              >
              <span
                class="num shrink-0 whitespace-nowrap"
                :class="c.lost ? 'font-semibold text-flag' : 'text-ink-3'"
                >{{ c.lost ? `−${int(c.lost, lc)}` : '0' }}
                <span class="font-normal text-ink-3">{{ t('common.minUnit') }}</span></span
              >
            </div>
            <div
              class="flex h-3.5 overflow-hidden rounded-[2px] border border-line bg-empty"
              role="img"
              :aria-label="`${label(c.id)}: ${int(c.lost, lc)} ${t('flags.form.effectLost')}, ${int(c.already, lc)} ${t('flags.form.effectLostBefore')}`"
            >
              <span
                class="flag-hatch h-full border-r border-flag"
                :style="{ width: `${share(c.lost, c.minutes)}%` }"
              />
              <span class="hatch h-full" :style="{ width: `${share(c.already, c.minutes)}%` }" />
            </div>
            <span class="num text-[0.6875rem] text-ink-3"
              >{{ t('flags.form.effectInRange', { n: int(c.minutes, lc) }) }} · {{ int(c.already, lc) }}
              {{ t('flags.form.effectLostBefore') }}</span
            >
          </li>
        </ul>
        <p class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[0.6875rem] text-ink-2">
          <span class="flex items-center gap-1.5"
            ><span class="flag-hatch h-2.5 w-3 rounded-[1px] border border-flag" />{{
              t('flags.form.effectLost')
            }}</span
          >
          <span class="flex items-center gap-1.5"
            ><span class="hatch h-2.5 w-3 rounded-[1px] border border-line" />{{
              t('flags.form.effectLostBefore')
            }}</span
          >
          <span class="flex items-center gap-1.5"
            ><span class="h-2.5 w-3 rounded-[1px] border border-line bg-empty" />{{
              t('flags.form.effectNone')
            }}</span
          >
        </p>
        <p class="mt-2 text-ink-2">
          {{
            t(
              'flags.form.effectSummary',
              { lost: int(lostTotal, lc), days: preview.days ? formatDays(preview.days, lc) : '—' },
              lostTotal,
            )
          }}
        </p>
        <p v-if="running" class="mt-1 text-ink-2" data-testid="flag-effect-running">
          {{ t('flags.form.effectRunning') }}
        </p>
        <p v-if="alreadyTotal" class="mt-1 text-ink-3">{{ t('flags.form.effectAlready') }}</p>
      </template>
    </section>

    <div class="flex flex-wrap items-center gap-2 border-t border-line pt-4">
      <button type="submit" class="btn-primary" :disabled="!ready || unchanged || busy">
        {{ ending ? t('flags.form.end') : flag ? t('flags.form.saveEdit') : t('flags.form.save') }}
      </button>
      <button type="button" class="btn" @click="emit('cancel')">{{ t('flags.form.cancel') }}</button>
      <template v-if="flag && !ending">
        <button
          v-if="!confirming"
          type="button"
          class="btn-danger ml-auto"
          :disabled="busy"
          @click="confirming = true"
        >
          {{ t('flags.form.remove') }}
        </button>
      </template>
    </div>
    <div
      v-if="flag && confirming"
      class="flex flex-col gap-2 rounded-md border border-bad/40 bg-bad/5 p-3 text-sm"
      role="alertdialog"
      :aria-label="t('flags.form.remove')"
    >
      <p>{{ t('flags.form.removeConfirm') }}</p>
      <div class="flex gap-2">
        <button type="button" class="btn-danger" :disabled="busy" @click="remove">
          {{ t('flags.form.removeYes') }}
        </button>
        <button type="button" class="btn" @click="confirming = false">{{ t('flags.form.keep') }}</button>
      </div>
    </div>
  </form>
</template>

<style scoped>
/* minutes already lost, hatched as the daily strips hatch a value not available */
.hatch {
  background-image: repeating-linear-gradient(135deg, var(--s-line-strong) 0 1.5px, transparent 1.5px 5px);
}
</style>
