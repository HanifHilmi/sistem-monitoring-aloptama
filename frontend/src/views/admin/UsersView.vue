<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api, ApiProblem } from '@/api/client'
import type { Role, TemporaryPassword, UserRow } from '@/api/types'
import SidePanel from '@/components/SidePanel.vue'
import { useLoader } from '@/composables/useLoader'
import { useAuthStore } from '@/stores/auth'
import { formatUtc } from '@/utils/time'

// Accounts (FR-AUTH-007): list, create, change role, deactivate (never delete), reset password.
const { t } = useI18n()
const auth = useAuthStore()
const loader = useLoader<UserRow[]>(() => api.users())
void loader.load()

const USERNAME = /^[a-z0-9][a-z0-9._-]{2,31}$/
const panel = ref<null | { mode: 'new' } | { mode: 'edit'; user: UserRow }>(null)
const form = reactive({ username: '', display_name: '', email: '', role: 'viewer' as Role, active: true })
const busy = ref(false)
const error = ref<string | null>(null)
const issued = ref<TemporaryPassword | null>(null)
const confirmReset = ref(false)
const copied = ref(false)

const sorted = computed(() =>
  [...(loader.data.value ?? [])].sort(
    (a, b) => Number(b.active) - Number(a.active) || a.display_name.localeCompare(b.display_name),
  ),
)
// what a card shows
const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join('')
const summary = computed(() => {
  const list = loader.data.value ?? []
  const on = list.filter((u) => u.active)
  return {
    active: on.length,
    admins: on.filter((u) => u.role === 'admin').length,
    viewers: on.filter((u) => u.role === 'viewer').length,
    inactive: list.length - on.length,
  }
})
function statusOf(u: UserRow): { mark: string; text: string; tone: string } {
  if (!u.active) return { mark: '○', text: t('users.inactive'), tone: 'text-ink-3' }
  if (locked(u))
    return { mark: '⏸', text: t('users.locked', { time: formatUtc(u.locked_until) }), tone: 'text-warn' }
  if (u.password_temporary) return { mark: '!', text: t('users.temporary'), tone: 'text-ink-2' }
  return { mark: '✓', text: t('users.active'), tone: 'text-ok' }
}
function ago(iso: string): string {
  const min = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 60_000))
  if (min < 60) return t('common.durM', { m: min })
  if (min < 48 * 60) return t('common.durH', { h: Math.round(min / 60) })
  return t('users.days', { n: Math.round(min / 1440) })
}
const locked = (u: UserRow) => u.locked_until !== null && Date.parse(u.locked_until) > Date.now()

function openNew() {
  Object.assign(form, { username: '', display_name: '', email: '', role: 'viewer', active: true })
  reset()
  panel.value = { mode: 'new' }
}
function openEdit(user: UserRow) {
  Object.assign(form, {
    username: user.username,
    display_name: user.display_name,
    email: user.email ?? '',
    role: user.role,
    active: user.active,
  })
  reset()
  panel.value = { mode: 'edit', user }
}
function reset() {
  error.value = null
  issued.value = null
  confirmReset.value = false
  copied.value = false
}
const valid = computed(
  () =>
    form.display_name.trim().length > 0 &&
    (panel.value?.mode !== 'new' || USERNAME.test(form.username)) &&
    (!form.email || /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email)),
)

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
const save = () =>
  run(async () => {
    const p = panel.value
    if (!p) return
    const email = form.email.trim() || null
    if (p.mode === 'new') {
      issued.value = await api.createUser({
        username: form.username,
        display_name: form.display_name.trim(),
        email,
        role: form.role,
      })
    } else {
      const user = await api.updateUser(p.user.id, {
        display_name: form.display_name.trim(),
        email,
        role: form.role,
        active: form.active,
      })
      panel.value = { mode: 'edit', user }
      if (user.id === auth.me?.id) await auth.load(true)
    }
  })
const resetPassword = () =>
  run(async () => {
    if (panel.value?.mode !== 'edit') return
    issued.value = await api.resetPassword(panel.value.user.id)
    confirmReset.value = false
  })
async function copy() {
  if (!issued.value) return
  try {
    await navigator.clipboard.writeText(issued.value.temporary_password)
    copied.value = true
  } catch {
    /* the password is visible to copy by hand */
  }
}
const errorText = (code: string) =>
  ['username_taken', 'last_admin', 'own_account'].includes(code)
    ? t(`users.error.${code}`)
    : t('common.error')
</script>

<template>
  <div class="flex flex-col gap-4">
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-base font-semibold">{{ t('admin.section.users') }}</h2>
        <p class="text-sm text-ink-2">{{ t('users.subtitle') }}</p>
      </div>
      <button type="button" class="btn-primary" @click="openNew">{{ t('users.new') }}</button>
    </header>

    <p v-if="loader.error.value" class="text-sm text-warn" role="alert">{{ t('common.error') }}</p>
    <div v-else-if="!loader.data.value" class="h-40 animate-pulse rounded-lg bg-sunken" aria-busy="true" />
    <!-- one card per account (UX-013) -->
    <template v-else>
      <p class="num text-xs text-ink-2" data-testid="users-summary">{{ t('users.summary', summary) }}</p>
      <ul class="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" data-testid="user-cards">
        <li
          v-for="u in sorted"
          :key="u.id"
          class="flex flex-col gap-3 rounded-lg border bg-surface p-4"
          :class="u.active ? 'border-line' : 'border-dashed border-line-strong bg-transparent'"
        >
          <div class="flex items-start gap-3">
            <span
              class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-semibold"
              :class="u.active ? 'bg-accent-soft text-accent' : 'bg-sunken text-ink-3'"
              aria-hidden="true"
              >{{ initials(u.display_name) }}</span
            >
            <div class="min-w-0 flex-1">
              <p class="truncate font-medium" :class="u.active ? 'text-ink' : 'text-ink-2'">
                {{ u.display_name }}
                <span v-if="u.id === auth.me?.id" class="text-xs font-normal text-ink-3"
                  >({{ t('users.you') }})</span
                >
              </p>
              <p class="truncate text-xs text-ink-3">{{ u.username }}{{ u.email ? ` · ${u.email}` : '' }}</p>
            </div>
            <span
              class="shrink-0 rounded px-1.5 py-0.5 text-xs"
              :class="u.role === 'admin' ? 'bg-accent-soft text-accent' : 'bg-sunken text-ink-2'"
              >{{ t(`role.${u.role}`) }}</span
            >
          </div>
          <dl class="grid grid-cols-2 gap-3 border-t border-line pt-3 text-xs">
            <div class="min-w-0">
              <dt class="text-[0.6875rem] text-ink-3">{{ t('users.status') }}</dt>
              <dd class="mt-0.5 flex items-start gap-1.5" :class="statusOf(u).tone">
                <span aria-hidden="true" class="w-3 shrink-0 text-center">{{ statusOf(u).mark }}</span>
                <span class="min-w-0">{{ statusOf(u).text }}</span>
              </dd>
            </div>
            <div class="min-w-0">
              <dt class="text-[0.6875rem] text-ink-3">{{ t('users.lastLogin') }}</dt>
              <dd class="mt-0.5">
                <template v-if="u.last_login_at">
                  <span class="text-ink-2">{{ t('users.ago', { d: ago(u.last_login_at) }) }}</span>
                  <span class="num block text-[0.6875rem] text-ink-3">{{ formatUtc(u.last_login_at) }}</span>
                </template>
                <span v-else class="text-ink-3">{{ t('users.never') }}</span>
              </dd>
            </div>
          </dl>
          <button type="button" class="btn mt-auto self-end py-1 text-xs" @click="openEdit(u)">
            {{ t('users.edit') }}
          </button>
        </li>
      </ul>
    </template>

    <SidePanel
      :open="panel !== null"
      :title="panel?.mode === 'new' ? t('users.new') : t('users.editTitle', { name: form.display_name })"
      :subtitle="panel?.mode === 'edit' ? panel.user.username : undefined"
      @close="panel = null"
    >
      <div class="flex flex-col gap-4 py-1">
        <div
          v-if="issued"
          class="flex flex-col gap-2 rounded-lg border border-accent/40 bg-accent-soft p-4"
          role="status"
        >
          <p class="text-sm font-medium text-ink">
            {{ t('users.issued', { name: issued.user.display_name }) }}
          </p>
          <div class="flex items-center gap-2">
            <code class="num flex-1 rounded-md border border-line bg-surface px-3 py-2 text-sm select-all">{{
              issued.temporary_password
            }}</code>
            <button type="button" class="btn" @click="copy">
              {{ copied ? t('users.copied') : t('users.copy') }}
            </button>
          </div>
          <p class="text-xs text-ink-2">{{ t('users.issuedNote') }}</p>
          <button type="button" class="btn self-start" @click="panel = null">{{ t('common.close') }}</button>
        </div>

        <form v-else class="flex flex-col gap-4" novalidate @submit.prevent="save">
          <p v-if="error" class="rounded-md border border-bad/40 bg-bad/10 px-3 py-2 text-sm" role="alert">
            {{ errorText(error) }}
          </p>
          <label v-if="panel?.mode === 'new'" class="flex flex-col gap-1.5">
            <span class="label">{{ t('users.username') }}</span>
            <input
              v-model="form.username"
              class="input"
              autocapitalize="none"
              spellcheck="false"
              :aria-invalid="form.username !== '' && !USERNAME.test(form.username)"
            />
            <span class="text-xs text-ink-3">{{ t('users.usernameHint') }}</span>
          </label>
          <label class="flex flex-col gap-1.5">
            <span class="label">{{ t('users.displayName') }}</span>
            <input v-model="form.display_name" class="input" />
          </label>
          <label class="flex flex-col gap-1.5">
            <span class="label"
              >{{ t('users.email') }}
              <span class="font-normal text-ink-3">· {{ t('users.optional') }}</span></span
            >
            <input v-model="form.email" class="input" type="email" autocomplete="off" />
          </label>
          <fieldset class="flex flex-col gap-2">
            <legend class="label mb-1.5">{{ t('users.role') }}</legend>
            <label
              v-for="r in ['viewer', 'admin'] as Role[]"
              :key="r"
              class="flex cursor-pointer gap-3 rounded-md border px-3 py-2.5"
              :class="form.role === r ? 'border-accent bg-accent-soft' : 'border-line'"
            >
              <input
                v-model="form.role"
                type="radio"
                name="role"
                :value="r"
                class="mt-0.5 accent-[var(--s-accent)]"
              />
              <span>
                <span class="block text-sm font-medium">{{ t(`role.${r}`) }}</span>
                <span class="block text-xs text-ink-2">{{ t(`users.roleHint.${r}`) }}</span>
              </span>
            </label>
          </fieldset>
          <label v-if="panel?.mode === 'edit'" class="flex items-start gap-3">
            <input v-model="form.active" type="checkbox" class="mt-0.5 accent-[var(--s-accent)]" />
            <span>
              <span class="block text-sm">{{ t('users.activeLabel') }}</span>
              <span class="block text-xs text-ink-3">{{ t('users.activeHint') }}</span>
            </span>
          </label>
          <div class="flex flex-wrap gap-2 border-t border-line pt-4">
            <button type="submit" class="btn-primary" :disabled="!valid || busy">
              {{ panel?.mode === 'new' ? t('users.create') : t('users.save') }}
            </button>
            <button type="button" class="btn" @click="panel = null">{{ t('users.cancel') }}</button>
          </div>
          <div v-if="panel?.mode === 'edit'" class="flex flex-col gap-2 border-t border-line pt-4">
            <p class="label">{{ t('users.resetTitle') }}</p>
            <p class="text-xs text-ink-3">{{ t('users.resetHint') }}</p>
            <div v-if="confirmReset" class="flex flex-wrap items-center gap-2">
              <span class="text-sm">{{ t('users.resetConfirm', { name: form.display_name }) }}</span>
              <button type="button" class="btn-danger" :disabled="busy" @click="resetPassword">
                {{ t('users.resetYes') }}
              </button>
              <button type="button" class="btn" @click="confirmReset = false">{{ t('users.cancel') }}</button>
            </div>
            <button v-else type="button" class="btn self-start" @click="confirmReset = true">
              {{ t('users.reset') }}
            </button>
          </div>
        </form>
      </div>
    </SidePanel>
  </div>
</template>
