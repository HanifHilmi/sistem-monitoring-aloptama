// Turning on a station's agreed rules together (FR-DQ-010, approved from a mockup on 2026-12-24): the bar, the count
// over the history, the check sheet and what is left afterwards. Sample data.
import type { Page } from '@playwright/test'
import { expect, expectNoPageScroll, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: never writes to a deployed site')

const slow = { timeout: 20_000 } // a sample count or check takes 5 s, and a busy computer works out the sample slowly

async function open(page: Page, t: (key: string) => string) {
  await page.goto('/login?next=/admin/rules')
  await signIn(page, t)
  await expect(page.getByTestId('agreed-banner')).toBeVisible(slow)
}
const chips = (page: Page, text: string) => page.getByTestId('rule-chip').filter({ hasText: text })

test.describe('Agreed rules', () => {
  test.slow() // each one waits for one or two sample jobs

  test('are counted first, and nothing changes until the Admin approves', async ({ page, t }) => {
    await open(page, t)
    const proposed = await chips(page, t('rules.state.proposed')).count()
    await page.getByTestId('agreed-start').click()
    await expect(page.getByTestId('agreed-progress')).toContainText(t('rules.agreed.counting'))

    // The count is a job of its own: it goes on while the page is closed.
    await page.reload()
    await expect(page.getByTestId('agreed-progress')).toBeVisible()
    const sheet = page.getByTestId('agreed-review')
    await expect(sheet).toBeVisible(slow)
    await expect(chips(page, t('rules.state.proposed'))).toHaveCount(proposed)

    const button = page.getByTestId('agreed-on')
    await expect(button).toContainText(String(proposed + 1)) // and one that is on gets a new limit
    await expect(sheet).toContainText(t('rules.agreed.factLimits').split(' | ')[0]!.replace('{n}', '1'))
    const baro = sheet.getByTestId('agreed-sensor').filter({ hasText: 'Barometer' })
    await baro.getByRole('button').click()
    await expect(baro).toContainText('995')
    await expect(baro).toContainText(/1[.,]?000/)
    await expectNoPageScroll(page)

    await sheet.getByRole('button', { name: t('rules.agreed.cancel') }).click()
    await expect(page.getByTestId('agreed-banner')).toBeVisible()
    await page.getByTestId('agreed-start').click()
    await expect(sheet).toBeVisible() // the count still holds
  })

  test('are turned on together; a sensor left out stays waiting', async ({ page, t }) => {
    await open(page, t)
    await page.getByTestId('agreed-start').click()
    const sheet = page.getByTestId('agreed-review')
    await expect(sheet).toBeVisible(slow)
    const sensors = sheet.getByTestId('agreed-sensor')
    const button = page.getByTestId('agreed-on')
    const before = await button.innerText()
    await sensors.filter({ hasText: 'Barometer' }).getByRole('checkbox').uncheck()
    await expect(button).not.toHaveText(before)
    await button.click()
    await expect(page.getByTestId('agreed-progress')).toContainText(t('rules.agreed.turning'))

    const done = page.getByTestId('agreed-done')
    await expect(done).toBeVisible(slow)
    await expect(done).toContainText(/\b5\b/) // four dew points and one solar radiation
    await expect(page.getByTestId('agreed-banner')).toBeVisible() // the barometer's two
    await expect(chips(page, t('rules.state.proposed'))).toHaveCount(1)
    await expectNoPageScroll(page)
    await done.getByRole('link', { name: t('rules.agreed.toQueue') }).click()
    await expect(page.getByTestId('detection-row').filter({ hasText: 'DEWP' }).first()).toBeVisible()
  })

  test('are counted again when a rule changed in the meantime', async ({ page, t }) => {
    await open(page, t)
    await page.getByTestId('agreed-start').click()
    await expect(page.getByTestId('agreed-review')).toBeVisible(slow)
    // Another Admin saves a rule while the sheet is open.
    await page.evaluate(async () => {
      const rules = (await (await fetch('/api/v1/admin/rules?system=WIDN-CAT3')).json()) as {
        id: number
        type: string
        params: object
        site: null
      }[]
      const stuck = rules.find((r) => r.type === 'stuck')!
      await fetch(`/api/v1/admin/rules/${stuck.id}`, {
        method: 'PUT',
        body: JSON.stringify({ ...stuck, system: 'WIDN-CAT3', params: { minutes: 777 }, enabled: true }),
      })
    })
    await page.getByTestId('agreed-on').click()
    await expect(page.getByTestId('agreed-banner')).toContainText(t('rules.agreed.changed'))
    await expect(page.getByTestId('agreed-review')).toHaveCount(0)
  })
})

test("AWS Digi's long field names stay in their column", async ({ page, t }) => {
  await page.addInitScript(() => localStorage.setItem('simola.admin.system', 'DIGI-AWS'))
  await page.goto('/login?next=/admin/rules')
  await signIn(page, t)
  const rows = page.getByTestId('rule-field')
  await expect(rows.filter({ hasText: 'wind_direction_prevailing_60' })).toBeVisible(slow)
  // The name's column is the row's first child; what doesn't fit it runs under the rules beside it.
  const over = await rows.evaluateAll(
    (all) =>
      all.filter((r) => r.firstElementChild!.scrollWidth > r.firstElementChild!.clientWidth + 1).length,
  )
  expect(over).toBe(0)
})
