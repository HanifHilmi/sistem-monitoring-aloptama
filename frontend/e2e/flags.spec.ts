// Manual flags (R2.3, screens approved 2026-11-05). Sample data only: these tests create flags, and a deployed
// site must never get test flags from here (staging keeps December and the reference months unflagged).
import type { Page } from '@playwright/test'
import { BOARD, expect, expectNoPageScroll, matrix, openRow, signIn, site, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: never flags a deployed site')

/** Opens a field's chart: its tile in a sensor block (UX-013, no table rows). */
async function openTile(page: Page, code: string) {
  const tile = page
    .getByTestId('field-tiles')
    .getByRole('button', { name: new RegExp(`\\b${code}\\b`) })
    .first()
  await tile.click()
  await expect(tile).toHaveAttribute('aria-expanded', 'true')
}

test.describe('Manual flags', () => {
  test('an Admin flags data from the Flags page, with its effect shown first', async ({ page, t }) => {
    await page.goto('/login?next=/admin/flags')
    await signIn(page, t)
    const rows = page.getByTestId('flag-row')
    await expect(rows.first()).toBeVisible()
    const before = await rows.count()
    await expectNoPageScroll(page)

    await page.getByRole('button', { name: t('flags.new') }).click()
    const d = page.getByRole('dialog')
    await d
      .getByRole('button', { name: /\(BARO\)/ })
      .first()
      .click()
    const day = new Date(Date.now() - 86_400_000).toISOString().slice(0, 10)
    await d.getByLabel(t('flags.form.from')).fill(`${day}T06:00`)
    await d.getByLabel(t('flags.form.to')).fill(`${day}T06:30`)
    await d.getByRole('radio', { name: t('flags.reason.maintenance') }).click()
    await d.getByLabel(t('flags.form.note')).fill('Barometer port cleaned.')
    const effect = d.getByTestId('flag-effect')
    await expect(effect.getByTestId('flag-effect-bars').locator('li')).toHaveCount(1) // the one component
    await d.getByRole('button', { name: t('flags.form.save'), exact: true }).click()
    const result = d.getByTestId('flag-result')
    await expect(result).toBeVisible()
    await expect(result.getByRole('link')).toBeVisible() // the recompute job it queued
    await result.getByRole('button', { name: t('flags.form.done') }).click()
    await expect(rows).toHaveCount(before + 1)
  })

  test('a broken sensor: a flag without an end, on the dashboard until it is ended', async ({ page, t }) => {
    test.slow() // six pages, one after the other
    await page.goto('/login?next=/admin/flags')
    await signIn(page, t)
    await page.getByRole('button', { name: t('flags.new') }).click()
    const d = page.getByRole('dialog')
    await d
      .getByRole('button', { name: /\(BARO\)/ })
      .first()
      .click()
    const day = new Date(Date.now() - 86_400_000).toISOString().slice(0, 10)
    await d.getByLabel(t('flags.form.from')).fill(`${day}T06:00`)
    await expect(d.getByLabel(t('flags.form.to'))).toBeVisible()
    await d.getByTestId('flag-running').check()
    await expect(d.getByLabel(t('flags.form.to'))).toHaveCount(0) // no end to fill in any more
    await expect(d.getByText(t('flags.form.running'), { exact: true })).toBeVisible()
    await d.getByRole('radio', { name: t('flags.reason.sensor_fault') }).click()
    await d.getByLabel(t('flags.form.note')).fill('No spare part at the station.')
    await expect(d.getByTestId('flag-effect-running')).toBeVisible() // every new minute counts as lost too
    await expectNoPageScroll(page)
    await d.getByRole('button', { name: t('flags.form.save'), exact: true }).click()
    await d
      .getByTestId('flag-result')
      .getByRole('button', { name: t('flags.form.done') })
      .click()

    // first in the list, whatever month it began in
    const first = page.getByTestId('flag-row').first()
    await expect(first).toContainText('No spare part at the station.')
    await expect(first.getByTestId('flag-end')).toBeVisible()
    await expect(page.getByTestId('flag-end')).toHaveCount(1)

    // the dashboard names it as known, and the sensor isn't called valid
    await page.goto('/')
    const panel = page.getByTestId('system-panel').first()
    await expect(panel.getByTestId('system-marked')).toContainText('1')
    const card = panel
      .getByTestId('site-card')
      .filter({ hasText: `BARO · ${t('flags.reason.sensor_fault')}` })
    await expect(card).toHaveCount(1)
    await expectNoPageScroll(page)
    await card.click()
    await expect(page.getByTestId('flag-running-chip')).toContainText(t('flags.reason.sensor_fault'))
    await expect(page.getByText(t('status.flagged'), { exact: true }).first()).toBeVisible()
    await expectNoPageScroll(page)

    // ending it asks only from when the sensor is good again, and the note
    await page.goto('/admin/flags')
    await page.getByTestId('flag-end').click()
    await expect(d.getByTestId('flag-ending')).toBeVisible()
    await expect(d.getByRole('radio')).toHaveCount(0)
    await expect(d.getByLabel(t('flags.form.good'))).not.toHaveValue('')
    await expect(d.getByTestId('flag-end-effect')).toBeVisible()
    await d.getByRole('button', { name: t('flags.form.end'), exact: true }).click()
    await d
      .getByTestId('flag-result')
      .getByRole('button', { name: t('flags.form.done') })
      .click()
    await expect(page.getByTestId('flag-end')).toHaveCount(0)
    await page.goto('/')
    await expect(page.getByTestId('system-panel').first()).toBeVisible()
    await expect(page.getByTestId('system-marked')).toHaveCount(0)
  })

  test('a flagged day: minute map, the day’s flags and the cause', async ({ page, t, isMobile }) => {
    await page.goto(`${BOARD}?p=month:2026-10-01`)
    const panel = page.getByRole('dialog')
    if (isMobile) {
      const runway22 = matrix(page, t, isMobile).getByRole('region', { name: '22' })
      await openRow(page, t, isMobile, { name: 'CEL', long: 'Ceilometer' }, runway22)
      await panel.getByTestId('row-calendar').getByRole('button', { name: /^21 / }).click()
    } else
      await matrix(page, t, isMobile)
        .getByRole('gridcell', { name: /22 · Ceilometer · 21 / })
        .click()
    await expect(panel.getByText(t('day.flagsTitle'))).toBeVisible()
    await expect(panel.getByRole('figure').getByText(t('day.code.g'), { exact: true })).toBeVisible() // legend
    const list = panel.getByTestId('flag-list')
    await expect(list).toContainText(t('flags.reason.sensor_fault'))
    await expect(list).not.toContainText('andi') // who flagged it is for signed-in users
    // the lost time as lanes per cause (UX-013): a lane for the flag, and its range in the read-out
    const lanes = panel.getByTestId('day-lanes')
    await expect(lanes.getByTestId('day-lane-flagged')).toBeVisible()
    await lanes.getByTestId('day-lane-flagged').getByRole('button').first().click()
    await expect(panel.getByTestId('day-lanes-card')).toContainText(t('flags.reason.sensor_fault'))
    await expectNoPageScroll(page)
  })

  test('the sensor chart shades a flag; the note is for signed-in users', async ({ page, t }) => {
    await page.goto(site('04'))
    const chip = page.getByTestId('flag-chip').first()
    await expect(chip).toBeVisible()
    await openTile(page, 'TEMP')
    const list = page.getByTestId('flag-list').first()
    await expect(list).toContainText(t('flags.reason.sensor_fault'))
    await expect(list).not.toContainText('andi')
    await expect(page.getByTestId('flag-toolbar')).toHaveCount(0) // visitors cannot flag

    await page.goto(`/login?next=${encodeURIComponent(site('04'))}`)
    await signIn(page, t)
    await openTile(page, 'TEMP')
    await expect(page.getByTestId('flag-list').first()).toContainText('andi')
    const toolbar = page.getByTestId('flag-toolbar').first()
    await toolbar.getByRole('button', { name: t('flags.onChart.select') }).click()
    await expect(toolbar).toContainText(t('flags.onChart.hint'))
    await expectNoPageScroll(page)
  })
})
