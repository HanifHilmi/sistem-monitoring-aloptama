// The station's networks (FR-NET-004, FR-DSH-010): for signed-in users only. The sample can show a line that is down
// (src/mocks/network.ts), chosen in the browser's store before the page opens.
import type { Page } from '@playwright/test'
import { BOARD, expect, expectNoPageScroll, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: the tests rely on made-up interruptions')

const show = (page: Page, state: string) =>
  page.addInitScript((s) => localStorage.setItem('simola-sample-network', s), state)

async function open(page: Page, t: (key: string) => string, path = '/network') {
  await page.goto(`/login?next=${encodeURIComponent(path)}`)
  await signIn(page, t)
  await expect(page.getByRole('heading', { level: 1, name: t('network.title') })).toBeVisible()
  await expect(page.getByTestId('net-map')).toBeVisible()
}

test.describe('the network page', () => {
  test('the public is asked to sign in, and sees no link to it', async ({ page, t }) => {
    await page.goto('/')
    await expect(page.getByRole('link', { name: t('nav.network'), exact: true })).toHaveCount(0)
    await page.goto('/network')
    await expect(page).toHaveURL(/\/login\?next=/)
  })

  test('is in the menu, and shows the lines, the intranet and AFTN', async ({ page, t, isMobile }) => {
    await page.goto('/login')
    await signIn(page, t)
    await page.waitForURL((u) => !u.pathname.startsWith('/login'))
    if (isMobile || !(await page.getByRole('link', { name: t('nav.network'), exact: true }).isVisible()))
      await page.getByRole('button', { name: t('nav.menu'), exact: true }).click()
    await page.getByRole('link', { name: t('nav.network'), exact: true }).click()
    await expect(page).toHaveURL(/\/network$/)
    for (const line of ['net-lan', 'net-wlan', 'net-intranet'])
      await expect(page.getByTestId(line).locator('[data-state="up"]')).toContainText(t('network.state.up'))
    await expect(page.getByTestId('net-aftn').locator('[data-state="sending"]')).toBeVisible()
    await expect(page.getByTestId('net-exit-lan')).toContainText('Astinet')
    // the AWOS's alarm is named, and doesn't decide the state
    await expect(page.getByTestId('aftn-alarm')).toBeVisible()
    await expect(page.locator('table')).toHaveCount(0)
    await expectNoPageScroll(page)
  })

  test('a line that is down shows where, how long, and among the problems of every system', async ({
    page,
    t,
  }) => {
    await show(page, 'wlan-down')
    await open(page, t)
    await expect(page.getByTestId('net-wlan').locator('[data-state="down"]')).toBeVisible()
    await expect(page.locator('[data-end="wlan"]')).toContainText(t('network.at.provider'))
    const first = page.getByTestId('net-events').locator('li').first()
    await expect(first).toContainText(t('network.why.provider'))
    await expect(first).toContainText(t('network.stillOn'))
    await expect(page.getByTestId('net-lan').locator('[data-state="up"]')).toBeVisible()

    const problem = t('problems.code.net_wlan_down').replace('{cause}', t('network.at.provider'))
    for (const path of [BOARD, '/systems/DIGI-AWS']) {
      await page.goto(path)
      await page.getByRole('button', { name: t('problems.open') }).click()
      await expect(page.getByText(problem)).toBeVisible()
      await page.keyboard.press('Escape')
    }
  })

  test('the periods, and what a place on a bar reads out', async ({ page, t }) => {
    await open(page, t)
    await page.getByRole('button', { name: t('network.period.30d') }).click()
    await expect(page).toHaveURL(/p=30d/)
    await expect(page.getByRole('heading', { name: t('network.events.in.30d') })).toBeVisible()
    const bar = page.getByTestId('net-wlan').getByRole('img').first()
    await bar.click({ position: { x: 5, y: 10 } })
    await expect(page.getByTestId('net-wlan').getByTestId('net-tip')).toContainText('%')
    await expectNoPageScroll(page)
    await page.goto('/network?p=7d')
    await expect(page.getByRole('heading', { name: t('network.events.in.7d') })).toBeVisible()
    await expectNoPageScroll(page)
  })

  test('without an intranet server it says so instead of a state', async ({ page, t }) => {
    await show(page, 'intranet-not-set')
    await open(page, t)
    await expect(page.getByTestId('net-intranet')).toContainText(t('network.state.none_intranet'))
    await expect(page.getByTestId('net-intranet')).toContainText(t('network.intranetNotSet'))
    await expect(page.getByTestId('net-intranet').getByRole('img')).toHaveCount(0)
  })
})
