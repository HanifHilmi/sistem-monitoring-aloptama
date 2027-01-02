// Records and calibration (R2.5, screens approved 2026-11-05). Sample data only: these tests record calibrations
// and change records, which a deployed site must never get from a test run.
import type { Page } from '@playwright/test'
import { AWOS, BOARD, expect, expectNoPageScroll, openRow, signIn, site, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: never changes records on a deployed site')

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** The components on the calibration board in a state (D:LAIK): laik, process, tidak_laik, overdue or none. */
const tiles = (page: Page, state?: string) =>
  page.locator(`[data-testid="calibration-tile"]${state ? `[data-state="${state}"]` : ''}`)
const day = (offset: number) => new Date(Date.now() + offset * 86_400_000).toISOString().slice(0, 10)
/** From a sensor's own page back to the calibration board */
const toBoard = (page: Page) => page.getByTestId('record-back').click()
/** How many count as laik operasi: "13/21" → 13 */
const laik = async (page: Page) => Number((await page.getByTestId('laik-count').innerText()).split('/')[0])

test.describe('Records and calibration', () => {
  test('the board counts what is laik operasi, DCPs included', async ({ page, t }) => {
    await page.goto('/login?next=/admin/calibration')
    await signIn(page, t)
    await expect(tiles(page)).toHaveCount(21)
    await expect(page.getByTestId('laik-count')).toHaveText(/\/21$/)
    expect(await laik(page)).toBe(
      (await tiles(page, 'laik').count()) + (await tiles(page, 'process').count()),
    )
    await expect(tiles(page, 'tidak_laik').first()).toContainText(t('calibration.laik.tile.tidak_laik'))
    await expectNoPageScroll(page)
  })

  test('an Admin records a calibration and the sensor counts again', async ({ page, t }) => {
    await page.goto('/login?next=/admin/calibration')
    await signIn(page, t)
    await expect(tiles(page, 'overdue').first()).toBeVisible()
    const overdue = await tiles(page, 'overdue').count()
    const before = await laik(page)
    await tiles(page, 'overdue').first().click()
    const d = page.getByRole('main') // the sensor's own page
    await expect(d.getByTestId('calibration-history')).toBeVisible()
    await d.getByRole('button', { name: t('calibration.record') }).click()
    await d.getByLabel(t('calibration.performedBy')).fill('Calibration lab')
    await d.getByLabel(t('calibration.certificate')).fill('CAL/2026/0412')
    await expect(d.getByTestId('next-due-preview')).toBeVisible()
    await d.getByRole('button', { name: t('calibration.save') }).click()
    await expect(d.getByTestId('calibration-history')).toContainText('CAL/2026/0412')
    await toBoard(page)
    await expect(tiles(page, 'overdue')).toHaveCount(overdue - 1)
    expect(await laik(page)).toBe(before + 1)
  })

  test('one calibration of a whole site is recorded at once', async ({ page, t }) => {
    await page.goto('/login?next=/admin/calibration')
    await signIn(page, t)
    await page.getByRole('button', { name: t('calibration.record') }).click()
    const d = page.getByRole('dialog')
    const save = d.locator('button[type="submit"]')
    await expect(save).toBeDisabled() // nothing chosen
    const middle = d.getByRole('group', { name: 'Runway Middle' })
    await middle.getByRole('button').first().click() // choose all 7
    await expect(middle.locator('[aria-pressed="true"]')).toHaveCount(7)
    await d.getByLabel(t('calibration.performedBy')).fill('BMKG')
    await expect(d.getByTestId('laik-after')).toBeVisible()
    await expect(save).toContainText('7')
    await save.click()
    await expect(d).toHaveCount(0)
    const site = page.getByRole('region', { name: 'Runway Middle' })
    await expect(site.locator('[data-state="process"]')).toHaveCount(7) // in process: they all count
    await expect(site).toContainText('7/7')
  })

  test('the results of certificates are entered together; tidak laik stops the count', async ({
    page,
    t,
  }) => {
    await page.goto('/login?next=/admin/calibration')
    await signIn(page, t)
    await expect(tiles(page, 'process').first()).toBeVisible()
    const before = { laik: await laik(page), process: await tiles(page, 'process').count() }
    const unfit = await tiles(page, 'tidak_laik').count()
    await page.getByRole('button', { name: new RegExp(escape(t('calibration.results.title'))) }).click()
    const d = page.getByRole('dialog')
    const lines = d.getByTestId('result-line')
    const n = await lines.count()
    expect(n).toBeGreaterThan(1)
    await d.getByRole('button', { name: new RegExp(escape(t('calibration.results.allLaik'))) }).click()
    await lines
      .last()
      .getByRole('button', { name: new RegExp(escape(t('calibration.result.tidak_laik'))) })
      .click()
    const save = d.locator('button[type="submit"]')
    await expect(d.getByText(t('records.error.validated_on_required'))).toBeVisible()
    await expect(save).toBeDisabled()
    const validated = d.getByLabel(t('calibration.validatedOn'))
    await validated.fill('2000-01-01') // before the calibration: refused
    await expect(d.getByText(t('records.error.validated_before_date'))).toBeVisible()
    await validated.fill(day(0))
    await expect(d.getByTestId('laik-after')).toContainText(String(before.laik - 1))
    await save.click()
    await expect(d).toHaveCount(0)
    await expect(tiles(page, 'process')).toHaveCount(before.process - n)
    await expect(tiles(page, 'tidak_laik')).toHaveCount(unfit + 1)
    expect(await laik(page)).toBe(before.laik - 1)
  })

  test('a certificate in process gets its result on the component too', async ({ page, t }) => {
    await page.goto('/login?next=/admin/calibration')
    await signIn(page, t)
    await tiles(page, 'process').first().click()
    const d = page.getByRole('main')
    const history = d.getByTestId('calibration-history')
    await expect(history).toContainText(t('calibration.pending'))
    await history
      .getByRole('button', { name: t('flags.edit') })
      .first()
      .click()
    const save = d.getByRole('button', { name: t('calibration.save') })
    const field = d.getByLabel(t('calibration.validatedOn'))
    const calibrated = (await field.getAttribute('min'))!
    await field.fill(calibrated)
    await expect(d.getByText(t('records.error.result_required'))).toBeVisible()
    await expect(save).toBeDisabled()
    await d
      .getByRole('group', { name: t('calibration.result.label') })
      .getByRole('button', { name: new RegExp(`${escape(t('calibration.result.laik'))}$`) })
      .first()
      .click()
    await save.click()
    await expect(history).toContainText(t('calibration.validated').replace('{date}', calibrated))
    await expect(d.getByTestId('calibration-result').first()).toContainText(t('calibration.result.laik'))
  })

  test('a replaced sensor counts again with its own calibration only (D:SWAP)', async ({ page, t }) => {
    await page.goto('/login?next=/admin/calibration')
    await signIn(page, t)
    const baro = page
      .getByRole('region', { name: 'Runway 04' })
      .getByTestId('calibration-tile')
      .filter({ hasText: 'BARO' })
    await expect(baro).toHaveAttribute('data-state', 'laik')
    const before = await laik(page)
    await baro.click()
    const d = page.getByRole('main')
    const row = d.getByTestId('part-row').filter({ hasText: 'Barometer' })
    await row.getByRole('button', { name: t('parts.replace') }).click()
    await expect(d.getByTestId('swap-note')).toBeVisible()
    await d.getByLabel(t('parts.removedOn')).fill(day(-3))
    await d.getByLabel(t('records.meta.serial_number')).fill('NEW-1')
    await d.getByLabel(t('records.meta.installed_on')).fill(day(-3))
    await d.getByRole('button', { name: t('parts.saveReplace') }).click()
    await expect(row).toContainText('NEW-1')
    await toBoard(page)
    await expect(baro).toHaveAttribute('data-state', 'replaced')
    await expect(baro).toContainText(t('calibration.laik.tile.replaced'))
    expect(await laik(page)).toBe(before - 1)
    await expectNoPageScroll(page)

    // Calibrated before it was sent: the form says whose calibration that date is, until the part is named.
    await baro.click()
    await expect(d.getByTestId('calibration-swapped').first()).toContainText(day(-3))
    await d.getByRole('button', { name: t('calibration.record') }).click()
    await d.getByLabel(t('calibration.date')).fill(day(-40))
    await d.getByLabel(t('calibration.performedBy')).fill('Calibration lab')
    await expect(d.getByTestId('calibration-before')).toBeVisible()
    await d.getByLabel(t('parts.calPart')).selectOption({ label: `Barometer · ${t('records.sn').replace('{sn}', 'NEW-1')}` }) // prettier-ignore
    await expect(d.getByTestId('calibration-before')).toHaveCount(0)
    await d.getByRole('button', { name: t('calibration.save') }).click()
    await expect(d.getByTestId('calibration-history')).toContainText(day(-40)) // saved
    await toBoard(page)
    await expect(baro).toHaveAttribute('data-state', 'process')
    expect(await laik(page)).toBe(before)
  })

  test('a calibration in the future is refused before it is sent', async ({ page, t }) => {
    await page.goto('/login?next=/admin/calibration')
    await signIn(page, t)
    await tiles(page).first().click()
    const d = page.getByRole('main')
    await d.getByRole('button', { name: t('calibration.record') }).click()
    await d.getByLabel(t('calibration.date')).fill(day(1))
    await d.getByLabel(t('calibration.performedBy')).fill('Calibration lab')
    await expect(d.getByText(t('records.error.date_in_future'))).toBeVisible()
    await expect(d.getByRole('button', { name: t('calibration.save') })).toBeDisabled()
  })

  test('the public sees whether a component is calibrated, without dates or more (D:LAIK)', async ({
    page,
    t,
    lang,
  }) => {
    const words = lang === 'id' ? /kalibrasi|laik operasi/i : /calibrat|fit for operation/i
    for (const path of ['/', BOARD]) {
      await page.goto(path)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await expect(page.locator('.animate-pulse')).toHaveCount(0)
      await expect(page.locator('main')).not.toContainText(words)
    }
    await page.goto(site('22'))
    const chips = page.getByTestId('calibrated-chip')
    await expect(chips).toHaveCount(7) // six sensors and the DCP
    await expect(page.getByTestId('calibration-chip')).toHaveCount(0)
    const cel = page.getByRole('region', { name: 'Ceilometer' }) // its calibration is overdue: not said
    await expect(cel.getByTestId('calibrated-chip')).toHaveText(new RegExp(`${t('calibration.public.no')}$`))
    const baro = page.getByRole('region', { name: 'Barometer' })
    await expect(baro.getByTestId('calibrated-chip')).toHaveText(
      new RegExp(`${t('calibration.public.yes')}$`),
    )
    await cel.getByRole('button', { name: t('records.details') }).click()
    const details = cel.getByTestId('sensor-details')
    await expect(details).toBeVisible()
    await expect(details).not.toContainText(words)
    const answer = await page.evaluate(async () => (await fetch('/api/v1/systems/WIDN-CAT3/assets')).text())
    expect(answer).not.toMatch(/calibration|next_due|validated_on|certificate|laik|due_soon/)
    const problems = page.getByRole('button', { name: t('problems.open') }).first()
    await problems.click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await expect(page.getByRole('dialog')).not.toContainText(words)
  })

  test('the public sees a sensor’s parts without their serial numbers; signed-in users see them', async ({
    page,
    t,
  }) => {
    const sn = t('records.sn').split('{')[0]!.trim()
    await page.goto(site('22'))
    let cel = page.getByRole('region', { name: 'Ceilometer' })
    await expect(cel.getByTestId('calibration-chip')).toHaveCount(0) // signed-in users only (D:LAIK)
    await expect(cel.getByTestId('calibrated-chip')).toBeVisible()
    await cel.getByRole('button', { name: t('records.details') }).click()
    await expect(cel.getByTestId('sensor-details')).toBeVisible()
    await expect(cel.getByTestId('sensor-parts')).toContainText('CL31')
    await expect(cel.getByTestId('sensor-parts')).toContainText('Blower')
    await expect(cel.getByTestId('sensor-parts')).not.toContainText(sn)
    await expectNoPageScroll(page)

    await page.goto(`/login?next=${encodeURIComponent(site('22'))}`)
    await signIn(page, t)
    cel = page.getByRole('region', { name: 'Ceilometer' })
    await expect(cel.getByTestId('calibration-chip')).toBeVisible()
    await cel.getByRole('button', { name: t('records.details') }).click()
    await expect(cel.getByTestId('sensor-parts')).toContainText(sn)
  })

  test('an overdue calibration is a Problems item for signed-in users', async ({ page, t, lang }) => {
    await page.goto(`/login?next=${encodeURIComponent(BOARD)}`)
    await signIn(page, t, 'siti')
    await page
      .getByRole('button', { name: t('problems.open') })
      .first()
      .click()
    const panel = page.getByRole('dialog')
    // the overdue calibrations of each system in one line, under its name, so a new fault stands out (v2.42)
    const words = t('problems.code.calibrations_overdue').split('|')[1]!.split('{n}')[1]!.split('{due}')[0]!
    const lines = panel.getByTestId('problem').filter({ hasText: words.trim() })
    await expect(lines.getByTestId('problem-system')).toHaveText([AWOS[lang].cat3, AWOS[lang].cat1])
    const line = lines.nth(1)
    await expect(line).toContainText(`6${words.trimEnd()}`) // Tambelan's six
    await line.getByRole('link').click()
    await expect(page).toHaveURL(/\/systems\/WIDB-CAT1\/sites\//)
  })

  test('the change trace is for signed-in users', async ({ page, t, isMobile }) => {
    await page.goto(`${BOARD}?p=month:2026-10-01`)
    const atrh = { name: 'ATRH', long: 'Air Temperature & Humidity' }
    await openRow(page, t, isMobile, atrh)
    await expect(page.getByRole('dialog')).toBeVisible()
    await expect(page.getByTestId('trace')).toHaveCount(0)

    await page.goto(`/login?next=${encodeURIComponent(`${BOARD}?p=month:2026-10-01`)}`)
    await signIn(page, t)
    await openRow(page, t, isMobile, atrh)
    const trace = page.getByRole('dialog').getByTestId('trace')
    await expect(trace).toContainText(t('trace.title'))
    await expect(trace.getByRole('listitem').first()).toBeVisible() // the sample's mandatory-field change
  })

  test('the station record refuses a WMO number that is not 5 digits', async ({ page, t }) => {
    await page.goto('/login?next=/admin/components')
    await signIn(page, t)
    const station = page.getByTestId('station')
    await station.getByRole('button', { name: t('flags.edit') }).click()
    const form = page.getByTestId('place-form')
    await form.getByLabel(t('records.station.wmo_number')).fill('1234')
    await expect(form.getByText(t('records.error.invalid_wmo'))).toBeVisible()
    await expect(form.getByRole('button', { name: t('records.save') })).toBeDisabled()
    await form.getByLabel(t('records.station.wmo_number')).fill('12345')
    await expect(form.getByRole('button', { name: t('records.save') })).toBeEnabled()
  })
})
