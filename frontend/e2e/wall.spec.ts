// The wall screen of all systems (FR-DSH-015): read from across the room, touched by nobody. It must name the system
// that has a problem, never say "normal" on old news, and keep everything on one screen.
import type { Page } from '@playwright/test'
import { expect, expectNoPageScroll, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'uses states of the sample')

const column = (page: Page, name: string) => page.getByRole('region', { name })
const scene = (page: Page, key: string, value: string) =>
  page.addInitScript(([k, v]) => localStorage.setItem(k!, v!), [key, value])
const offline = (page: Page) =>
  page.addInitScript(() => sessionStorage.setItem('simola.sample.widb', 'offline'))
async function signedIn(page: Page, t: (key: string) => string) {
  await page.goto('/login?next=/wall')
  await signIn(page, t, 'siti')
  await expect(page.getByTestId('wall')).toBeVisible()
}

/** Parts whose content doesn't fit, and the smallest text on the screen (px). */
const measure = (page: Page) =>
  page.evaluate(() => {
    // the parts that would cut off what doesn't fit
    const parts =
      '[data-testid="wall"], [data-testid="wall-column"], [data-testid="wall-column"] > div, [data-testid="wall-foot"]'
    const over = [...document.querySelectorAll(parts)]
      .filter((e) => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)
      .map((e) => e.getAttribute('data-testid') ?? 'part of a column')
    const sizes = [...document.querySelectorAll('[data-testid="wall"] *')]
      .filter(
        (e) =>
          !e.closest('.sr-only') && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim()),
      )
      .map((e) => parseFloat(getComputedStyle(e).fontSize))
    const page = document.documentElement
    return { over, smallest: Math.min(...sizes), scrolls: page.scrollHeight > page.clientHeight + 1 }
  })

test('all systems stand side by side, and all is well', async ({ page, t }) => {
  await scene(page, 'simola-sample-wall', 'normal')
  await page.goto('/wall')
  await expect(page.getByTestId('wall-total')).toContainText(t('wall.allNormal'))
  await expect(page.getByTestId('wall-column')).toHaveCount(3)
  for (const name of ['AWOS CAT.III WIDN', 'AWOS CAT.I WIDB', 'AWS Digi'])
    await expect(column(page, name).getByTestId('wall-state')).toContainText(t('wall.normal'))
  await expect(page.getByTestId('wall-clock')).toContainText(/\d\d:\d\dUTC/)
  // a screen for everyone: no menu, and nothing that needs a sign-in
  await expect(page.getByRole('navigation')).toHaveCount(0)
  await expect(page.getByTestId('wall-foot')).toHaveCount(0)
  await expect(page.getByTestId('wall')).not.toContainText('METAR')
  await expectNoPageScroll(page)
})

test('a problem colours its own system only, and says since when', async ({ page, t }) => {
  await scene(page, 'simola-sample-wall', 'cdp2')
  await offline(page)
  await page.goto('/wall')
  const widn = column(page, 'AWOS CAT.III WIDN')
  await expect(widn).toHaveAttribute('data-tone', 'major')
  await expect(widn.getByTestId('wall-problem')).toContainText('CDP2')
  await expect(widn).toContainText(t('wall.for.m').replace('{m}', '17'))
  await expect(widn).toContainText(t('wall.noData'))
  // no connection: the sensors are unknown, not broken, and the station's name isn't said twice
  const widb = column(page, 'AWOS CAT.I WIDB')
  await expect(widb).toHaveAttribute('data-tone', 'major')
  await expect(widb.getByTestId('wall-problem')).not.toContainText('WIDB')
  await expect(widb.locator('[data-status]')).toHaveCount(6)
  await expect(widb.locator('[data-status="unknown"]')).toHaveCount(6)
  await expect(column(page, 'AWS Digi')).toHaveAttribute('data-tone', 'ok')
  await expect(page.getByTestId('wall-total')).toContainText(/^\s*2 /)
  await expectNoPageScroll(page)
})

test('more problems than fit: the worst ones by name, the rest as a number', async ({ page, t }) => {
  await scene(page, 'simola-sample-wall', 'many')
  await page.goto('/wall')
  const widn = column(page, 'AWOS CAT.III WIDN')
  await expect(widn.getByTestId('wall-problem')).toHaveCount(3)
  await expect(widn).toContainText(t('wall.more').split(' | ').at(-1)!.replace('{n}', '2'))
  await expect(widn.locator('[data-status="no_data"]')).toHaveCount(7)
  await expect(widn.locator('[data-status="field_missing"]')).toHaveCount(2)
})

test('signed in, the METARs and the network lines stand at the foot', async ({ page, t }) => {
  await page.clock.install({ time: '2027-01-02T10:20:00Z' })
  await scene(page, 'simola-sample-wall', 'normal')
  await scene(page, 'simola-sample-network', 'lan-down')
  await signedIn(page, t)
  const foot = page.getByTestId('wall-foot')
  await expect(foot.getByTestId('wall-metar').first()).toContainText('METAR WIDN')
  await expect(foot.getByTestId('wall-lamp').filter({ hasText: t('wall.lan') })).toHaveAttribute(
    'data-tone',
    'bad',
  )
  await expect(foot.getByTestId('wall-lamp').filter({ hasText: t('wall.wlan') })).toHaveAttribute(
    'data-tone',
    'ok',
  )
  // it's the line that is down, not a system: the counter says so, and no column does
  await expect(page.getByTestId('wall-total')).not.toContainText(t('wall.allNormal'))
  await expect(column(page, 'AWOS CAT.III WIDN')).toHaveAttribute('data-tone', 'ok')
  await expectNoPageScroll(page)
})

test('a SPECI since the last METAR stands there in its place', async ({ page, t }) => {
  await page.clock.install({ time: '2027-01-02T10:45:00Z' })
  await signedIn(page, t)
  await expect(page.getByTestId('wall-metar').first()).toContainText('SPECI WIDN')
  // WIDB's sample ends weeks ago: the last report is named by its own kind, with its time
  await expect(page.getByTestId('wall-metar').nth(1)).toContainText(/(METAR|SPECI) .*WIDB .*UTC/)
})

test('when the sign-in runs out, the public view comes back by itself', async ({ page, t }) => {
  await page.clock.install()
  await signedIn(page, t)
  await expect(page.getByTestId('wall-foot')).toBeVisible()
  await page.evaluate(() => {
    const kept = JSON.parse(sessionStorage.getItem('simola.mock.accounts')!) as object
    sessionStorage.setItem('simola.mock.accounts', JSON.stringify({ ...kept, session: null }))
  })
  await page.clock.runFor(65_000)
  await expect(page.getByTestId('wall-foot')).toHaveCount(0)
  await expect(page.getByTestId('wall-column')).toHaveCount(3)
  await expect(page.getByTestId('wall-lost')).toHaveCount(0)
})

test('without new data the screen says so, instead of staying green', async ({ page, t }) => {
  await scene(page, 'simola-sample-wall', 'normal')
  await page.clock.install()
  await page.goto('/wall')
  await page.clock.runFor(2000)
  await expect(page.getByTestId('wall-total')).toContainText(t('wall.allNormal'))
  await page.evaluate(() => {
    const real = window.fetch
    Object.assign(window, { back: () => (window.fetch = real) })
    window.fetch = () => Promise.reject(new TypeError('no network'))
  })
  await page.clock.runFor(4 * 60_000)
  const banner = page.getByTestId('wall-lost')
  await expect(banner).toContainText(t('wall.lost').split('{')[0]!.trim())
  await expect(page.getByTestId('wall-column')).toHaveCount(3)
  // and it recovers by itself
  await page.evaluate(() => (window as unknown as { back: () => void }).back())
  await page.clock.runFor(60_000)
  await expect(banner).toHaveCount(0)
})

test('everything stays on one screen, at every size a TV has', async ({ page, t, isMobile }) => {
  test.skip(isMobile, 'a phone scrolls')
  await scene(page, 'simola-sample-wall', 'many')
  await offline(page)
  await signedIn(page, t)
  await expect(page.getByTestId('wall-foot')).toBeVisible()
  for (const [width, height] of [
    [1920, 1080],
    [1366, 768],
    [1280, 720],
    [3840, 2160],
    [1080, 1920],
  ] as const) {
    await page.setViewportSize({ width, height })
    await expect
      .poll(() => measure(page), { message: `${width} × ${height}` })
      .toMatchObject({ over: [], scrolls: false })
  }
})

test('on a full HD screen nothing is smaller than 22 px while all is well', async ({ page, isMobile }) => {
  test.skip(isMobile, 'about a TV')
  await scene(page, 'simola-sample-wall', 'normal')
  await page.setViewportSize({ width: 1920, height: 1080 })
  await page.goto('/wall')
  await expect(page.getByTestId('wall-month')).toHaveCount(3)
  await expect.poll(async () => (await measure(page)).smallest).toBeGreaterThanOrEqual(21.9)
})

test("each system's own board is a wall screen too, and says which system it is", async ({ page }) => {
  for (const [code, name] of [
    ['WIDN-CAT3', 'AWOS CAT.III WIDN'],
    ['WIDB-CAT1', 'AWOS CAT.I WIDB'],
    ['DIGI-AWS', 'AWS Digi'],
  ] as const) {
    await page.goto(`/wall/${code}`)
    await expect(page.getByRole('heading', { level: 1 })).toContainText(`${name} ·`)
    await expectNoPageScroll(page)
  }
})
