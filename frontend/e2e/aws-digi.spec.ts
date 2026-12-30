// AWS Digi (Post-MVP B, docs/design/aws-digi.md, PRD v2.3), in sample mode. The sample holds the AWS Digi server's
// real history files; the periods without connection are assumed (src/mocks/digi.ts): 4 Dec 20:16-20:35 a power cut
// at the server, 10 Dec 06:05-06:47 an illustration of a LAN fault.
import { expect, expectNoPageScroll, matrix, openRow, test } from './fixtures'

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
    isMobile,
  }) => {
    await page.goto(`${DIGI}?p=month:2026-12-01`)
    const strip = page.getByRole('region', { name: t('board.kpis') })
    await expect(strip).toContainText(t('aws.kpi.sla'))
    await expect(strip).toContainText(t('aws.kpi.ola'))
    await expect(strip).toContainText(t('aws.kpi.uptimeOf'))
    const box = matrix(page, t, isMobile)
    if (isMobile) {
      const quiet = box.getByTestId('phone-quiet') // the sensors that did well are folded into one line
      await expect(box.getByTestId('phone-row').first()).toBeVisible()
      if (await quiet.count()) await quiet.click()
      const row = (name: string) => box.getByRole('button', { name: new RegExp(`^${name}: `) })
      await expect(row(t('aws.kpi.slaShort'))).toBeVisible()
      await expect(row('Logger')).toBeVisible()
      await expect(row('Evaporation Pan Anemometer')).toBeVisible()
      await expect(row('Wind Vane')).toHaveCount(0)
    } else {
      const row = (name: string) => box.getByRole('rowheader', { name, exact: true })
      await expect(row(t('aws.kpi.slaShort'))).toBeVisible()
      await expect(row('LOGGER')).toBeVisible()
      await expect(row('EVWIND')).toBeVisible()
      // one ultrasonic anemometer gives speed and direction: no separate wind vane
      await expect(row('VANE')).toHaveCount(0)
    }
    await expectNoPageScroll(page)
  })

  test('daily values carry on through a server restart (FR-DSH-014)', async ({ page, isMobile }) => {
    await page.goto(`${DIGI}?p=month:2026-12-01`)
    const daily = page.getByTestId('daily-values')
    await expect(daily).toBeVisible()
    // strips, not a table: one column per day, each under the same day of the availability grid (on wider
    // screens), and the whole month fits without scrolling sideways, on a phone too
    await expect(daily.locator('table')).toHaveCount(0)
    const cols = daily.getByTestId('daily-col')
    await expect(cols).toHaveCount(31)
    const offsets = await page.evaluate(() => {
      const mid = (e: Element) => {
        const r = e.getBoundingClientRect()
        return r.left + r.width / 2
      }
      const grid = [...document.querySelectorAll('[role="grid"] [role="columnheader"]')].slice(1, 32).map(mid)
      const strips = [...document.querySelectorAll('[data-testid="daily-col"]')].map(mid)
      const box = document.querySelector('[data-testid="daily-values"] .day-grid')!.parentElement!
      return {
        off: grid.length ? Math.max(...strips.map((x, i) => Math.abs(x - grid[i]!))) : null,
        wide: box.scrollWidth - box.clientWidth,
      }
    })
    if (isMobile) expect(offsets.off, 'phones have no grid').toBeNull()
    else expect(offsets.off, 'a day sits under the same day of the grid').toBeLessThan(1)
    expect(offsets.wide, 'no sideways scroll').toBeLessThanOrEqual(1)
    // three stops in December (3, 4 and 11 Dec), each followed by the server's daily values starting again
    await expect(daily.getByTestId('daily-gap')).toHaveCount(3)
    // 4 December: 52.6 mm before the restart at 20:34; the server's own column says 0.0. On a phone the day's number
    // can be hidden (every fifth is shown), and its strips take the tap: the click goes to the column's own button.
    await cols.nth(3).dispatchEvent('click')
    const rain = daily.getByTestId('daily-card').getByTestId('daily-stat-rain')
    await expect(rain).toContainText(/52[.,]6/)
    await expect(rain).toContainText(/server: 0[.,]0 mm/)
    await expect(daily.getByTestId('daily-card')).toContainText('20:16')
    // the pan is nearly empty or full every day: no evaporation, said once across its strip [D:DIGI-D12]
    await expect(daily.getByTestId('daily-all-na-evaporation')).toContainText(/\b11\b/)
    await expect(daily.getByTestId('daily-pan')).toHaveCount(0)
  })

  test('the gap of 4 December is a power cut or the server stopped', async ({ page, t, isMobile }) => {
    await page.goto(`${DIGI}?p=month:2026-12-01`)
    await openRow(page, t, isMobile, { name: t('aws.kpi.slaShort') })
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

  test('the anemometer has a wind rose in m/s, the pan has none (D16)', async ({ page, t }) => {
    await page.goto(`${DIGI}/sites/digi?w=custom:2026-12-05T00:00Z~2026-12-07T00:00Z`)
    const tile = (field: string) =>
      page
        .getByTestId('field-tiles')
        .getByRole('button', { name: new RegExp(field) })
        .first()
    const rose = page.getByRole('img', { name: t('sensor.windRose') })
    // next to the chart of the direction and of the speed, with its classes in the sensor's own unit
    for (const field of ['wind_direction_prevailing_60', '\\bwind_speed_avg_60']) {
      await tile(field).click()
      await expect(tile(field)).toHaveAttribute('aria-expanded', 'true')
      await expect(rose).toHaveCount(1)
      await expect(rose).toBeVisible()
    }
    await expect(page.getByText(/^0[.,]5–2 m\/s$/)).toBeVisible()
    await expect(page.getByText('≥ 10 m/s', { exact: true })).toBeVisible()
    await expect(page.getByRole('region', { name: t('gust.title') })).toHaveCount(0) // it has no gust fields
    await tile('ev_wind_speed_avg_60').click()
    await expect(rose).toHaveCount(1) // still only the anemometer's
    await expectNoPageScroll(page)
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
