<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import LiveStrip from '@/components/LiveStrip.vue'
import ProblemsDrawer from '@/components/ProblemsDrawer.vue'
import SimolaMark from '@/components/SimolaMark.vue'
import SystemMenu, { type MenuItem } from '@/components/SystemMenu.vue'
import SystemStatus from '@/components/SystemStatus.vue'
import UserMenu from '@/components/UserMenu.vue'
import { usePolling } from '@/composables/usePolling'
import { setLocale, type Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { useDisplayStore } from '@/stores/display'
import { DEFAULT_SYSTEM, useLiveStore } from '@/stores/live'
import { useAdminStore } from '@/stores/admin'
import { boardPath, sitePath, topologyPath } from '@/utils/paths'
import { shortName, upcoming as stillToCome } from '@/utils/systems'
import { applyTheme, savedTheme, type ThemeChoice } from '@/utils/theme'

const { t, locale } = useI18n()
const route = useRoute()
const display = useDisplayStore()
const auth = useAuthStore()
const live = useLiveStore()
const admin = useAdminStore()
const problemsOpen = ref(false)
const menuOpen = ref(false)

onMounted(async () => {
  void display.loadSettings()
  const systems = await display.loadRegistry()
  live.setSystems(systems.map((s) => s.code)) // every system's menu shows its own live state
  void live.refresh()
})
// Live status follows the system on screen: the one in the address, the one being changed in Admin, or the default
// system's on the Dashboard and wall screen.
const routeCode = computed(() =>
  typeof route.params.code === 'string'
    ? route.params.code
    : route.path.startsWith('/admin')
      ? admin.system
      : DEFAULT_SYSTEM,
)
watch(routeCode, (c) => live.show(c))
// A page starts afresh when you move to another system (a Runway page to the other system's Runway page, Reports to
// Reports): nothing of the previous system's stays on it, and its loading starts again for the system chosen.
const pageKey = computed(() => (typeof route.params.code === 'string' ? route.params.code : ''))
usePolling(() => live.refresh(), 30_000)
// Signing in or out changes what the Problems list holds (AWOS alarms, pending suspects): refresh it at once.
watch(
  () => auth.role,
  (role) => {
    if (!role) live.forget()
    void live.refresh()
  },
)

// The wall screens: one system's board keeps a slim top bar, the screen of all systems has a head of its own.
const wall = computed(() => route.meta.wall === 'board')
const wallAll = computed(() => route.meta.wall === 'all')
watch(
  [wall, wallAll],
  ([board, all]) => {
    document.documentElement.classList.toggle('wall', board)
    document.documentElement.classList.toggle('wall-all', all)
  },
  { immediate: true },
)

const theme = ref<ThemeChoice>(savedTheme())
applyTheme(theme.value)
const THEMES: ThemeChoice[] = ['system', 'light', 'dark']
function cycleTheme() {
  theme.value = THEMES[(THEMES.indexOf(theme.value) + 1) % THEMES.length]!
  applyTheme(theme.value)
}
const otherLocale = computed<Locale>(() => (locale.value === 'id' ? 'en' : 'id'))
const lc = computed(() => locale.value as Locale)
const menus = computed(() =>
  (display.registry ?? []).map((s) => ({
    code: s.code,
    label: shortName(s, lc.value),
    items: [
      { to: boardPath(s.code), label: t('nav.system'), exact: true },
      ...s.sites.map((x) => ({ to: sitePath(s.code, x.slug), label: x.name[lc.value] })),
      // Its topology (FR-REG-010): the public has something to see only once an Admin has saved a drawing.
      ...(auth.canView || s.topology ? [{ to: topologyPath(s.code), label: t('nav.topology') }] : []),
      // METAR, MET REPORT and TAF are for signed-in users (D:RPT); an AWS has no AWOS report or alarm logs (AWS Digi)
      ...(auth.canView && s.logs !== false
        ? [{ to: `/systems/${s.code}/reports`, label: t('nav.reports') }]
        : []),
      { to: `/systems/${s.code}/data-quality`, label: t('nav.quality') },
      { to: `/systems/${s.code}/definitions`, label: t('nav.definitions') },
      // The alarm viewer is for signed-in users (OPEN-13).
      ...(auth.canView && s.logs !== false
        ? [{ to: `/systems/${s.code}/alarms`, label: t('nav.alarms') }]
        : []),
      // Exports are for signed-in users (FR-EXP-003).
      ...(auth.canView ? [{ to: `/systems/${s.code}/exports`, label: t('nav.exports') }] : []),
    ] as MenuItem[],
    later: [] as string[],
  })),
)
// Systems SIMOLA will monitor later: greyed out in the menu, with a "coming soon" note. None until the registry has
// been read: a system in SIMOLA must never look as if it were still to come.
const upcoming = computed(() =>
  stillToCome(display.registry).map((u) => ({ code: u.code, label: t(`nav.upcoming.${u.key}`) })),
)
</script>

<template>
  <div class="flex min-h-screen flex-col">
    <a href="#main" class="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:p-2">{{
      t('nav.skip')
    }}</a>
    <header v-if="!wallAll" class="sticky top-0 z-30 border-b border-line bg-surface">
      <div
        class="mx-auto flex h-12 items-center gap-3 px-3 sm:px-5"
        :class="wall ? 'max-w-none' : 'max-w-[100rem]'"
      >
        <RouterLink to="/" class="flex shrink-0 items-center gap-2 max-sm:min-h-10" @click="menuOpen = false">
          <SimolaMark class="h-5 w-auto text-accent" data-testid="brand-mark" />
          <span class="text-sm font-semibold tracking-tight">SIMOLA</span>
        </RouterLink>
        <nav
          v-if="!wall"
          class="ml-3 hidden items-center gap-1 whitespace-nowrap xl:flex"
          :aria-label="t('nav.menu')"
        >
          <RouterLink
            to="/"
            class="rounded-md px-2.5 py-1.5 text-sm text-ink-2 hover:bg-sunken hover:text-ink"
            exact-active-class="!bg-sunken !text-ink font-medium"
            >{{ t('nav.dashboard') }}</RouterLink
          >
          <SystemMenu
            v-for="m in menus"
            :key="m.code"
            :code="m.code"
            :label="m.label"
            :active="route.params.code === m.code"
            :items="m.items"
            :later="m.later"
          />
          <SystemMenu
            v-for="u in upcoming"
            :key="u.code"
            :code="u.code"
            :label="u.label"
            :active="false"
            :items="[]"
            :later="[]"
            soon
          />
          <RouterLink
            v-if="auth.canView"
            to="/network"
            class="rounded-md px-2.5 py-1.5 text-sm text-ink-2 hover:bg-sunken hover:text-ink"
            active-class="!bg-sunken !text-ink font-medium"
            >{{ t('nav.network') }}</RouterLink
          >
          <RouterLink
            v-if="auth.isAdmin"
            to="/admin"
            class="rounded-md px-2.5 py-1.5 text-sm text-ink-2 hover:bg-sunken hover:text-ink"
            active-class="!bg-sunken !text-ink font-medium"
            >{{ t('admin.title') }}</RouterLink
          >
        </nav>

        <div class="ml-auto flex items-center gap-2">
          <LiveStrip :compact="wall" @problems="problemsOpen = true" />
          <template v-if="!wall">
            <UserMenu />
            <button
              type="button"
              class="icon-btn max-sm:hidden"
              :aria-label="`${t('nav.theme')}: ${t(`nav.themeName.${theme}`)}`"
              :title="t(`nav.themeName.${theme}`)"
              @click="cycleTheme"
            >
              <span aria-hidden="true">{{ theme === 'dark' ? '☾' : theme === 'light' ? '☀' : '◐' }}</span>
            </button>
            <button
              type="button"
              class="icon-btn num max-sm:hidden"
              :aria-label="`${t('nav.language')}: ${t('nav.switchTo')}`"
              @click="setLocale(otherLocale)"
            >
              {{ otherLocale.toUpperCase() }}
            </button>
            <button
              type="button"
              class="icon-btn xl:hidden"
              :aria-expanded="menuOpen"
              aria-controls="mobile-nav"
              :aria-label="t('nav.menu')"
              @click="menuOpen = !menuOpen"
            >
              ☰
            </button>
          </template>
        </div>
      </div>
      <nav
        v-if="menuOpen && !wall"
        id="mobile-nav"
        class="border-t border-line px-3 pb-2 pt-1 xl:hidden"
        :aria-label="t('nav.menu')"
      >
        <RouterLink to="/" class="block py-3 text-sm" @click="menuOpen = false">{{
          t('nav.dashboard')
        }}</RouterLink>
        <div v-for="m in menus" :key="m.code" class="border-t border-line py-1">
          <p class="eyebrow pb-1 pt-2">{{ m.label }}</p>
          <div class="pb-1.5 pl-3 empty:hidden"><SystemStatus :code="m.code" /></div>
          <RouterLink
            v-for="i in m.items"
            :key="i.to"
            :to="i.to"
            class="block py-3 pl-3 text-sm"
            @click="menuOpen = false"
            >{{ i.label }}</RouterLink
          >
          <p v-for="l in m.later" :key="l" class="py-2 pl-3 text-sm text-ink-3">
            {{ l }} <span class="text-[0.6875rem]">· {{ t('nav.later') }}</span>
          </p>
        </div>
        <div v-if="upcoming.length" class="border-t border-line py-1">
          <p
            v-for="u in upcoming"
            :key="u.code"
            class="flex items-center justify-between py-2 text-sm text-ink-3"
            data-testid="system-soon"
          >
            {{ u.label }}
            <span class="rounded bg-sunken px-1.5 py-0.5 text-[0.6875rem]">{{ t('nav.comingSoon') }}</span>
          </p>
        </div>
        <RouterLink
          v-if="auth.canView"
          to="/network"
          class="block border-t border-line py-2.5 text-sm"
          @click="menuOpen = false"
          >{{ t('nav.network') }}</RouterLink
        >
        <RouterLink
          v-if="auth.isAdmin"
          to="/admin"
          class="block border-t border-line py-2.5 text-sm"
          @click="menuOpen = false"
          >{{ t('admin.title') }}</RouterLink
        >
        <div class="flex gap-2 border-t border-line pt-3 pb-1 sm:hidden">
          <button type="button" class="btn flex-1" @click="cycleTheme">
            {{ t('nav.theme') }}: {{ t(`nav.themeName.${theme}`) }}
          </button>
          <button
            type="button"
            class="btn flex-1"
            :aria-label="`${t('nav.language')}: ${t('nav.switchTo')}`"
            @click="setLocale(otherLocale)"
          >
            {{ t('nav.switchTo') }}
          </button>
        </div>
      </nav>
    </header>

    <main
      id="main"
      class="mx-auto w-full flex-1"
      :class="wallAll ? '' : ['px-3 sm:px-5', wall ? 'max-w-none py-3' : 'max-w-[100rem] py-4 sm:py-5']"
    >
      <RouterView :key="pageKey" />
    </main>
    <footer
      v-if="!wall && !wallAll"
      class="border-t border-line px-5 py-2.5 text-center text-[0.6875rem] text-ink-3"
    >
      {{ t('app.footer') }} ·
      <RouterLink to="/definitions" class="tap hover:text-accent hover:underline">{{
        t('app.definitions')
      }}</RouterLink>
    </footer>
    <ProblemsDrawer v-if="!wallAll" :open="problemsOpen" @close="problemsOpen = false" />
  </div>
</template>
