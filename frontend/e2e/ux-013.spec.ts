// UX-013 (Product Owner, 2026-12-15): no plain tables on screens. Values are strips, bars, ranges and marks, with a
// read-out of the item pointed at or selected; tables are for exports. The reworked screens were approved from
// before/after screenshots on 2026-12-15 (docs/design/ux-013.md), the anemometer keeping its wind rose.
import type { Page } from '@playwright/test'
import { BOARD, expect, expectNoPageScroll, hasAccount, signIn, site, test } from './fixtures'

const noTable = (page: Page) => expect(page.locator('main table')).toHaveCount(0)

test.describe('Screens without tables (UX-013)', () => {
  test('a sensor block: a tile per field, gust events on the time axis, the wind rose', async ({
    page,
    t,
  }) => {
    await page.goto(`${site('04')}?w=7d`)
    const gusts = page.getByRole('region', { name: t('gust.title') })
    await expect(gusts).toBeVisible()
    // a week has gust events: each one a bar, the strongest read out first, any other on selecting it
    const bars = gusts.getByTestId('gust-bars').locator('button[aria-pressed]') // the bars, not ‹ ›
    await expect(bars.first()).toBeVisible()
    await expect(gusts.getByTestId('gust-card')).toContainText('kt')
    // The last bar: on a phone a week is ~2 px an hour, so a gust an hour after another covers its 4 px bar, and
    // which gusts fall in the week depends on the day the test runs. The last one is never covered.
    await bars.last().click()
    await expect(bars.last()).toHaveAttribute('aria-pressed', 'true')
    // opening wind speed shows its chart with the wind rose next to it
    const tile = page
      .getByTestId('field-tiles')
      .getByRole('button', { name: /\bWS\b/ })
      .first()
    await tile.click()
    await expect(tile).toHaveAttribute('aria-expanded', 'true')
    await expect(page.getByRole('img', { name: t('sensor.windRose') }).first()).toBeVisible()
    await expect(page.getByText('10–20 kt', { exact: true }).first()).toBeVisible()
    await noTable(page)
    await expectNoPageScroll(page)
  })

  test('wind direction: a mean direction and the most frequent one, never an average of degrees', async ({
    page,
    t,
  }) => {
    await page.goto(`${site('04')}?w=24h`)
    const wd = page
      .getByTestId('field-tiles')
      .getByRole('button', { name: /\bWD\b/ })
      .first()
    const figures = wd.getByTestId('direction-figures')
    await expect(figures).toContainText(t('sensor.mean'))
    // "Most often E · 41 %": a 16-point compass name and a share of the minutes
    const often = t('sensor.mostOften').split('{dir}')[0]!.trim()
    await expect(figures).toContainText(often)
    await expect(figures).toContainText(/\b(N|NNE|NE|ENE|E|ESE|SE|SSE|S|SSW|SW|WSW|W|WNW|NW|NNW)\b/)
    await expect(wd).not.toContainText(t('sensor.min'))
    await expect(wd).not.toContainText(t('sensor.max'))
    // wind speed keeps its lowest, mean and highest
    const ws = page
      .getByTestId('field-tiles')
      .getByRole('button', { name: /\bWS\b/ })
      .first()
    await expect(ws).toContainText(t('sensor.min'))
    await expect(ws.getByTestId('direction-figures')).toHaveCount(0)
  })

  test('the reworked pages for signed-in users have no table', async ({ page, t }) => {
    test.skip(!hasAccount(), 'needs SIMOLA_E2E_USER and SIMOLA_E2E_PASSWORD on a deployed site')
    await page.goto(`/login?next=${encodeURIComponent('/internal/health')}`)
    await signIn(page, t, 'siti')
    // health: a strip per feed and a read-out of the one selected
    const feed = page.getByTestId('health-feed-data:CDP1').first()
    await expect(feed).toBeVisible()
    await feed.click()
    await expect(feed).toHaveAttribute('aria-pressed', 'true')
    await expect(page.locator('[data-testid^="health-card-"]').first()).toContainText(
      t('health.feeds.kind.data'),
    )
    await noTable(page)
    await expectNoPageScroll(page)
    for (const path of [
      `${BOARD}/alarms?tab=history`,
      `${BOARD}/exports?kind=minutes`,
      `${BOARD}/definitions`,
    ]) {
      await page.goto(path)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await noTable(page)
    }
    // the export's columns: selecting one reads out its meaning
    await page.goto(`${BOARD}/exports`)
    const chips = page.getByTestId('export-columns').getByRole('button')
    await chips.nth(1).click()
    await expect(page.getByTestId('export-column-card')).toContainText(t('exports.col.scope'))
  })
})

test.describe('Admin screens without tables (UX-013)', () => {
  test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: needs the sample Admin')

  test('accounts as cards, an audit entry as before → after', async ({ page, t }) => {
    await page.goto('/login?next=/admin/users')
    await signIn(page, t)
    await expect(page.getByTestId('user-cards').locator(':scope > li')).toHaveCount(5)
    await expect(page.getByTestId('users-summary')).toBeVisible()
    await noTable(page)
    await expectNoPageScroll(page)

    await page.goto('/admin/audit')
    const entry = page.locator('ol > li > button', { hasText: '→' }).first()
    await entry.click()
    await expect(page.getByTestId('audit-diff').first()).toContainText('→')
    await noTable(page)
  })

  test('mandatory fields: the effect of a change as now and after on one scale', async ({ page, t }) => {
    await page.goto('/login?next=/admin/mandatory')
    await signIn(page, t)
    const atrh = page.locator('li', { hasText: 'ATRH' }).first()
    await atrh.getByRole('button', { name: /DEWP/ }).click()
    const preview = atrh.getByTestId('mandatory-preview')
    await expect(preview).toBeVisible()
    await expect(preview).toContainText('→')
    await noTable(page)
    await expectNoPageScroll(page)
  })
})
