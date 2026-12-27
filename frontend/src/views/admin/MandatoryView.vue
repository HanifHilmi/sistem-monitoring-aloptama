<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { api, ApiProblem } from '@/api/client'
import type { JobRow, MandatoryPreview, MandatoryType } from '@/api/types'
import { useLoader } from '@/composables/useLoader'
import type { Locale } from '@/i18n'
import { useDisplayStore } from '@/stores/display'
import { useAdminSystem } from '@/stores/admin'
import { figureLevel, LEVEL_TEXT, pct } from '@/utils/format'

// Mandatory fields per component type (FR-REG-003): a component counts as available in a minute only when all of
// its mandatory fields have a value. A change applies to every period (OPEN-12) and recomputes the figures.
const { t, locale } = useI18n()
const systemCode = useAdminSystem()
const lc = computed(() => locale.value as Locale)
const display = useDisplayStore()
const loader = useLoader<MandatoryType[]>(() => api.mandatoryFields(systemCode))
void loader.load()

/** Proposed mandatory sets, per component type, while being edited. */
const draft = reactive<Record<string, string[]>>({})
const preview = ref<Record<string, MandatoryPreview | 'loading' | 'error'>>({})
const saving = ref<string | null>(null)
const done = ref<Record<string, JobRow>>({})
const error = ref<Record<string, string>>({})

const current = (m: MandatoryType) => m.fields.filter((f) => f.mandatory).map((f) => f.code)
const chosen = (m: MandatoryType) => draft[m.type] ?? current(m)
const changed = (m: MandatoryType) =>
  draft[m.type] !== undefined && [...draft[m.type]!].sort().join() !== current(m).sort().join()

function toggle(m: MandatoryType, code: string) {
  const set = new Set(chosen(m))
  if (set.has(code)) {
    if (set.size === 1) return // at least one mandatory field (FR-REG-003.4)
    set.delete(code)
  } else set.add(code)
  draft[m.type] = m.fields.map((f) => f.code).filter((c) => set.has(c))
  delete done.value[m.type]
  void loadPreview(m)
}
async function loadPreview(m: MandatoryType) {
  if (!changed(m)) {
    preview.value = Object.fromEntries(Object.entries(preview.value).filter(([k]) => k !== m.type))
    return
  }
  preview.value = { ...preview.value, [m.type]: 'loading' }
  try {
    const p = await api.previewMandatory(systemCode, m.type, chosen(m))
    if (changed(m)) preview.value = { ...preview.value, [m.type]: p }
  } catch {
    preview.value = { ...preview.value, [m.type]: 'error' }
  }
}
function discard(m: MandatoryType) {
  delete draft[m.type]
  void loadPreview(m)
}
async function save(m: MandatoryType) {
  saving.value = m.type
  error.value = { ...error.value, [m.type]: '' }
  try {
    const { job } = await api.saveMandatory(systemCode, m.type, chosen(m))
    done.value = { ...done.value, [m.type]: job }
    await loader.load({ silent: true })
    delete draft[m.type]
    void loadPreview(m)
  } catch (e) {
    error.value = { ...error.value, [m.type]: e instanceof ApiProblem ? e.code : 'network_error' }
  } finally {
    saving.value = null
  }
}
watch(
  () => loader.data.value,
  () => {
    for (const k of Object.keys(draft)) if (!loader.data.value?.some((m) => m.type === k)) delete draft[k]
  },
)
const coverage = computed(() => display.systems[systemCode]?.coverage_start.slice(0, 10) ?? '2025-12-24')
void display.system(systemCode)
// one % scale for a type's preview, from just under its lowest figure to 100, with the
// display thresholds marked where they fall inside it
function scaleOf(p: MandatoryPreview) {
  const vals = p.sites.flatMap((s) => [s.current.pct, s.proposed.pct]).filter((v): v is number => v !== null)
  const th = display.thresholds
  const lo = Math.max(0, Math.floor(Math.min(th.good, ...vals) - 0.5))
  const x = (v: number) => ((v - lo) / (100 - lo)) * 100
  const step = 100 - lo > 6 ? 5 : 1
  const ticks: { v: number; x: number; label: string; threshold: boolean }[] = []
  for (let v = Math.ceil(lo / step) * step; v <= 100; v += step)
    ticks.push({ v, x: x(v), label: String(v), threshold: v === th.good || v === th.warning })
  for (const v of [th.good, th.warning])
    if (v > lo && !ticks.some((tk) => tk.v === v))
      ticks.push({ v, x: x(v), label: String(v), threshold: true })
  return { lo, x, ticks }
}
const xOf = (p: MandatoryPreview, v: number | null) => (v === null ? 0 : scaleOf(p).x(v))
function segment(p: MandatoryPreview, a: number | null, b: number | null) {
  const [l, r] = [xOf(p, a), xOf(p, b)].sort((u, w) => u - w)
  return { left: `${l}%`, width: `${r! - l!}%` }
}
const level = (a: { pct: number | null; missing: number }) => LEVEL_TEXT[figureLevel(a, display.thresholds)]
</script>

<template>
  <div class="flex flex-col gap-4">
    <header>
      <h2 class="text-base font-semibold">{{ t('admin.section.mandatory') }}</h2>
      <p class="text-sm text-ink-2">{{ t('mandatory.subtitle', { date: coverage }) }}</p>
    </header>

    <p v-if="loader.error.value" class="text-sm text-warn" role="alert">{{ t('common.error') }}</p>
    <div v-else-if="!loader.data.value" class="h-60 animate-pulse rounded-lg bg-sunken" aria-busy="true" />
    <ul v-else class="overflow-hidden rounded-lg border border-line bg-surface">
      <li
        v-for="m in loader.data.value"
        :key="m.type"
        class="flex flex-col gap-3 border-b border-line px-4 py-3 last:border-0"
        :class="changed(m) ? 'bg-accent-soft/40' : ''"
      >
        <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
          <p class="w-full text-sm font-medium sm:w-52">
            {{ m.name[lc] }}
            <span class="block text-xs font-normal text-ink-3">{{ m.type }}</span>
          </p>
          <p v-if="m.is_dcp" class="flex-1 text-xs text-ink-2">{{ t('mandatory.dcp') }}</p>
          <div
            v-else
            class="flex flex-1 flex-wrap gap-1.5"
            role="group"
            :aria-label="t('mandatory.fieldsOf', { name: m.name[lc] })"
          >
            <button
              v-for="f in m.fields"
              :key="f.code"
              type="button"
              class="flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs"
              :class="
                chosen(m).includes(f.code)
                  ? 'border-accent bg-accent-soft font-medium text-ink'
                  : 'border-line text-ink-2 hover:border-line-strong'
              "
              :aria-pressed="chosen(m).includes(f.code)"
              :title="f.name[lc]"
              :disabled="chosen(m).length === 1 && chosen(m).includes(f.code)"
              @click="toggle(m, f.code)"
            >
              <span aria-hidden="true">{{ chosen(m).includes(f.code) ? '✓' : '○' }}</span>
              <span class="num">{{ f.code }}</span>
              <span class="hidden text-ink-3 sm:inline"
                >· {{ chosen(m).includes(f.code) ? t('mandatory.required') : t('mandatory.optional') }}</span
              >
            </button>
          </div>
        </div>

        <div
          v-if="changed(m)"
          class="flex flex-col gap-2 rounded-md border border-line bg-surface p-3 text-xs sm:ml-56"
        >
          <p class="font-medium text-ink">{{ t('mandatory.previewTitle') }}</p>
          <p v-if="preview[m.type] === 'loading' || !preview[m.type]" class="text-ink-3">
            {{ t('mandatory.previewLoading') }}
          </p>
          <p v-else-if="preview[m.type] === 'error'" class="text-warn">{{ t('common.error') }}</p>
          <!-- each site's availability now (hollow) and after the change (filled) on one % scale, with the display
               thresholds (UX-013) -->
          <div v-else class="flex max-w-xl flex-col gap-1" data-testid="mandatory-preview">
            <div class="grid grid-cols-[minmax(5rem,7.5rem)_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1">
              <span />
              <span class="relative h-4 text-[0.6875rem] text-ink-3" aria-hidden="true">
                <span
                  v-for="tk in scaleOf(preview[m.type] as MandatoryPreview).ticks"
                  :key="tk.v"
                  class="num absolute -translate-x-1/2"
                  :class="tk.v === 100 ? '-translate-x-full' : ''"
                  :style="{ left: `${tk.x}%` }"
                  >{{ tk.label }}</span
                >
              </span>
              <span class="text-right text-[0.6875rem] text-ink-3">%</span>
              <template v-for="s in (preview[m.type] as MandatoryPreview).sites" :key="s.slug">
                <span class="truncate text-ink-2">{{ s.name[lc] }}</span>
                <span class="relative h-6 rounded-[2px] bg-sunken" aria-hidden="true">
                  <span
                    v-for="tk in scaleOf(preview[m.type] as MandatoryPreview).ticks.filter(
                      (x) => x.threshold,
                    )"
                    :key="tk.v"
                    class="absolute inset-y-0 border-l border-dashed border-line-strong"
                    :style="{ left: `${tk.x}%` }"
                  />
                  <span
                    class="absolute top-1/2 h-0.5 -translate-y-1/2 bg-ink-3"
                    :style="segment(preview[m.type] as MandatoryPreview, s.current.pct, s.proposed.pct)"
                  />
                  <span
                    class="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-ink-2 bg-surface"
                    :style="{ left: `${xOf(preview[m.type] as MandatoryPreview, s.current.pct)}%` }"
                  />
                  <span
                    class="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-accent ring-2 ring-surface"
                    :style="{ left: `${xOf(preview[m.type] as MandatoryPreview, s.proposed.pct)}%` }"
                  />
                </span>
                <span class="num text-right whitespace-nowrap">
                  <span :class="level(s.current)">{{ pct(s.current.pct, lc) }}</span>
                  <span class="text-ink-3"> → </span>
                  <span class="font-semibold" :class="level(s.proposed)">{{ pct(s.proposed.pct, lc) }}</span>
                </span>
              </template>
            </div>
            <p class="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-[0.6875rem] text-ink-3">
              <span class="flex items-center gap-1.5"
                ><span class="h-2.5 w-2.5 rounded-full border-2 border-ink-2" />{{ t('mandatory.now') }}</span
              >
              <span class="flex items-center gap-1.5"
                ><span class="h-2.5 w-2.5 rounded-full bg-accent" />{{ t('mandatory.afterChange') }}</span
              >
              <span class="flex items-center gap-1.5"
                ><span class="h-2.5 w-0 border-l border-dashed border-line-strong" />{{
                  t('mandatory.thresholds')
                }}</span
              >
            </p>
          </div>
          <p class="text-ink-3">{{ t('mandatory.applies') }}</p>
          <p v-if="error[m.type]" class="text-bad">
            {{ error[m.type] === 'job_running' ? t('jobs.error.running') : t('common.error') }}
          </p>
          <div class="flex flex-wrap gap-2 pt-1">
            <button type="button" class="btn-primary" :disabled="saving !== null" @click="save(m)">
              {{ t('mandatory.save') }}
            </button>
            <button type="button" class="btn" @click="discard(m)">{{ t('users.cancel') }}</button>
          </div>
        </div>
        <p v-else-if="done[m.type]" class="text-xs text-ink-2 sm:ml-56" role="status">
          {{ t('mandatory.saved') }}
          <RouterLink to="/admin/jobs" class="text-accent hover:underline">{{
            t('mandatory.jobLink', { id: done[m.type]!.id })
          }}</RouterLink>
        </p>
      </li>
    </ul>
  </div>
</template>
