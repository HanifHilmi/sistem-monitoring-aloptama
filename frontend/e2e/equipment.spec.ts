// Supporting equipment and the page of one sensor or one piece of equipment (FR-REG-008). Sample data only: these
// tests add equipment and parts, which a deployed site must never get from a test run.
import { BOARD, expect, expectNoPageScroll, signIn, site, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: never adds equipment to a deployed site')

const UPS = `${BOARD}/equipment/UPS`
const ATRH = `${site('04')}/components/ATRH`

test.describe('Supporting equipment', () => {
  test('stands beside the sensors, by place, and changes no count', async ({ page, t }) => {
    await page.goto('/login?next=/admin/components')
    await signIn(page, t)
    await expect(page.getByTestId('component-row')).toHaveCount(21)
    await page.getByRole('button', { name: new RegExp(`^${t('equipment.title')}`) }).click()
    await expect(page.getByTestId('component-row')).toHaveCount(0)
    await expect(page.getByTestId('equipment-row')).toHaveCount(5)
    const room = page.getByRole('region', { name: t('equipment.server') })
    await expect(room.getByTestId('equipment-row')).toHaveCount(4)
    await expectNoPageScroll(page)
    // the calibration board still counts the 21 sensors only
    await page.goto('/admin/calibration')
    await expect(page.getByTestId('laik-count')).toHaveText(/\/21$/)
  })

  test('an Admin adds equipment, gives it a part and replaces it', async ({ page, t }) => {
    await page.goto('/login?next=/admin/components?list=equipment')
    await signIn(page, t)
    await page.getByRole('button', { name: t('equipment.add') }).click()
    const form = page.getByTestId('equipment-form')
    const save = form.getByRole('button', { name: t('records.save') })
    const code = form.getByLabel(t('equipment.code'), { exact: true })
    await expect(save).toBeDisabled()
    await form.getByLabel(t('equipment.name'), { exact: true }).fill('Switch 1')
    await expect(code).toHaveValue('SWITCH-1') // follows the name until it is typed
    await code.fill('ups') // taken
    await expect(code).toHaveValue('UPS')
    await save.click()
    await expect(form.getByRole('alert')).toHaveText(t('records.error.code_taken'))
    await code.fill('-X')
    await expect(form.getByText(t('records.error.invalid_code'))).toBeVisible()
    await expect(save).toBeDisabled()
    await code.fill('SWITCH-1')
    await form.getByRole('button', { name: 'Runway 22' }).click()
    await save.click()

    // its own page, where its parts are recorded
    await expect(page).toHaveURL(new RegExp(`${BOARD}/equipment/SWITCH-1$`))
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Switch 1')
    const main = page.getByRole('main')
    await main.getByRole('button', { name: t('parts.add') }).click()
    const part = page.getByTestId('part-form')
    await part.getByLabel(t('parts.role'), { exact: true }).fill('Main unit')
    await part.getByLabel(t('records.meta.serial_number')).fill('S-1')
    await part.getByLabel(t('records.meta.installed_on')).fill('2024-05-01')
    await part.getByRole('button', { name: t('parts.save') }).click()
    const row = page.getByTestId('part-row')
    await expect(row).toContainText('S-1')
    await row.getByRole('button', { name: t('parts.replace') }).click()
    await part.getByLabel(t('parts.reason')).fill('Port 3 failed')
    await part.getByLabel(t('records.meta.serial_number')).fill('S-2')
    await part.getByRole('button', { name: t('parts.saveReplace') }).click()
    await expect(row).toHaveCount(1)
    await expect(row).toContainText('S-2')
    const history = page.getByTestId('parts-removed')
    await expect(history).toContainText('S-1')
    await expect(history).toContainText('Port 3 failed')

    await page.getByTestId('record-back').click()
    await expect(page.getByTestId('equipment-row').filter({ hasText: 'SWITCH-1' })).toContainText('S-2')
  })

  test('everything about it can change, and a link with the old code still opens it', async ({ page, t }) => {
    await page.goto(`/login?next=${encodeURIComponent(UPS)}`)
    await signIn(page, t)
    const details = page.getByRole('region', { name: t('equipment.details') })
    await details.getByRole('button', { name: t('flags.edit') }).click()
    const form = page.getByTestId('equipment-form')
    const code = form.getByLabel(t('equipment.code'), { exact: true })
    await form.getByLabel(t('equipment.name'), { exact: true }).fill('UPS, rack 2')
    await expect(code).toHaveValue('UPS') // the name no longer changes it
    await code.fill('radio') // another one has it
    await form.getByRole('button', { name: t('records.save') }).click()
    await expect(form.getByRole('alert')).toHaveText(t('records.error.code_taken'))
    await code.fill('ups-rack-2')
    await form.getByLabel(t('components.to')).fill('2026-01-01T00:00')
    await form.getByRole('button', { name: t('records.save') }).click()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('UPS, rack 2')
    await expect(page.getByTestId('equipment-service')).toHaveText(t('equipment.notInService'))
    await expect(page).toHaveURL(new RegExp(`${UPS}-RACK-2$`))
    await expect(page.getByTestId('part-row')).toHaveCount(2) // its parts stay with it
    await page.goto(UPS)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('UPS, rack 2')
    await expect(page).toHaveURL(new RegExp(`${UPS}-RACK-2$`))
  })

  test('equipment is deleted after one question; a computer SIMOLA reads can be neither ended nor deleted', async ({
    page,
    t,
  }) => {
    await page.goto(`/login?next=${encodeURIComponent(UPS)}`)
    await signIn(page, t)
    const details = page.getByRole('region', { name: t('equipment.details') })
    await details.getByRole('button', { name: t('flags.edit') }).click()
    const form = page.getByTestId('equipment-form')
    const remove = form.getByRole('button', { name: t('equipment.delete') })
    await remove.click()
    const ask = form.getByTestId('delete-ask')
    await expect(ask).toContainText('UPS')
    await ask.getByRole('button', { name: t('flags.form.cancel') }).click()
    await expect(ask).toHaveCount(0)
    await remove.click()
    await ask.getByRole('button', { name: t('records.deleteYes') }).click()
    await expect(page).toHaveURL(/\/admin\/components\?.*list=equipment/)
    await expect(page.getByTestId('equipment-row')).toHaveCount(4)
    await page.goto(UPS)
    await expect(page.getByRole('alert')).toHaveText(t('records.error.equipment_not_found'))

    await page.goto(`${BOARD}/equipment/SERVER-1`)
    await details.getByRole('button', { name: t('flags.edit') }).click()
    await expect(form.getByText(t('equipment.isRead'))).toBeVisible()
    await expect(form.getByLabel(t('components.to'))).toHaveCount(0)
    await expect(remove).toHaveCount(0)
  })

  test('a part recorded by mistake is deleted, now installed or in the history; not a sensor’s', async ({
    page,
    t,
  }) => {
    await page.goto(`/login?next=${encodeURIComponent(UPS)}`)
    await signIn(page, t)
    // the installed unit goes: the one it had replaced is installed again
    const unit = page.getByTestId('part-row').filter({ hasText: 'U-88120' })
    await unit.getByRole('button', { name: t('flags.edit') }).click()
    const form = page.getByTestId('part-form')
    await form.getByRole('button', { name: t('parts.delete') }).click()
    await expect(form.getByTestId('delete-ask')).toContainText(
      t('parts.deleteAskBack').replace('{part}', 'Main unit (S/N U-88120)'),
    )
    await form.getByRole('button', { name: t('records.deleteYes') }).click()
    await expect(form).toHaveCount(0)
    await expect(page.getByTestId('part-row').filter({ hasText: 'U-51007' })).toHaveCount(1)
    await expect(unit).toHaveCount(0)
    // one in the history
    const history = page.getByTestId('parts-removed')
    const rows = await history.getByRole('listitem').count()
    const first = history.getByRole('listitem').first()
    await first.getByRole('button', { name: t('parts.delete') }).click()
    await first.getByRole('button', { name: t('records.deleteYes') }).click()
    if (rows > 1) await expect(history.getByRole('listitem')).toHaveCount(rows - 1)
    else await expect(history).toHaveCount(0)
    await expectNoPageScroll(page)

    await page.goto(ATRH)
    await page
      .getByTestId('part-row')
      .first()
      .getByRole('button', { name: t('flags.edit') })
      .click()
    await expect(form).toBeVisible()
    await expect(form.getByRole('button', { name: t('parts.delete') })).toHaveCount(0)
  })

  test('a link opens on the item after signing in; a Viewer reads it, without any button', async ({
    page,
    t,
  }) => {
    for (const [path, name] of [
      [UPS, 'UPS'],
      [ATRH, 'Air Temperature & Humidity'],
    ] as const) {
      await page.context().clearCookies()
      await page.goto('/')
      await page.evaluate(() => sessionStorage.clear())
      await page.goto(path)
      await expect(page).toHaveURL(/\/login\?next=/)
      await signIn(page, t, 'siti')
      await expect(page).toHaveURL(new RegExp(`${path}$`))
      await expect(page.getByRole('heading', { level: 1 })).toHaveText(name)
      await expect(page.getByTestId('part-row').first()).toBeVisible()
      await expect(page.getByTestId('part-history')).toBeVisible()
      await expect(page.getByRole('main').getByRole('button')).toHaveCount(0)
      await expectNoPageScroll(page)
    }
    await expect(page.getByTestId('calibration-history')).toBeVisible()
  })

  test('a form opened from a card lower on the page comes into sight', async ({ page, t }) => {
    await page.goto(`/login?next=${encodeURIComponent(`${site('04')}/components/RVR`)}`)
    await signIn(page, t)
    const last = page.getByTestId('part-row').last()
    await last.getByRole('button', { name: t('parts.replace') }).click()
    await expect(page.getByTestId('part-form').getByRole('heading')).toBeInViewport()
    await expect(page.getByTestId('part-form')).toBeFocused()
  })

  test('an unknown code says so and offers the way back', async ({ page, t, errors }) => {
    await page.goto(`/login?next=${encodeURIComponent(`${BOARD}/equipment/NOT-HERE`)}`)
    await signIn(page, t, 'siti')
    await expect(page.getByRole('alert')).toHaveText(t('records.error.equipment_not_found'))
    await page.getByRole('main').getByRole('link').click()
    await expect(page).toHaveURL(new RegExp(`${BOARD}$`))
    expect(errors).toEqual([])
  })

  test('a signed-in user reaches a sensor’s page from its site; the public has no such link', async ({
    page,
    t,
  }) => {
    await page.goto(site('04'))
    let atrh = page.getByRole('region', { name: 'Air Temperature & Humidity' })
    await atrh.getByRole('button', { name: t('records.details') }).click()
    await expect(atrh.getByTestId('sensor-details')).toBeVisible()
    await expect(atrh.getByTestId('sensor-page')).toHaveCount(0)

    await page.goto(`/login?next=${encodeURIComponent(site('04'))}`)
    await signIn(page, t, 'siti')
    atrh = page.getByRole('region', { name: 'Air Temperature & Humidity' })
    await atrh.getByRole('button', { name: t('records.details') }).click()
    await atrh.getByTestId('sensor-page').click()
    await expect(page).toHaveURL(new RegExp(`${ATRH}$`))
    await page.getByTestId('record-back').click()
    await expect(page).toHaveURL(new RegExp(`${site('04')}(\\?|$)`)) // the site page adds its period
  })
})
