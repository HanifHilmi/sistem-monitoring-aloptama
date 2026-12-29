<script setup lang="ts">
import { computed, reactive, ref, useTemplateRef } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, ApiProblem } from '@/api/client'
import type { Part, PartDraft } from '@/api/types'
import { useReveal } from '@/composables/useReveal'
import { missingParts, partModel, partName, samePart, sortParts } from '@/utils/parts'
import DeleteRecord from './DeleteRecord.vue'

// The physical parts of a sensor (R3.7) or of supporting equipment (FR-REG-008), each with its own numbers. Replacing a
// part closes the old one and adds the new one, so the history of what was installed when stays. Parts never change a
// figure; a calibration counts only while the sensor it was done on is installed (D:SWAP).
const props = defineProps<{
  /** every part ever recorded */
  parts: Part[]
  /** the names this item usually has, in order */
  usual: string[]
  /** offer the usual parts that have no record yet */
  complete?: boolean
  /** the name of the part that is the sensor itself */
  sensor?: string
  /** an Admin: the buttons and the form */
  editable: boolean
  add: (draft: PartDraft) => Promise<unknown>
  /** deletes a record that should not be there; not for a sensor, whose calibrations count by its parts */
  remove?: (part: Part) => Promise<unknown>
}>()
const emit = defineEmits<{ changed: [] }>()
const { t } = useI18n()
const today = new Date().toISOString().slice(0, 10)
const errorText = (code: string) =>
  t(`records.error.${code}`) === `records.error.${code}` ? t('common.error') : t(`records.error.${code}`)

const installed = computed(() =>
  sortParts(
    props.parts.filter((p) => p.removed_on === null),
    props.usual,
  ),
)
const missing = computed(() =>
  props.editable && props.complete ? missingParts(props.usual, installed.value) : [],
)
const isSensor = (p: Part) => props.sensor !== undefined && samePart(p.role, props.sensor)
const byId = (id: number | null) => (id === null ? null : props.parts.find((p) => p.id === id))

// ---- one form at a time: add, edit, replace or remove ----------------------------------------------------
type Mode = { kind: 'add' } | { kind: 'edit' | 'replace' | 'remove'; part: Part }
const mode = ref<Mode | null>(null)
useReveal(useTemplateRef<HTMLElement>('form'), () => mode.value)
const KEYS = [
  'role',
  'manufacturer',
  'model',
  'part_number',
  'serial_number',
  'firmware',
  'installed_on',
  'notes',
] as const
const draft = reactive<Record<(typeof KEYS)[number], string>>(
  Object.fromEntries(KEYS.map((k) => [k, ''])) as Record<(typeof KEYS)[number], string>,
)
const removal = reactive({ on: today, notes: '' })
const busy = ref(false)
const error = ref<string | null>(null)

function fill(from: Partial<Record<(typeof KEYS)[number], string | null | undefined>>) {
  for (const k of KEYS) draft[k] = from[k] ?? ''
}
function startAdd(role = '') {
  fill({ role, installed_on: today })
  mode.value = { kind: 'add' }
  error.value = null
}
function startEdit(p: Part) {
  fill(p)
  mode.value = { kind: 'edit', part: p }
  error.value = null
}
function startReplace(p: Part) {
  // the new part is usually the same model: keep what it is, ask for its own serial number
  fill({
    role: p.role,
    manufacturer: p.manufacturer,
    model: p.model,
    part_number: p.part_number,
    installed_on: today,
  })
  Object.assign(removal, { on: today, notes: '' })
  mode.value = { kind: 'replace', part: p }
  error.value = null
}
function startRemove(p: Part) {
  Object.assign(removal, { on: today, notes: '' })
  mode.value = { kind: 'remove', part: p }
  error.value = null
}
const body = (): PartDraft =>
  Object.fromEntries(KEYS.map((k) => [k, draft[k].trim() || null])) as unknown as PartDraft

const issue = computed(() => {
  const m = mode.value
  if (!m) return null
  if (m.kind !== 'remove') {
    if (!draft.role.trim()) return 'role_required'
    if (draft.installed_on && draft.installed_on > today) return 'date_in_future'
  }
  if (m.kind === 'replace' || m.kind === 'remove') {
    if (!removal.on) return 'invalid_date'
    if (removal.on > today) return 'date_in_future'
    if (m.part.installed_on && removal.on < m.part.installed_on) return 'removed_before_installed'
  }
  if (m.kind === 'replace' && draft.installed_on && draft.installed_on < removal.on)
    return 'installed_before_removed'
  return null
})

async function submit() {
  const m = mode.value
  if (!m || issue.value || busy.value) return
  busy.value = true
  error.value = null
  try {
    if (m.kind === 'add') await props.add(body())
    else if (m.kind === 'edit') await api.updatePart(m.part.id, body())
    else if (m.kind === 'replace')
      await api.replacePart(m.part.id, {
        removed_on: removal.on,
        notes: removal.notes.trim() || null,
        part: body(),
      })
    else await api.removePart(m.part.id, removal.on, removal.notes.trim() || null)
    mode.value = null
    emit('changed')
  } catch (e) {
    error.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    busy.value = false
  }
}
const deleteEdited = async () => {
  const m = mode.value
  if (m?.kind === 'edit') await props.remove?.(m.part)
}
function deleted() {
  mode.value = null
  emit('changed')
}
const formTitle = computed(() => {
  const m = mode.value
  if (!m) return ''
  return m.kind === 'add' ? t('parts.addTitle') : t(`parts.${m.kind}Title`, { role: m.part.role })
})
const saveLabel = computed(() =>
  mode.value?.kind === 'replace'
    ? t('parts.saveReplace')
    : mode.value?.kind === 'remove'
      ? t('parts.saveRemove')
      : t('parts.save'),
)
</script>

<template>
  <section class="flex flex-col gap-3" :aria-label="t('parts.siteTitle')">
    <div class="flex flex-wrap items-center gap-2">
      <h2 class="eyebrow">{{ t('parts.installed', { n: installed.length }, installed.length) }}</h2>
      <button
        v-if="editable && mode === null"
        type="button"
        class="btn-primary ml-auto py-1 text-xs"
        @click="startAdd()"
      >
        {{ t('parts.add') }}
      </button>
    </div>

    <!-- add / edit / replace / remove -->
    <form
      v-if="mode !== null"
      ref="form"
      tabindex="-1"
      class="flex scroll-mt-20 flex-col gap-3 rounded-lg border border-line bg-surface p-3.5 outline-none"
      novalidate
      data-testid="part-form"
      @submit.prevent="submit"
    >
      <h3 class="text-sm font-semibold">{{ formTitle }}</h3>
      <p v-if="error" class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm" role="alert">
        {{ errorText(error) }}
      </p>

      <!-- the part that comes out -->
      <fieldset v-if="mode.kind === 'replace' || mode.kind === 'remove'" class="flex flex-col gap-3">
        <legend v-if="mode.kind === 'replace'" class="label mb-1">{{ t('parts.replaceOld') }}</legend>
        <p class="num text-xs text-ink-2">
          {{ mode.part.role }} · {{ partModel(mode.part) || '—' }}
          <template v-if="mode.part.serial_number">
            · {{ t('records.sn', { sn: mode.part.serial_number }) }}</template
          >
          <template v-if="mode.part.installed_on">
            · {{ t('parts.installedOn', { date: mode.part.installed_on }) }}</template
          >
        </p>
        <div class="grid gap-3 sm:grid-cols-2">
          <label class="flex flex-col gap-1.5">
            <span class="label">{{ t('parts.removedOn') }}</span>
            <input
              v-model="removal.on"
              type="date"
              :min="mode.part.installed_on ?? undefined"
              :max="today"
              class="input num py-1.5"
            />
          </label>
          <label class="flex flex-col gap-1.5">
            <span class="label">{{ t('parts.reason') }}</span>
            <input v-model="removal.notes" type="text" maxlength="500" class="input py-1.5" />
          </label>
        </div>
        <p v-if="mode.kind === 'remove'" class="text-xs text-ink-3">{{ t('parts.removeHint') }}</p>
        <p
          v-if="isSensor(mode.part)"
          class="rounded border-l-3 border-warn bg-warn/10 px-3 py-2 text-[0.8125rem]"
          data-testid="swap-note"
        >
          {{ t('calibration.swap.part') }}
        </p>
      </fieldset>

      <!-- the part that goes in, or the part being added or edited -->
      <fieldset v-if="mode.kind !== 'remove'" class="flex flex-col gap-3">
        <legend v-if="mode.kind === 'replace'" class="label mb-1">{{ t('parts.replaceNew') }}</legend>
        <div class="grid gap-3 sm:grid-cols-2">
          <div class="flex flex-col gap-1.5 sm:col-span-2">
            <label for="part-role" class="label">{{ t('parts.role') }}</label>
            <input
              id="part-role"
              v-model="draft.role"
              type="text"
              maxlength="60"
              class="input py-1.5"
              list="part-roles"
              aria-describedby="part-role-hint"
            />
            <datalist id="part-roles">
              <option v-for="u in usual" :key="u" :value="u" />
            </datalist>
            <span id="part-role-hint" class="text-[0.6875rem] text-ink-3">{{ t('parts.roleHint') }}</span>
          </div>
          <label v-for="k in ['manufacturer', 'model'] as const" :key="k" class="flex flex-col gap-1.5">
            <span class="label">{{ t(`records.meta.${k}`) }}</span>
            <input v-model="draft[k]" type="text" maxlength="100" class="input py-1.5" />
          </label>
          <label
            v-for="k in ['part_number', 'serial_number'] as const"
            :key="k"
            class="flex flex-col gap-1.5"
          >
            <span class="label">{{ t(`records.meta.${k}`) }}</span>
            <input v-model="draft[k]" type="text" maxlength="100" class="input num py-1.5" />
          </label>
          <label class="flex flex-col gap-1.5">
            <span class="label">{{ t('records.meta.firmware') }}</span>
            <input v-model="draft.firmware" type="text" maxlength="100" class="input py-1.5" />
          </label>
          <label class="flex flex-col gap-1.5">
            <span class="label">{{ t('records.meta.installed_on') }}</span>
            <input v-model="draft.installed_on" type="date" :max="today" class="input num py-1.5" />
          </label>
        </div>
        <label class="flex flex-col gap-1.5">
          <span class="label">{{ t('records.meta.notes') }}</span>
          <textarea v-model="draft.notes" rows="2" maxlength="500" class="input" />
        </label>
        <p class="-mt-1 text-xs text-ink-3">{{ t('records.serialHint') }}</p>
      </fieldset>

      <p v-if="issue && (mode.kind === 'remove' || draft.role)" class="text-xs text-bad">
        {{ errorText(issue) }}
      </p>
      <div class="flex gap-2">
        <button
          type="submit"
          :class="mode.kind === 'remove' ? 'btn-danger' : 'btn-primary'"
          :disabled="!!issue || busy"
        >
          {{ saveLabel }}
        </button>
        <button type="button" class="btn" @click="mode = null">{{ t('flags.form.cancel') }}</button>
      </div>
      <div
        v-if="remove && mode.kind === 'edit'"
        class="flex flex-col items-start gap-1.5 border-t border-line pt-3"
      >
        <p class="text-xs text-ink-3">{{ t('parts.deleteHint') }}</p>
        <DeleteRecord
          :label="t('parts.delete')"
          :question="
            t(mode.part.replaces ? 'parts.deleteAskBack' : 'parts.deleteAsk', { part: partName(mode.part) })
          "
          :run="deleteEdited"
          @deleted="deleted"
        />
      </div>
    </form>

    <!-- installed now -->
    <p
      v-if="!installed.length && !missing.length"
      class="rounded-lg border border-dashed border-line px-4 py-6 text-center text-sm text-ink-3"
    >
      {{ t('parts.none') }}
    </p>
    <ul
      v-else
      class="grid grid-cols-[repeat(auto-fit,minmax(min(16rem,100%),1fr))] gap-3"
      data-testid="parts-installed"
    >
      <li
        v-for="p in installed"
        :key="p.id"
        class="flex flex-col gap-2 rounded-lg border border-line bg-surface px-3.5 py-3"
        data-testid="part-row"
      >
        <div class="flex items-start gap-3">
          <div class="min-w-0 flex-1">
            <p class="text-xs text-ink-3">{{ p.role }}</p>
            <p class="text-sm font-semibold break-words">{{ partModel(p) || '—' }}</p>
          </div>
          <span v-if="editable && mode === null" class="flex shrink-0 gap-3 text-xs">
            <button type="button" class="tap text-accent hover:underline" @click="startEdit(p)">
              {{ t('flags.edit') }}
            </button>
            <button type="button" class="tap text-accent hover:underline" @click="startReplace(p)">
              {{ t('parts.replace') }}
            </button>
            <button type="button" class="tap text-bad hover:underline" @click="startRemove(p)">
              {{ t('parts.remove') }}
            </button>
          </span>
        </div>
        <dl class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3.5 gap-y-0.5 text-xs">
          <template v-for="k in ['part_number', 'serial_number', 'firmware'] as const" :key="k">
            <template v-if="k !== 'firmware' || p.firmware">
              <dt class="text-ink-3">{{ t(`records.meta.${k}`) }}</dt>
              <dd class="num break-words">{{ p[k] || '—' }}</dd>
            </template>
          </template>
        </dl>
        <p v-if="p.notes" class="text-xs text-ink-2">{{ p.notes }}</p>
        <p class="num mt-auto border-t border-line pt-2 text-xs text-ink-3">
          {{
            p.installed_on ? t('parts.installedOn', { date: p.installed_on }) : t('parts.installedUnknown')
          }}
          <template v-if="byId(p.replaces)?.serial_number">
            · {{ t('parts.replaces', { sn: byId(p.replaces)!.serial_number }) }}</template
          >
        </p>
      </li>
      <!-- usual parts with no record yet -->
      <li
        v-for="m in missing"
        :key="`missing-${m}`"
        class="flex items-center gap-3 rounded-lg border border-dashed border-line px-3.5 py-3 text-sm"
        data-testid="part-missing"
      >
        <span class="min-w-0 flex-1 text-ink-3">
          {{ m }} <span class="text-xs">· {{ t('parts.notRecorded') }}</span>
        </span>
        <button v-if="mode === null" type="button" class="btn py-0.5 text-xs" @click="startAdd(m)">
          {{ t('parts.addOne') }}
        </button>
      </li>
    </ul>
  </section>
</template>
