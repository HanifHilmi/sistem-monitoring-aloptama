// The system's own web page on the System page (PRD v2.29, FR-PIC-003): for signed-in users only, the newest picture on
// a card and every day's in the large view. The sample draws stand-ins (src/mocks/pictures.ts).
import type { Page } from '@playwright/test'
import { BOARD, expect, expectNoPageScroll, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: the tests rely on a day without a picture')

const card = (page: Page) => page.getByTestId('picture-card')

async function open(page: Page, t: (key: string) => string, path = BOARD) {
  await page.goto(`/login?next=${encodeURIComponent(path)}`)
  await signIn(page, t)
  await expect(card(page).locator('img')).toBeVisible()
}

test('a visitor sees no picture', async ({ page }) => {
  const asked: string[] = []
  page.on('request', (r) => asked.push(r.url()))
  await page.goto(BOARD)
  await expect(page.locator('aside').first()).toBeVisible()
  await expect(card(page)).toHaveCount(0)
  expect(asked.filter((u) => u.includes('/pictures'))).toEqual([])
})

test('the newest picture opens large, and a saved day in its place', async ({ page, t }) => {
  await open(page, t)
  await expect(card(page)).toContainText('CDP1')
  await expect(card(page)).toContainText(t('pictures.latest'))
  await card(page)
    .getByRole('button', { name: t('pictures.open') })
    .click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByTestId('picture-large')).toBeVisible()
  const latest = dialog.getByRole('button', { name: t('pictures.latest'), exact: true })
  await expect(latest).toHaveAttribute('aria-pressed', 'true')
  const boxes = dialog.locator('li button')
  const days = await boxes.count()
  expect(days).toBeGreaterThanOrEqual(28)
  // the sample's 14th never has a picture
  await expect(boxes.nth(13)).toBeDisabled()
  await boxes.nth(0).click()
  await expect(boxes.nth(0)).toHaveAttribute('aria-pressed', 'true')
  await expect(latest).toHaveAttribute('aria-pressed', 'false')
  await expect(dialog).toContainText('00:01 UTC')
  const saving = page.waitForEvent('download')
  await dialog.getByRole('button', { name: t('pictures.download') }).click()
  expect((await saving).suggestedFilename()).toMatch(/^SIMOLA_WIDN-CAT3_\d{4}-\d{2}-01_0001Z\.svg$/)
  // the keyboard stays inside, Escape closes, and the focus goes back
  await dialog.getByRole('button', { name: t('common.close') }).focus()
  await page.keyboard.press('Shift+Tab')
  expect(await dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true)
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(card(page).getByRole('button', { name: t('pictures.open') })).toBeFocused()
})

test('no answer: the last picture stays, and it says so', async ({ page, t }) => {
  await open(page, t, '/systems/WIDB-CAT1')
  await expect(page.getByTestId('picture-warning')).toContainText(t('pictures.state.no_answer'))
  await expect(card(page)).not.toContainText(t('pictures.latest'))
})

test('AWS Digi: the broken sensor is named on the card, not in the large view', async ({ page, t }) => {
  await open(page, t, '/systems/DIGI-AWS')
  await expect(page.getByTestId('picture-broken')).toContainText('Total Evaporation')
  await expect(card(page)).toContainText(t('pictures.sourceAws'))
  await expect(card(page)).not.toContainText('SERVER')
  await card(page)
    .getByRole('button', { name: t('pictures.enlarge'), exact: true })
    .click()
  await expect(page.getByRole('dialog').getByTestId('picture-large')).toBeVisible()
  await expect(page.getByRole('dialog')).not.toContainText('Total Evaporation')
})

test('the card and the large view fit the screen', async ({ page, t }) => {
  await open(page, t)
  await expectNoPageScroll(page)
  await card(page)
    .getByRole('button', { name: t('pictures.saved') })
    .click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByTestId('picture-large')).toBeVisible()
  const wide = await dialog.evaluate((d) => {
    const inner = d.querySelector('.overflow-y-auto')!
    return inner.scrollWidth - inner.clientWidth
  })
  expect(wide).toBeLessThanOrEqual(1)
  await expectNoPageScroll(page)
})
