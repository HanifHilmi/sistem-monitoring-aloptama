import { createRouter, createWebHistory } from 'vue-router'
import type { Role } from '@/api/types'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import { DEFAULT_SYSTEM } from '@/stores/live'
import { boardPath, sitePath } from '@/utils/paths'

declare module 'vue-router' {
  interface RouteMeta {
    /** a wall screen: all systems with a head of its own, or one system's board under the app's */
    wall?: 'all' | 'board'
    /** least role that may open the page (PRD §5.4); the server checks again on every request */
    role?: Role
  }
}

const site = (slug: unknown) => sitePath(DEFAULT_SYSTEM, String(slug))

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    // Dashboard: every system at a glance.
    { path: '/', name: 'overview', component: () => import('@/views/OverviewView.vue') },
    { path: '/systems/:code', name: 'board', component: () => import('@/views/BoardView.vue'), props: true },
    {
      path: '/systems/:code/sites/:slug',
      name: 'site',
      component: () => import('@/views/SiteView.vue'),
      props: true,
    },
    // One sensor, and one piece of supporting equipment (FR-REG-008). Other applications link to these two addresses.
    {
      path: '/systems/:code/sites/:slug/components/:type',
      name: 'component',
      component: () => import('@/views/ComponentView.vue'),
      props: true,
      meta: { role: 'viewer' },
    },
    {
      path: '/systems/:code/equipment/:item',
      name: 'equipment',
      component: () => import('@/views/EquipmentView.vue'),
      props: true,
      meta: { role: 'viewer' },
    },
    // The drawing of its topology (FR-REG-010): everybody sees the names and lines, signed-in users the details.
    {
      path: '/systems/:code/topology',
      name: 'topology',
      component: () => import('@/views/TopologyView.vue'),
      props: true,
    },
    {
      path: '/systems/:code/data-quality',
      name: 'quality',
      component: () => import('@/views/DataQualityView.vue'),
      props: true,
    },
    {
      path: '/systems/:code/definitions',
      name: 'definitions',
      component: () => import('@/views/DefinitionsView.vue'),
      props: true,
    },
    { path: '/definitions', redirect: `${boardPath(DEFAULT_SYSTEM)}/definitions` },
    {
      path: '/systems/:code/reports',
      name: 'reports',
      component: () => import('@/views/ReportsView.vue'),
      props: true,
      meta: { role: 'viewer' },
    },
    {
      path: '/systems/:code/alarms',
      name: 'alarms',
      component: () => import('@/views/AlarmsView.vue'),
      props: true,
      meta: { role: 'viewer' },
    },
    {
      path: '/systems/:code/exports',
      name: 'exports',
      component: () => import('@/views/ExportsView.vue'),
      props: true,
      meta: { role: 'viewer' },
    },
    {
      path: '/network',
      name: 'network',
      component: () => import('@/views/NetworkView.vue'),
      meta: { role: 'viewer' },
    },
    // Wall screens / TVs: no controls, larger type, they refresh themselves. All systems on one screen (FR-DSH-015), and
    // one system's board of the current month.
    { path: '/wall', name: 'wall', component: () => import('@/views/WallView.vue'), meta: { wall: 'all' } },
    {
      path: '/wall/:code',
      name: 'wall-board',
      component: () => import('@/views/BoardView.vue'),
      props: (to) => ({ wall: true, code: String(to.params.code) }),
      meta: { wall: 'board' },
    },
    {
      path: '/internal/health',
      name: 'health',
      component: () => import('@/views/HealthView.vue'),
      meta: { role: 'viewer' },
    },

    // Accounts (R2.1)
    { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue') },
    {
      path: '/account/password',
      name: 'password',
      component: () => import('@/views/PasswordView.vue'),
      meta: { role: 'viewer' },
    },
    { path: '/forbidden', name: 'forbidden', component: () => import('@/views/ForbiddenView.vue') },
    {
      path: '/admin',
      component: () => import('@/views/admin/AdminLayout.vue'),
      meta: { role: 'admin' },
      children: [
        { path: '', redirect: { name: 'admin-users' } },
        { path: 'users', name: 'admin-users', component: () => import('@/views/admin/UsersView.vue') },
        { path: 'keys', name: 'admin-keys', component: () => import('@/views/admin/KeysView.vue') },
        { path: 'audit', name: 'admin-audit', component: () => import('@/views/admin/AuditView.vue') },
        { path: 'jobs', name: 'admin-jobs', component: () => import('@/views/admin/JobsView.vue') },
        { path: 'flags', name: 'admin-flags', component: () => import('@/views/admin/FlagsView.vue') },
        { path: 'review', name: 'admin-review', component: () => import('@/views/admin/ReviewView.vue') },
        { path: 'rules', name: 'admin-rules', component: () => import('@/views/admin/RulesView.vue') },
        {
          path: 'alarms',
          name: 'admin-alarms',
          component: () => import('@/views/admin/AlarmMappingView.vue'),
        },
        {
          path: 'calibration',
          name: 'admin-calibration',
          component: () => import('@/views/admin/CalibrationView.vue'),
        },
        {
          path: 'settings',
          name: 'admin-settings',
          component: () => import('@/views/admin/SettingsView.vue'),
        },
        {
          path: 'mandatory',
          name: 'admin-mandatory',
          component: () => import('@/views/admin/MandatoryView.vue'),
        },
        {
          path: 'components',
          name: 'admin-components',
          component: () => import('@/views/admin/ComponentsView.vue'),
        },
      ],
    },

    // Earlier SIMOLA and v2 paths (PRD §14.4)
    { path: '/sites/:slug', redirect: (to) => site(to.params.slug) },
    { path: '/cat3', redirect: boardPath(DEFAULT_SYSTEM) },
    { path: '/cat3/system', redirect: boardPath(DEFAULT_SYSTEM) },
    { path: '/cat3/runway/:slug', redirect: (to) => site(to.params.slug) },
    { path: '/runway/:slug', redirect: (to) => site(to.params.slug) },
    { path: '/cat3/metar', redirect: `${boardPath(DEFAULT_SYSTEM)}/reports` },
    { path: '/dashboard', redirect: '/' },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

// Pages for Viewers and Admins need a session; a temporary password must be changed first (FR-AUTH-003).
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.load()
  if (auth.me?.must_change_password && to.name !== 'password' && to.name !== 'login')
    return { name: 'password' }
  // Signed-in users skip the sign-in page and go where they were headed.
  if (to.name === 'login' && auth.me) {
    const next = typeof to.query.next === 'string' ? to.query.next : '/'
    return next.startsWith('/') && !next.startsWith('//') ? next : '/'
  }
  const need = to.meta.role
  if (!need) return true
  if (!auth.me) return { name: 'login', query: { next: to.fullPath } }
  if (need === 'admin' && !auth.isAdmin) return { name: 'forbidden' }
  // A link that names a system chooses it for the Admin area; the address goes on without it (FR-ADM-001).
  if (to.path.startsWith('/admin') && to.query.system !== undefined) {
    const { system, ...query } = to.query
    if (typeof system === 'string') useAdminStore().choose(system)
    return { path: to.path, query, hash: to.hash }
  }
  return true
})
