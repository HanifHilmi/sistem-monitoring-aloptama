// The checks of PRD v2.11 on the screens (approved from mockups on 2026-12-21): the new rule forms, both wind fields
// and the sites side by side in the review panel, the drift strips and warning, and a flag from an alarm. Sample data.
import { expect, expectNoPageScroll, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: never writes to a deployed site')

test.describe('Data-quality checks', () => {
  test('a stuck rule names its second field, and its suspect shows both charts and the alarms', async ({
    page,
    t,
  }) => {
    await page.goto('/login?next=/admin/review')
    await signIn(page, t)
    const row = page.getByTestId('detection-row').filter({ hasText: 'WS + WD' })
    await expect(row).toContainText('106°')
    await row.getByRole('button', { name: t('detections.review') }).click()
    const panel = page.getByTestId('detection-panel')
    await expect(panel.locator('canvas')).toHaveCount(2)
    const alarms = panel.getByTestId('alarms-beside')
    await expect(alarms.getByRole('listitem')).toHaveCount(2)
    await expect(alarms).toContainText(t('detections.before').replace('{m}', '2'))
    await expectNoPageScroll(page)
  })

  test('a spatial suspect shows the sites together with the limit', async ({ page, t }) => {
    await page.goto('/login?next=/admin/review')
    await signIn(page, t)
    await page
      .getByTestId('detection-row')
      .filter({ hasText: t('rules.type.spatial') })
      .getByRole('button', { name: t('detections.review') })
      .click()
    const compare = page.getByTestId('site-compare')
    await expect(compare.getByRole('listitem')).toHaveCount(4) // three sites and the limit
    await expect(compare).toContainText(t('detections.limitLine').replace('{diff}', '15 %'))
    await expect(compare.locator('canvas')).toBeVisible()
  })

  test('a spatial rule covers all sites and shows how far apart they usually are', async ({ page, t }) => {
    await page.goto('/login?next=/admin/rules')
    await signIn(page, t)
    const field = (code: string) =>
      page.getByTestId('rule-field').filter({ has: page.getByText(new RegExp(`^${code}\\*?$`)) })
    await field('DEWP')
      .getByRole('button', { name: t('rules.add') })
      .click()
    const dialog = page.getByRole('dialog')
    await dialog.getByRole('radio', { name: t('rules.type.spatial') }).click()
    await expect(dialog.getByText(t('rules.form.spatialScope'))).toBeVisible()
    await expect(dialog.getByTestId('between-sites')).toBeVisible()
    await expect(dialog.getByText(t('rules.form.drift'))).toHaveCount(0) // dew point follows from the other two
    await expect(dialog.getByText(t('rules.error.invalid_difference'))).toBeVisible()
    await dialog.getByRole('button', { name: t('rules.form.useProposal') }).click()
    await expect(dialog.getByTestId('dry-run')).toBeVisible()
    await expectNoPageScroll(page)
    await dialog.getByRole('checkbox').check()
    await dialog.getByRole('button', { name: t('rules.form.create') }).click()
    await expect(dialog.getByTestId('rule-result')).toBeVisible()
    await dialog.getByRole('button', { name: t('flags.form.done') }).click()
    await expect(
      field('DEWP')
        .getByTestId('rule-chip')
        .filter({ hasText: t('rules.type.spatial') }),
    ).toHaveCount(1)

    // Wind has no neighbour to compare with: no spatial rule there.
    await field('WS')
      .getByRole('button', { name: t('rules.add') })
      .click()
    await expect(dialog.getByRole('radio', { name: t('rules.type.spike') })).toBeVisible()
    await expect(dialog.getByRole('radio', { name: t('rules.type.spatial') })).toHaveCount(0)
  })

  test('a drifting sensor is a problem for signed-in users, and Health shows its year', async ({
    page,
    t,
  }) => {
    const text = t('problems.code.sensor_drifting').split('{field}')[1]!.split('{offset}')[0]!.trim()
    await page.goto('/')
    await expect(page.getByTestId('system-problems').first()).toBeVisible()
    await expect(page.getByTestId('system-problems').filter({ hasText: text })).toHaveCount(0)

    await page.goto('/login?next=/internal/health')
    await signIn(page, t)
    const drift = page.getByTestId('drift')
    await expect(drift).toHaveCount(1) // WIDN only: Tambelan has one site
    await expect(drift.getByTestId('drift-row')).toHaveCount(9)
    const card = drift.getByTestId('drift-card')
    await expect(card).toContainText(t('health.drift.drifting')) // the drifting one is read out first
    await expect(card).toContainText('hPa')
    const past = drift.getByTestId('drift-row').filter({ hasText: 'TEMP' }).last()
    await past.click()
    await expect(card).toContainText(t('health.drift.lastWarned'))
    await expectNoPageScroll(page)

    await page.goto('/')
    await expect(page.getByTestId('system-problems').filter({ hasText: text })).toHaveCount(1)
  })

  test('an Admin flags a sensor from its alarm: sensor and start filled in, the end left empty', async ({
    page,
    t,
  }) => {
    await page.goto(`/login?next=${encodeURIComponent('/systems/WIDN-CAT3/alarms?tab=history')}`)
    await signIn(page, t)
    await page.getByTestId('alarm-flag').first().click()
    const dialog = page.getByRole('dialog')
    await expect(dialog.getByText(t('flags.form.alarmEnd'))).toBeVisible()
    await expect(dialog.getByRole('button', { pressed: true })).toHaveCount(1)
    const times = dialog.locator('input[type="datetime-local"]')
    await expect(times.first()).not.toHaveValue('')
    await expect(times.last()).toHaveValue('')
    await expectNoPageScroll(page)
  })
})
