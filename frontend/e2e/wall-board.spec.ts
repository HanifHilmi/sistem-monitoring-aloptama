// One system's board of this month as a wall screen (FR-DSH-015): `/wall/<system>`. Every line of the system stands on
// one screen, in text that is read from across the room, and the band under the head says whether something is wrong.
import type { Page } from '@playwright/test'
import { AWOS, expect, expectNoPageScroll, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'uses states of the sample')

const scene = (page: Page, value: string) =>
  page.addInitScript((v) => localStorage.setItem('simola-sample-wall', v), value)
const band = (page: Page) => page.getByTestId('board-band')
const row = (page: Page, name: string) =>
  page.getByTestId('board-row').filter({ has: page.getByTestId('board-name').filter({ hasText: name }) })

/** Texts that are cut or past the edge, and the smallest text on the screen (px). */
const measure = (page: Page) =>
  page.evaluate(() => {
    const texts = [...document.querySelectorAll<HTMLElement>('[data-testid="wall-board"] *')].filter(
      (e) =>
        !e.closest('.sr-only') &&
        getComputedStyle(e).visibility !== 'hidden' &&
        [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim()),
    )
    const cut = texts.filter(
      (e) =>
        e.getBoundingClientRect().right > innerWidth + 1 ||
        (e.clientWidth && !e.closest('.board-days') && e.scrollWidth > e.clientWidth + 1),
    )
    const screen = document.documentElement
    return {
      cut: cut.map((e) => e.textContent!.trim().slice(0, 30)),
      smallest: Math.min(...texts.map((e) => parseFloat(getComputedStyle(e).fontSize))),
      scrolls: screen.scrollHeight > screen.clientHeight + 1,
    }
  })

test("each system's month has a wall screen of its own, and says which system it is", async ({
  page,
  t,
  lang,
}) => {
  await scene(page, 'normal')
  for (const [code, name, lines] of [
    ['WIDN-CAT3', `${AWOS[lang].cat3} WIDN`, 28], // SLA, OLA, two CDPs, three sites with seven components each
    ['WIDB-CAT1', `${AWOS[lang].cat1} WIDB`, 10],
    ['DIGI-AWS', 'AWS Digi', 13],
  ] as const) {
    await page.goto(`/wall/${code}`)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(name)
    await expect(page.getByTestId('board-row')).toHaveCount(lines)
    await expect(band(page)).toHaveAttribute('data-tone', 'ok')
    await expect(page.getByTestId('board-state')).toContainText(t('wall.normal'))
    await expectNoPageScroll(page)
  }
  // an AWS has its own words, and its one site isn't called by the system's name again
  await expect(row(page, t('aws.server'))).toHaveCount(1)
  await expect(row(page, t('wall.allSensors'))).toHaveCount(1)
  // nothing on it to operate
  await expect(page.getByRole('button')).toHaveCount(0)
  await expect(page.getByRole('navigation')).toHaveCount(0)
})

test('a fault fills the band, and its line has a sign of its own', async ({ page, t }) => {
  await scene(page, 'many')
  await page.goto('/wall/WIDN-CAT3')
  await expect(band(page)).toHaveAttribute('data-tone', 'major')
  await expect(page.getByTestId('board-state')).toContainText('CDP2')
  await expect(band(page)).toContainText(t('wall.for.m').replace('{m}', '17'))
  await expect(band(page)).toContainText(t('wall.more').split(' | ').at(-1)!.replace('{n}', '4'))
  await expect(band(page)).toContainText('12/21')
  await expect(row(page, 'CDP2')).toContainText('×')
  await expect(row(page, 'CDP1')).not.toContainText('×')
  // Runway 22 without data, two sensors of Runway 04 with a missing field: seven, CDP2 and two
  await expect(page.getByTestId('board-name').filter({ hasText: '×' })).toHaveCount(8)
  await expect(page.getByTestId('board-name').filter({ hasText: '!' })).toHaveCount(2)
})

test('no connection: nothing is known, so nothing is called broken or complete', async ({ page, t }) => {
  await page.addInitScript(() => sessionStorage.setItem('simola.sample.widb', 'offline'))
  await page.goto('/wall/WIDB-CAT1')
  await expect(band(page)).toHaveAttribute('data-tone', 'major')
  await expect(band(page)).toContainText('?/6')
  await expect(page.getByTestId('board-name').filter({ hasText: '×' })).toHaveCount(0)
  await expect(row(page, 'ATRH')).toContainText(t('status.unknown'))
})

test("a day without figures shows neither '—%' nor 'no minute lost'", async ({ page, isMobile }) => {
  await page.clock.install({ time: '2027-01-02T10:20:00Z' }) // WIDB's sample ends in December
  await page.goto('/wall/WIDB-CAT1')
  await expect(page.getByTestId('board-figure')).toHaveText(['—', '—'])
  // the days, the figure, and the minutes lost, which a phone has no room for
  await expect(row(page, 'ATRH').getByRole('cell')).toHaveText(isMobile ? ['', '—'] : ['', '—', ''])
})

test('without new data the board says so and turns grey, and recovers by itself', async ({ page, t }) => {
  await scene(page, 'normal')
  await page.clock.install()
  await page.goto('/wall/WIDN-CAT3')
  await page.clock.runFor(2000)
  await expect(band(page)).toHaveAttribute('data-tone', 'ok')
  await page.evaluate(() => {
    const real = window.fetch
    Object.assign(window, { back: () => (window.fetch = real) })
    window.fetch = () => Promise.reject(new TypeError('no network'))
  })
  await page.clock.runFor(4 * 60_000)
  await expect(band(page)).toHaveAttribute('data-tone', 'lost')
  await expect(page.getByTestId('board-state')).toContainText(t('wall.lost').split('{')[0]!.trim())
  await expect(page.getByTestId('board-main')).toHaveClass(/grayscale/)
  await expect(page.getByTestId('board-row')).toHaveCount(28) // the last figures stay, in grey
  await page.evaluate(() => (window as unknown as { back: () => void }).back())
  await page.clock.runFor(60_000)
  await expect(band(page)).toHaveAttribute('data-tone', 'ok')
  await expect(page.getByTestId('board-main')).not.toHaveClass(/grayscale/)
})

test("when only the month's figures can't be read, they say since when", async ({ page, t }) => {
  await scene(page, 'normal')
  await page.clock.install()
  await page.goto('/wall/WIDN-CAT3')
  await page.clock.runFor(2000)
  await expect(page.getByTestId('board-row')).toHaveCount(28)
  await page.evaluate(() => {
    const real = window.fetch
    window.fetch = (input, init) =>
      String(input instanceof Request ? input.url : input).includes('/matrix')
        ? Promise.reject(new TypeError('no answer'))
        : real(input, init)
  })
  await page.clock.runFor(7 * 60_000)
  await expect(page.getByTestId('board-month-old')).toContainText(
    t('wall.notReadSince').split('{')[0]!.trim(),
  )
  await expect(band(page)).toHaveAttribute('data-tone', 'ok') // the state now is still read
})

test('every line stands on one screen, at every size a TV has', async ({ page, isMobile }) => {
  test.skip(isMobile, 'a phone scrolls')
  await scene(page, 'many')
  for (const code of ['WIDN-CAT3', 'WIDB-CAT1', 'DIGI-AWS']) {
    await page.goto(`/wall/${code}`)
    await expect(page.getByTestId('board-row').first()).toBeVisible()
    for (const [width, height] of [
      [1920, 1080],
      [1366, 768],
      [1280, 720],
      [3840, 2160],
      [1080, 1920],
    ] as const) {
      await page.setViewportSize({ width, height })
      await expect
        .poll(() => measure(page), { message: `${code}, ${width} × ${height}` })
        .toMatchObject({ cut: [], scrolls: false })
    }
  }
})

test('on a full HD screen nothing is smaller than 22 px', async ({ page, isMobile }) => {
  test.skip(isMobile, 'about a TV')
  await scene(page, 'many')
  await page.setViewportSize({ width: 1920, height: 1080 })
  for (const code of ['WIDN-CAT3', 'WIDB-CAT1', 'DIGI-AWS']) {
    await page.goto(`/wall/${code}`)
    await expect(page.getByTestId('board-row').first()).toBeVisible()
    await expect.poll(async () => (await measure(page)).smallest).toBeGreaterThanOrEqual(21.9)
  }
})
