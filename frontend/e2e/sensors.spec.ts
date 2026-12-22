// Sensor views agreed on 2026-11-05: gust events, dots for direction and cloud base, sky layers,
// present weather and lightning ribbons.
import type { Page } from '@playwright/test'
import { expect, expectNoPageScroll, site, test } from './fixtures'

/** Opens a field's chart: its tile in a sensor block (UX-013, no table rows). */
async function openTile(page: Page, code: string) {
  const tile = page
    .getByTestId('field-tiles')
    .getByRole('button', { name: new RegExp(`\\b${code}\\b`) })
    .first()
  await tile.click()
  await expect(tile).toHaveAttribute('aria-expanded', 'true')
}

test.describe('Sensor views', () => {
  test('wind: gusts as events, direction as dots', async ({ page, t }) => {
    await page.goto(site('04'))
    await expect(page.getByRole('region', { name: t('gust.title') })).toBeVisible()
    await expect(page.getByTestId('field-tiles').getByRole('button', { name: /\bWGS\b/ })).toHaveCount(0)
    await openTile(page, 'WD')
    await expect(page.locator('canvas').first()).toBeVisible()
    await expectNoPageScroll(page)
  })

  test('cloud base and sky condition', async ({ page, t }) => {
    await page.goto(site('04'))
    await openTile(page, 'LR1')
    await expect(page.getByText(t('sensor.noCloudShare').split('{')[0]!.trim())).toBeVisible()
    await openTile(page, 'SKY')
    await expect(page.getByRole('img', { name: t('sky.chartLabel') })).toBeVisible()
    await expect(page.getByText(t('sky.band.middle'), { exact: true }).first()).toBeVisible()
    await expectNoPageScroll(page)
  })

  test('rain: the total since the full hour, and why it drops to 0', async ({ page, t }) => {
    await page.goto(site('middle'))
    await openTile(page, 'RA')
    await expect(page.getByTestId('field-tiles').getByText('Rain since the full hour')).toBeVisible()
    await expect(page.getByTestId('hour-total')).toHaveText(t('sensor.hourTotal'))
    await expectNoPageScroll(page)
  })

  test('present weather ribbon', async ({ page, t }) => {
    await page.goto(site('22'))
    await openTile(page, 'PW')
    const group = page.getByRole('group', { name: t('wx.title') })
    await expect(group).toBeVisible()
    await expect(group.getByText(t('wx.row.thunderstorm'))).toBeVisible()
    await expectNoPageScroll(page)
  })

  test('lightning ribbon and directions', async ({ page, t }) => {
    await page.goto(site('middle'))
    await openTile(page, 'LTX')
    await expect(page.getByRole('group', { name: t('ltg.title') })).toBeVisible()
    await expect(page.getByRole('img', { name: t('ltg.directions') })).toBeVisible()
    await expectNoPageScroll(page)
  })
})
