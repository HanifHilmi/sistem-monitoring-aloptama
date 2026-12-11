// AWS Digi (Post-MVP B, docs/design/aws-digi.md, PRD v2.3), in sample mode. The sample holds the AWS Digi server's
// real history files; the periods without connection are assumed (src/mocks/digi.ts): 4 Dec 20:16-20:35 a power cut
// at the server, 10 Dec 06:05-06:47 an illustration of a LAN fault.
import { expect, expectNoPageScroll, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: the tests rely on AWS Digi sample days')

const DIGI = '/systems/DIGI-AWS'
// the sample's state without connection, or with a refused sign-in (src/mocks/digi.ts)
const setMode = (m: string) => sessionStorage.setItem('simola.sample.digi', m)
const before = (s: string, mark: string) => s.slice(0, s.indexOf(mark))

test.describe('AWS Digi', () => {
  test('a third system on the Dashboard, in its own words', async ({ page, t }) => {
    await page.goto('/')
    const panels = page.getByTestId('system-panel')
    await expect(panels).toHaveCount(3)
    const digi = panels.nth(2)
    await expect(digi).toContainText('AWS Digi')
    await expect(digi).toContainText(t('aws.overview.slaMonth'))
    await expect(digi).toContainText(t('aws.overview.olaMonth'))
    await expect(digi).toContainText(`${t('aws.server')} ·`)
    await expect(digi).not.toContainText(t('overview.slaMonth'))
  })

  test('its board: data and sensor availability, the server, the logger and 8 sensors', async ({
    page,
    t,
  }) => {
    await page.goto(`${DIGI}?p=month:2026-12-01`)
    const strip = page.getByRole('region', { name: t('board.kpis') })
    await expect(strip).toContainText(t('aws.kpi.sla'))
    await expect(strip).toContainText(t('aws.kpi.ola'))
    await expect(strip).toContainText(t('aws.kpi.uptimeOf'))
    const grid = page.getByRole('grid').first()
    await expect(grid.getByRole('rowheader', { name: t('aws.kpi.slaShort'), exact: true })).toBeVisible()
    await expect(grid.getByRole('rowheader', { name: 'LOGGER', exact: true })).toBeVisible()
    await expect(grid.getByRole('rowheader', { name: 'EVWIND', exact: true })).toBeVisible()
    // one ultrasonic anemometer gives speed and direction: no separate wind vane
    await expect(grid.getByRole('rowheader', { name: 'VANE', exact: true })).toHaveCount(0)
    await expectNoPageScroll(page)
  })

  test('daily values carry on through a server restart (FR-DSH-014)', async ({ page }) => {
    await page.goto(`${DIGI}?p=month:2026-12-01`)
    const daily = page.getByTestId('daily-values')
    await expect(daily).toBeVisible()
    // three stops in December (3, 4 and 11 Dec), each followed by the server's daily values starting from zero;
    // 4 December: 52.2 mm before the restart at 20:34; the server's own column says 0.0
    const restart = daily.getByTestId('daily-restart')
    await expect(restart).toHaveCount(3)
    await expect(restart.filter({ hasText: '20:16' })).toHaveCount(1)
    await expect(daily.getByTestId('daily-row').filter({ hasText: /52[.,]2/ })).toHaveCount(1)
  })

  test('the gap of 4 December is a power cut or the server stopped', async ({ page, t }) => {
    await page.goto(`${DIGI}?p=month:2026-12-01`)
    await page
      .getByRole('grid')
      .first()
      .getByRole('rowheader', { name: t('aws.kpi.slaShort'), exact: true })
      .click()
    const outages = page.getByTestId('outages')
    await expect(outages).toContainText(t('aws.outages.cause.power_down'))
    await expect(outages).not.toContainText(t('outages.cause.power_down'))
  })

  test('no Reports or Alarms pages in its menu', async ({ page, isMobile }) => {
    test.skip(isMobile, 'the system menus are in the top bar on wider screens')
    await page.goto(DIGI)
    await page.getByTestId('system-menu').nth(2).getByRole('button').first().click()
    await expect(page.locator(`[role="menuitem"][href="${DIGI}/reports"]`)).toHaveCount(0)
    await expect(page.locator(`[role="menuitem"][href="${DIGI}"]`)).toHaveCount(1)
  })

  test('no connection: the notice in its own words, one Problems item', async ({ page, t }) => {
    await page.addInitScript(setMode, 'offline')
    await page.goto(DIGI)
    await expect(page.getByTestId('no-connection')).toContainText(
      before(t('aws.board.noConnection'), '{time}'),
    )
    await page.getByRole('button', { name: t('problems.open') }).click()
    await expect(page.getByRole('dialog')).toContainText(
      before(t('problems.code.server_no_connection').replace('{system}', 'AWS Digi'), ','),
    )
    await expectNoPageScroll(page)
  })

  test('a refused sign-in is said as such (E24)', async ({ page, t }) => {
    await page.addInitScript(setMode, 'signin')
    await page.goto(DIGI)
    await expect(page.getByTestId('no-connection')).toContainText(before(t('board.signInRefused'), '{time}'))
    await page.getByRole('button', { name: t('problems.open') }).click()
    await expect(page.getByRole('dialog')).toContainText(
      before(t('problems.code.sign_in_refused').replace('{system}', 'AWS Digi'), ';'),
    )
  })
})
