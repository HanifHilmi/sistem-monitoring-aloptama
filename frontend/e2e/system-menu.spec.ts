// The menus while the list of systems (GET /registry) is on its way or has failed (2026-12-22): a system in SIMOLA must
// never be listed as "coming soon", and a failed request must not leave the menu without systems.
import type { Page } from '@playwright/test'
import { BOARD, expect, matrix, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: the answer is held back in the browser')

declare global {
  interface Window {
    registryAsked: number
    releaseRegistry: () => void
  }
}

/** Holds back every answer to GET /registry until `releaseRegistry()`, after failing the first `failures`. */
const holdRegistry = (page: Page, failures = 0) =>
  page.addInitScript((failFirst) => {
    let answer = window.fetch
    const released = new Promise<void>((resolve) => (window.releaseRegistry = resolve))
    window.registryAsked = 0
    // Sample mode puts its own fetch in place when the app starts: the wrapper goes around that one.
    Object.defineProperty(window, 'fetch', {
      configurable: true,
      get: () => answer,
      set: (sample: typeof fetch) => {
        answer = async (input, init) => {
          if (!String(input).endsWith('/api/v1/registry')) return sample(input, init)
          if (++window.registryAsked <= failFirst) return new Response('{}', { status: 503 })
          await released
          return sample(input, init)
        }
      },
    })
  }, failures)

const asked = (page: Page) => page.evaluate(() => window.registryAsked)

test.describe('the system menus while their list loads', () => {
  for (const failures of [0, 1]) {
    const when = failures ? 'after a failed request' : 'while the answer is slow'
    test(`no system is "coming soon" ${when}, then every system is there`, async ({ page, t, isMobile }) => {
      await holdRegistry(page, failures)
      await page.goto(BOARD)
      await expect(matrix(page, t, isMobile)).toBeVisible() // the page itself doesn't wait for the list
      if (isMobile) await page.getByRole('button', { name: t('nav.menu'), exact: true }).click()
      const nav = isMobile ? page.locator('#mobile-nav') : page.getByRole('banner')
      await expect(nav.getByRole('link', { name: t('nav.dashboard') })).toBeVisible()
      await expect.poll(() => asked(page)).toBe(failures + 1)
      await expect(nav.getByTestId('system-soon')).toHaveCount(0)
      await expect(nav.getByText(/AWOS|AWS/)).toHaveCount(0)

      await page.evaluate(() => window.releaseRegistry())
      await expect(nav.getByText(/^\s*AWOS (CAT\.|Kat\. )III/).first()).toBeVisible()
      await expect(nav.getByText(/^\s*AWOS (CAT\.|Kat\. )I(?!I)/).first()).toBeVisible()
      await expect(nav.getByTestId('system-soon')).toHaveCount(1) // only AWS / ARG is still to come
      expect(await asked(page)).toBe(failures + 1)
    })
  }

  test('a menu opened while the first page is still loading stays open', async ({ page, isMobile }) => {
    test.skip(isMobile, 'the system menus are in the top bar on wider screens')
    let arrive!: () => void
    const held = new Promise<void>((resolve) => (arrive = resolve))
    await page.route(/BoardView.*\.js$/, async (route) => {
      await held
      await route.continue()
    })
    await page.goto(BOARD)
    await page.getByTestId('system-menu').first().getByRole('button').click()
    const board = page.getByRole('menu').locator(`a[href="${BOARD}"]`)
    await expect(board).toBeVisible()
    await expect(page.getByRole('grid')).toHaveCount(0) // the page itself isn't there yet
    arrive()
    await expect(page.getByRole('grid').first()).toBeVisible()
    await expect(board).toBeVisible()
    await page.getByRole('menu').locator(`a[href="${BOARD}/data-quality"]`).click()
    await expect(page.getByRole('menu')).toHaveCount(0) // moving to another page still closes it
  })

  test('the Admin system chooser lists nothing as "coming soon" before the list is there', async ({
    page,
    t,
  }) => {
    await holdRegistry(page)
    await page.goto('/login?next=/admin/components')
    await signIn(page, t)
    await page.locator('[data-testid="admin-system"]:visible').click()
    const menu = page.getByRole('menu', { name: t('admin.system.choose') })
    await expect(menu).toContainText(t('admin.system.note'))
    await expect(menu.getByTestId('admin-system-soon')).toHaveCount(0)
    await page.evaluate(() => window.releaseRegistry())
    await expect(menu.getByRole('menuitemradio')).toHaveCount(3)
    await expect(menu.getByTestId('admin-system-soon')).toHaveCount(1)
  })
})
