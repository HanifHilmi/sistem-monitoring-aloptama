<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, ApiProblem } from '@/api/client'
import type { ApplicationKey, IssuedKey, KeyList, KeyScope } from '@/api/types'
import { KEY_SCOPES } from '@/api/types'
import SidePanel from '@/components/SidePanel.vue'
import { useAgo } from '@/composables/useAgo'
import { useLoader } from '@/composables/useLoader'
import { formatUtc } from '@/utils/time'
import { keyState, keyTimeline } from '@/utils/keys'

// Keys of other applications (FR-INT-001, D:KEY; approved from drawings on 2026-12-23): what each key in use lets an
// application read, when it last did, and every key there ever was. A key is shown once, when it is made.
const { t, locale } = useI18n()
const ago = useAgo()
const loader = useLoader<KeyList>(() => api.keys())
void loader.load()

const all = computed(() => loader.data.value?.keys ?? [])
const inUse = computed(() => all.value.filter((k) => !k.revoked_at))
const timeline = computed(() => keyTimeline(all.value, Date.now()))
const environment = computed(() => t(`keys.environment.${loader.data.value?.environment ?? 'production'}`))

const STATE = {
  active: { mark: '✓', tone: 'text-ok', bar: 'border border-ok bg-ok/25' },
  // the mark is yellow, the words are not: yellow words are hard to read in the light theme
  unused: { mark: '!', tone: 'text-ink-2', bar: 'border border-dashed border-warn bg-warn/20' },
  off: { mark: '○', tone: 'text-ink-3', bar: 'key-off border border-line-strong' },
}
const stateOf = (k: ApplicationKey) => STATE[keyState(k)]

const intl = (options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat(locale.value === 'id' ? 'id-ID' : 'en-GB', { ...options, timeZone: 'UTC' })
// the year only where a date is not from this year
const day = (v: string | number) => {
  const d = new Date(v)
  const old = d.getUTCFullYear() !== new Date().getUTCFullYear()
  return intl({ day: 'numeric', month: 'short', ...(old && { year: 'numeric' }) }).format(d)
}
const month = (ms: number) => intl({ month: 'short' }).format(new Date(ms))
const span = (k: ApplicationKey) =>
  k.revoked_at
    ? t('keys.spanOff', { from: day(k.created_at), to: day(k.revoked_at), name: k.revoked_by ?? '' })
    : t('keys.spanOn', { from: day(k.created_at) })

type Panel = { kind: 'new' } | { kind: 'issued'; made: IssuedKey } | { kind: 'off'; key: ApplicationKey }
const panel = ref<Panel | null>(null)
const name = ref('')
const scope = ref<KeyScope | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)
const copied = ref(false)

function open(p: Panel) {
  error.value = null
  copied.value = false
  if (p.kind === 'new') {
    name.value = ''
    scope.value = null
  }
  panel.value = p
}
async function run(action: () => Promise<void>) {
  busy.value = true
  error.value = null
  try {
    await action()
    await loader.load({ silent: true })
  } catch (e) {
    error.value = e instanceof ApiProblem ? e.code : 'network_error'
  } finally {
    busy.value = false
  }
}
const create = () =>
  run(async () => {
    if (!scope.value || !name.value.trim()) return
    panel.value = { kind: 'issued', made: await api.createKey({ name: name.value, scope: scope.value }) }
  })
const turnOff = (key: ApplicationKey) =>
  run(async () => {
    await api.revokeKey(key.id)
    panel.value = null
  })
async function copy(secret: string) {
  try {
    await navigator.clipboard.writeText(secret)
    copied.value = true
  } catch {
    /* the key is visible to copy by hand */
  }
}
const errorText = (code: string) => (code === 'name_taken' ? t('keys.error.name_taken') : t('common.error'))
</script>

<template>
  <div class="flex flex-col gap-4">
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div class="min-w-60 flex-1">
        <h2 class="text-base font-semibold">{{ t('admin.section.keys') }}</h2>
        <p class="text-sm text-ink-2">{{ t('keys.subtitle') }}</p>
      </div>
      <button type="button" class="btn-primary" @click="open({ kind: 'new' })">{{ t('keys.new') }}</button>
    </header>

    <p v-if="loader.error.value" class="text-sm text-warn" role="alert">{{ t('common.error') }}</p>
    <div v-else-if="!loader.data.value" class="h-40 animate-pulse rounded-lg bg-sunken" aria-busy="true" />
    <template v-else>
      <p
        v-if="loader.data.value.open_access"
        class="rounded-lg border border-warn/45 bg-warn/10 px-4 py-3 text-[0.8125rem]"
        data-testid="keys-open-access"
      >
        <strong class="font-semibold"
          ><span class="text-warn" aria-hidden="true">!</span> {{ t('keys.openAccess.title') }}</strong
        >
        {{ t('keys.openAccess.text') }}
      </p>

      <div
        v-if="!all.length"
        class="rounded-lg border border-dashed border-line-strong p-5 text-center"
        data-testid="keys-empty"
      >
        <p>{{ t('keys.empty.title') }}</p>
        <p class="text-xs text-ink-3">{{ t('keys.empty.text') }}</p>
      </div>

      <!-- one card per key in use: what SIMOLA lets which application read -->
      <ul v-if="inUse.length" class="flex flex-col gap-4" data-testid="key-cards">
        <li v-for="k in inUse" :key="k.id" class="rounded-lg border border-line bg-surface p-4">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-0.5">
              <h3 class="text-sm font-semibold wrap-anywhere">{{ k.name }}</h3>
              <span class="text-xs" :class="stateOf(k).tone">
                <span aria-hidden="true" :class="{ 'font-bold text-warn': !k.last_used_at }">{{
                  stateOf(k).mark
                }}</span>
                {{ t(`keys.state.${keyState(k)}`) }}
              </span>
            </div>
            <button
              type="button"
              class="btn-danger"
              :aria-label="t('keys.off.title', { name: k.name })"
              @click="open({ kind: 'off', key: k })"
            >
              {{ t('keys.off.open') }}
            </button>
          </div>

          <div
            class="my-4 grid items-center sm:grid-cols-[auto_minmax(0,1fr)_auto]"
            :data-used="!!k.last_used_at"
            data-testid="key-flow"
          >
            <p class="key-node">
              <strong class="block font-semibold">SIMOLA</strong>
              <span class="text-[0.6875rem] text-ink-3">{{ environment }}</span>
            </p>
            <p
              class="key-wire"
              :class="
                k.last_used_at ? 'text-ok [--wire:var(--s-ok)]' : 'text-ink-2 [--wire:var(--s-line-strong)]'
              "
              :data-new="!k.last_used_at || undefined"
            >
              <span class="rounded-full border border-(--wire) bg-surface px-3 py-0.5 text-xs">{{
                t(`keys.scope.${k.scope}.flow`)
              }}</span>
            </p>
            <p class="key-node">
              <strong class="block font-semibold wrap-anywhere">{{ k.name }}</strong>
              <span class="text-[0.6875rem] text-ink-3">{{ t('keys.otherApp') }}</span>
            </p>
          </div>

          <dl class="grid grid-cols-2 gap-3.5 border-t border-line pt-3 text-[0.8125rem] sm:grid-cols-3">
            <div>
              <dt class="text-[0.6875rem] text-ink-3">{{ t('keys.lastUsed') }}</dt>
              <dd v-if="k.last_used_at" class="mt-0.5">
                {{ ago(k.last_used_at) }}
                <span class="num block text-[0.6875rem] text-ink-3">{{ formatUtc(k.last_used_at) }}</span>
              </dd>
              <dd v-else class="mt-0.5">
                {{ t('keys.never') }}
                <span class="block text-[0.6875rem] text-ink-3">{{ t('keys.waiting') }}</span>
              </dd>
            </div>
            <div>
              <dt class="text-[0.6875rem] text-ink-3">{{ t('keys.made') }}</dt>
              <dd class="mt-0.5">
                <span class="num">{{ k.created_at.slice(0, 10) }}</span>
                <span class="block text-[0.6875rem] text-ink-3">{{
                  t('keys.by', { name: k.created_by })
                }}</span>
              </dd>
            </div>
            <div>
              <dt class="text-[0.6875rem] text-ink-3">{{ t('keys.way') }}</dt>
              <dd class="mt-0.5">
                {{ t(`keys.scope.${k.scope}.way`) }}
                <span class="block text-[0.6875rem] text-ink-3">{{
                  t(`keys.scope.${k.scope}.wayNote`)
                }}</span>
              </dd>
            </div>
          </dl>
        </li>
      </ul>

      <!-- every key there ever was, on one time axis -->
      <section
        v-if="all.length"
        class="rounded-lg border border-line bg-surface p-4"
        data-testid="key-history"
      >
        <h3 class="text-sm font-semibold">{{ t('keys.history.title') }}</h3>
        <p class="mb-2 text-xs text-ink-3">{{ t('keys.history.text') }}</p>
        <ul>
          <li
            v-for="b in timeline.bars"
            :key="b.key.id"
            class="grid gap-x-3 gap-y-1 py-2 sm:grid-cols-[9.375rem_minmax(0,1fr)] sm:items-center"
          >
            <p class="min-w-0">
              <span class="block truncate text-sm" :class="{ 'text-ink-2': b.key.revoked_at }">{{
                b.key.name
              }}</span>
              <span class="block text-[0.6875rem]" :class="stateOf(b.key).tone">
                <span aria-hidden="true" :class="{ 'font-bold text-warn': keyState(b.key) === 'unused' }">{{
                  stateOf(b.key).mark
                }}</span>
                {{ t(`keys.state.${keyState(b.key)}`) }}
              </span>
            </p>
            <p class="relative h-[1.375rem] rounded bg-empty">
              <span
                class="absolute inset-y-0 rounded"
                :class="stateOf(b.key).bar"
                :style="{ left: `${b.left}%`, right: `${100 - b.right}%` }"
                aria-hidden="true"
              />
              <span
                class="num absolute inset-y-0 max-w-full truncate px-2 text-[0.6875rem] leading-[1.375rem] text-ink"
                :title="span(b.key)"
                :style="
                  b.text === 'before'
                    ? { right: `${100 - b.left}%` }
                    : { left: `${b.text === 'in' ? b.left : b.right}%` }
                "
                >{{ span(b.key) }}</span
              >
            </p>
          </li>
        </ul>
        <div class="grid gap-x-3 sm:grid-cols-[9.375rem_minmax(0,1fr)]" aria-hidden="true">
          <p class="num relative col-start-1 h-4 text-[0.6875rem] text-ink-3 sm:col-start-2">
            <span class="absolute left-0">{{ day(timeline.from) }}</span>
            <span
              v-for="m in timeline.ticks"
              :key="m.ms"
              class="absolute -translate-x-1/2"
              :style="{ left: `${m.at}%` }"
              >{{ month(m.ms) }}</span
            >
            <span class="absolute right-0">{{ day(Date.now()) }}</span>
          </p>
        </div>
      </section>
    </template>

    <SidePanel
      :open="panel !== null"
      :title="panel?.kind === 'off' ? panel.key.name : t('keys.new')"
      @close="panel = null"
    >
      <div class="flex flex-col gap-4 py-1">
        <p v-if="error" class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm" role="alert">
          {{ errorText(error) }}
        </p>

        <template v-if="panel?.kind === 'issued'">
          <div
            class="flex flex-col gap-2.5 rounded-lg border border-accent/40 bg-accent-soft p-4"
            role="status"
            data-testid="key-issued"
          >
            <p class="text-sm font-semibold">{{ t('keys.issued.title', { name: panel.made.key.name }) }}</p>
            <p class="text-xs text-ink-2">
              {{ t('keys.issued.reads', { what: t(`keys.scope.${panel.made.key.scope}.short`) }) }}
            </p>
            <div class="flex items-center gap-2">
              <code
                class="num min-w-0 flex-1 rounded-md border border-line bg-surface px-3 py-2 text-xs wrap-anywhere select-all"
                >{{ panel.made.secret }}</code
              >
              <button type="button" class="btn" @click="copy(panel.made.secret)">
                {{ copied ? t('users.copied') : t('users.copy') }}
              </button>
            </div>
            <p class="text-xs text-ink-2">{{ t('keys.issued.once') }}</p>
            <p class="text-xs text-ink-2">{{ t('keys.issued.others') }}</p>
            <button type="button" class="btn self-start" @click="panel = null">
              {{ t('common.close') }}
            </button>
          </div>
          <p class="text-xs text-ink-3">
            {{ t('keys.issued.after', { state: `! ${t('keys.state.unused')}` }) }}
          </p>
        </template>

        <div
          v-else-if="panel?.kind === 'off'"
          class="flex flex-col gap-2.5 rounded-lg border border-bad/45 bg-bad/10 p-4"
        >
          <p class="text-sm font-semibold">{{ t('keys.off.title', { name: panel.key.name }) }}</p>
          <p class="text-xs text-ink-2">{{ t('keys.off.text') }}</p>
          <div class="flex flex-wrap gap-2">
            <button type="button" class="btn-danger" :disabled="busy" @click="turnOff(panel.key)">
              {{ t('keys.off.yes') }}
            </button>
            <button type="button" class="btn" @click="panel = null">{{ t('users.cancel') }}</button>
          </div>
        </div>

        <form v-else class="flex flex-col gap-4" novalidate @submit.prevent="create">
          <label class="flex flex-col gap-1.5">
            <span class="label">{{ t('keys.name') }}</span>
            <input v-model="name" class="input" maxlength="60" autocomplete="off" spellcheck="false" />
            <span class="text-xs text-ink-3">{{ t('keys.nameHint') }}</span>
          </label>
          <fieldset class="flex flex-col gap-2">
            <legend class="label mb-1.5">{{ t('keys.mayRead') }}</legend>
            <label
              v-for="s in KEY_SCOPES"
              :key="s"
              class="flex cursor-pointer gap-3 rounded-md border px-3 py-2.5"
              :class="scope === s ? 'border-accent bg-accent-soft' : 'border-line'"
            >
              <input
                v-model="scope"
                type="radio"
                name="scope"
                :value="s"
                class="mt-0.5 accent-[var(--s-accent)]"
              />
              <span>
                <span class="block text-sm font-medium">{{ t(`keys.scope.${s}.title`) }}</span>
                <span class="block text-xs text-ink-2">{{ t(`keys.scope.${s}.text`) }}</span>
                <span class="mt-0.5 block text-xs text-ink-3">{{ t(`keys.scope.${s}.from`) }}</span>
              </span>
            </label>
            <p class="text-xs text-ink-3">{{ t('keys.fixed') }}</p>
          </fieldset>
          <p class="flex gap-1.5 text-[0.8125rem] text-ink-2">
            <span class="text-ink-3" aria-hidden="true">✕</span>{{ t('keys.cannot') }}
          </p>
          <div class="flex flex-wrap gap-2 border-t border-line pt-4">
            <button type="submit" class="btn-primary" :disabled="!name.trim() || !scope || busy">
              {{ t('keys.new') }}
            </button>
            <button type="button" class="btn" @click="panel = null">{{ t('users.cancel') }}</button>
          </div>
        </form>
      </div>
    </SidePanel>
  </div>
</template>
