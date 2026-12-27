// J1 daily check (PRD §6.4, §15.3): board → figures and problems → a site → a component chart.
import type { Page } from '@playwright/test'
import {
  BOARD,
  expect,
  expectNoPageScroll,
  hasAccount,
  matrix,
  openRow,
  signIn,
  test,
  text,
  type Lang,
} from './fixtures'

const PCT = /^\d{1,3}[.,]\d{2}\s?%$/

/** Opens the board and waits for its figures and matrix, so later clicks do not land on a moving page. */
async function openBoard(page: Page, t: (key: string) => string, isMobile: boolean): Promise<void> {
  await page.goto(BOARD)
  await expect(
    page
      .getByRole('region', { name: t('board.kpis') })
      .getByText(PCT)
      .first(),
  ).toBeVisible()
  const box = matrix(page, t, isMobile)
  await expect((isMobile ? box.getByTestId('phone-row') : box.getByRole('gridcell')).first()).toBeVisible()
}

test.describe('J1 daily check', () => {
  test('board shows the headline figures and the availability matrix', async ({ page, t, isMobile }) => {
    await page.goto(BOARD)
    await expect(page.getByRole('heading', { level: 1 })).toContainText(t('board.title'))

    const kpis = page.getByRole('region', { name: t('board.kpis') })
    await expect(kpis).toContainText('SLA')
    await expect(kpis).toContainText('OLA')
    await expect(kpis.getByText(PCT).first()).toBeVisible()

    const box = matrix(page, t, isMobile)
    for (const name of ['SLA', 'OLA'])
      await expect(
        isMobile
          ? box.getByRole('button', { name: new RegExp(`^${name}: \\d`) })
          : box.getByRole('rowheader', { name, exact: true }),
      ).toBeVisible()
    await expectNoPageScroll(page)
  })

  test('a day in the matrix opens its detail, which closes again', async ({ page, t, isMobile }) => {
    await openBoard(page, t, isMobile)
    const panel = page.getByRole('dialog')
    if (isMobile) {
      await openRow(page, t, isMobile, { name: 'SLA' }) // a row, then a day of its calendar
      await panel.getByTestId('row-calendar').getByRole('button').first().click()
    } else await matrix(page, t, isMobile).getByRole('gridcell').first().click()
    await expect(panel.getByText(t('day.minuteMap'))).toBeVisible()
    await panel.getByRole('button', { name: t('common.close') }).click()
    await expect(panel).toBeHidden()
  })

  test('switching to a year shows one column per month', async ({ page, t, isMobile }) => {
    await openBoard(page, t, isMobile)
    const year = page.getByRole('button', { name: t('period.year'), exact: true })
    await year.click()
    await expect(year).toHaveAttribute('aria-pressed', 'true')

    if (isMobile) {
      await openRow(page, t, isMobile, { name: 'SLA' })
      await expect(page.getByTestId('row-calendar').getByRole('button')).toHaveCount(12)
    } else {
      // The header row reads: label, the 12 months, then % and lost minutes.
      const heads = matrix(page, t, isMobile).getByRole('columnheader')
      await expect.poll(async () => (await heads.allInnerTexts()).map((h) => h.trim()).indexOf('%')).toBe(13)
    }
    await expectNoPageScroll(page)
  })

  test('the problems panel opens', async ({ page, t, isMobile }) => {
    await openBoard(page, t, isMobile)
    await page
      .getByRole('button', { name: t('problems.open') })
      .first()
      .click()
    const panel = page.getByRole('dialog')
    await expect(panel).toBeVisible()
    await expect(panel).toContainText(t('problems.title'))
  })

  test('a site shows its sensors, and a field opens its chart', async ({ page, t, isMobile }) => {
    await openBoard(page, t, isMobile)
    // Sites are in the system's menu in the top bar; on a phone, in the ☰ menu.
    const menu = page.getByRole('button', { name: t('nav.menu'), exact: true })
    if (await menu.isVisible()) await menu.click()
    else await page.getByTestId('system-menu').first().getByRole('button').click()
    await page.locator(`a[href^="${BOARD}/sites/"]:visible`).first().click()
    await expect(page).toHaveURL(/\/sites\/[^/]+$/)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()

    const block = page.locator('main section[aria-label]').first()
    const tiles = block.getByTestId('field-tiles') // a tile per field, no table (UX-013)
    await expect(tiles).toBeVisible()
    await tiles.locator('button[aria-expanded="false"]').first().click()
    await expect(tiles.locator('button[aria-expanded="true"]')).toHaveCount(1)
    await expect(block.locator('canvas').first()).toBeVisible()

    const d31 = page.getByRole('button', { name: t('window.preset.31d'), exact: true })
    await d31.click()
    await expect(d31).toHaveAttribute('aria-pressed', 'true')
    await expect(block.locator('canvas').first()).toBeVisible()
    await expectNoPageScroll(page)
  })

  test('the language switch changes the page and is remembered', async ({ page, lang, isMobile }) => {
    const other: Lang = lang === 'id' ? 'en' : 'id'
    await openBoard(page, (key) => text(lang, key), isMobile)
    // on a phone, language and theme are in the ☰ menu
    if (isMobile) await page.getByRole('button', { name: text(lang, 'nav.menu'), exact: true }).click()
    await page
      .getByRole('button', { name: `${text(lang, 'nav.language')}: ${text(lang, 'nav.switchTo')}` })
      .click()
    await expect(page.getByRole('heading', { level: 1 })).toContainText(text(other, 'board.title'))
    expect(await page.evaluate(() => localStorage.getItem('simola.locale'))).toBe(other)
  })

  test('the system health page asks for a sign-in, then loads', async ({ page, t }) => {
    test.skip(!hasAccount(), 'needs SIMOLA_E2E_USER and SIMOLA_E2E_PASSWORD on a deployed site')
    await page.goto('/internal/health')
    await expect(page).toHaveURL(/\/login\?next=/)
    await signIn(page, t, 'siti')
    await expect(page.getByRole('heading', { level: 1 })).toContainText(t('health.title'))
  })
})
