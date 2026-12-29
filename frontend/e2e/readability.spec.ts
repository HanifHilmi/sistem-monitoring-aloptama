// Readability (NFR-ACC-001, UX-006): no text under 11 px, text contrast of at least 4.5:1 in both themes, nothing wider
// than the screen, and on phones a board whose rows and days are large enough for a finger.
import type { Page } from '@playwright/test'
import { BOARD, expect, expectNoPageScroll, matrix, signIn, site, test } from './fixtures'

const DIGI = '/systems/DIGI-AWS'
const PUBLIC = [
  '/',
  `${BOARD}?p=month:2026-10-01`,
  `${BOARD}?p=year:2026-01-01`,
  DIGI,
  site('04'),
  `${BOARD}/topology`,
]
const SIGNED_IN = [
  // with the picture of the system's own web page (FR-PIC-003)
  BOARD,
  DIGI,
  '/network',
  '/network?p=30d',
  '/internal/health',
  `${BOARD}/data-quality`,
  `${BOARD}/reports`,
  `${BOARD}/alarms`,
  `${BOARD}/alarms?tab=history`,
  `${BOARD}/exports`,
  // one sensor, and one piece of supporting equipment (FR-REG-009)
  `${site('04')}/components/ATRH`,
  `${BOARD}/equipment/UPS`,
  // the drawing of its topology, and the same as a list (FR-REG-010)
  `${BOARD}/topology`,
  `${BOARD}/topology?view=list`,
]
const ADMIN = [
  '/',
  ...['users', 'keys', 'audit', 'flags', 'review', 'rules', 'calibration', 'components'].map(
    (p) => `/admin/${p}`,
  ),
  '/admin/components?list=equipment',
]

/** Texts on screen that are smaller than 11 px, or too faint for what they are written on. */
const unreadable = (page: Page) =>
  page.evaluate(() => {
    const ctx = document.createElement('canvas').getContext('2d', { willReadFrequently: true })!
    const rgba = (css: string) => {
      ctx.clearRect(0, 0, 1, 1)
      ctx.fillStyle = css
      ctx.fillRect(0, 0, 1, 1)
      const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data
      return [r!, g!, b!, a! / 255] as const
    }
    const over = (top: readonly number[], under: readonly number[]) =>
      [0, 1, 2].map((i) => top[i]! * top[3]! + under[i]! * (1 - top[3]!))
    const luminance = (c: readonly number[]) => {
      const [r, g, b] = c.map((v) =>
        v / 255 <= 0.03928 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4,
      )
      return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!
    }
    /** What an element is painted on; null when that is a pattern or gradient. */
    const paper = (el: Element) => {
      const layers: (readonly number[])[] = []
      for (let e: Element | null = el; e; e = e.parentElement) {
        const s = getComputedStyle(e)
        if (s.backgroundImage !== 'none') return null
        const c = rgba(s.backgroundColor)
        if (c[3] > 0) layers.push(c)
        if (c[3] > 0.99) break
      }
      return layers.reverse().reduce<readonly number[]>((under, c) => over(c, under), [255, 255, 255])
    }
    const found: string[] = []
    for (const el of document.querySelectorAll('body *')) {
      const own = [...el.childNodes].some((n) => n.nodeType === Node.TEXT_NODE && n.textContent!.trim())
      const box = el.getBoundingClientRect()
      const s = getComputedStyle(el)
      if (!own || box.width < 2 || box.height < 2 || s.visibility === 'hidden') continue
      if (el instanceof SVGElement || el.closest('svg, :disabled, option')) continue
      const what = `"${el.textContent!.trim().slice(0, 40)}" (${el.className})`
      const px = parseFloat(s.fontSize)
      if (px < 10.95) found.push(`${px} px: ${what}`)
      // text beside or on a bar lies over a sibling, which this can't see
      if (s.position === 'absolute') continue
      const ground = paper(el)
      if (!ground) continue
      const [hi, lo] = [luminance(over(rgba(s.color), ground)), luminance(ground)].sort((a, b) => b - a)
      const ratio = (hi! + 0.05) / (lo! + 0.05)
      const large = px >= 24 || (px >= 18.66 && Number(s.fontWeight) >= 700)
      if (ratio < (large ? 3 : 4.5)) found.push(`${ratio.toFixed(2)}:1: ${what}`)
    }
    return [...new Set(found)]
  })

async function check(page: Page, paths: string[]): Promise<void> {
  test.setTimeout(90_000) // up to a dozen pages in one test
  for (const path of paths) {
    await page.goto(path)
    await expect(
      page
        .getByRole('heading', { level: 1 })
        .or(page.getByRole('heading', { level: 2 }))
        .first(),
    ).toBeVisible({ timeout: 30_000 }) // the sample data's own work can hold a page up on a busy machine
    await expect(page.locator('main [aria-busy="true"]')).toHaveCount(0)
    expect.soft(await unreadable(page), path).toEqual([])
    await expectNoPageScroll(page)
  }
}

test.describe('Readability', () => {
  for (const scheme of ['light', 'dark'] as const)
    test.describe(`${scheme} theme`, () => {
      test.use({ colorScheme: scheme })
      test('public pages: text size, contrast and width', async ({ page }) => {
        await check(page, PUBLIC)
      })
      test('pages for signed-in users: text size, contrast and width', async ({ page, t }) => {
        await page.goto(`/login?next=${encodeURIComponent(BOARD)}`)
        await signIn(page, t, 'siti')
        await page.waitForURL((u) => u.pathname === BOARD)
        await check(page, SIGNED_IN)
      })
      test('Admin pages: text size, contrast and width', async ({ page, t }) => {
        await page.goto(`/login?next=${encodeURIComponent('/admin/users')}`)
        await signIn(page, t)
        await page.waitForURL((u) => u.pathname === '/admin/users')
        await check(page, ADMIN)
      })
    })
})

test.describe('The board on a phone', () => {
  test.skip(({ isMobile }) => !isMobile, 'wider screens have the grid')

  test('a row, its calendar, a day; the days add up to the minutes the row lost', async ({ page, t }) => {
    await page.setViewportSize({ width: 360, height: 740 })
    await page.goto(`${BOARD}?p=month:2026-10-01`)
    const box = matrix(page, t, true)
    await expect(box.getByTestId('phone-row').first()).toBeVisible()
    await expect(page.getByRole('grid')).toHaveCount(0)
    await expectNoPageScroll(page)

    // what did well is one line per site, and opens
    const rows = box.getByTestId('phone-row')
    const quiet = box.getByTestId('phone-quiet').first()
    const before = await rows.count()
    await quiet.click()
    await expect(quiet).toHaveAttribute('aria-expanded', 'true')
    expect(await rows.count()).toBeGreaterThan(before)
    for (const b of await rows.all()) expect((await b.boundingBox())!.height).toBeGreaterThanOrEqual(44)

    const cdp = box.getByRole('button', { name: /^CDP1: / })
    const digits = (s: string | null) => Number((s ?? '').replace(/[^\d]/g, '') || 0)
    const lost = digits(((await cdp.getAttribute('aria-label')) ?? '').split('%, ')[1] ?? '')
    await cdp.click()
    const days = page.getByRole('dialog').getByTestId('row-calendar').getByRole('button')
    await expect(days).toHaveCount(31)
    const perDay = await days.evaluateAll((els) =>
      els.map((e) => e.getAttribute('aria-label')!.split('·').pop()!),
    )
    expect(perDay.reduce((n, s) => n + digits(s), 0)).toBe(lost)
    const size = (await days.first().boundingBox())!
    expect(Math.min(size.width, size.height)).toBeGreaterThanOrEqual(38)

    await days.nth(4).click()
    await expect(page.getByRole('dialog').getByText(t('day.minuteMap'))).toBeVisible()
    await page
      .getByRole('dialog')
      .getByRole('button', { name: t('common.back'), exact: true })
      .click()
    await expect(days).toHaveCount(31)
  })

  test('a year: the months of a row, then the days of a month', async ({ page, t }) => {
    await page.goto(`${BOARD}?p=year:2026-01-01`)
    await matrix(page, t, true)
      .getByRole('button', { name: /^CDP1: / })
      .click()
    const calendar = page.getByRole('dialog').getByTestId('row-calendar')
    await expect(calendar.getByRole('button')).toHaveCount(12)
    await calendar.getByRole('button').nth(9).click()
    await expect(calendar.getByRole('button')).toHaveCount(31)
    await expectNoPageScroll(page)
  })
})
