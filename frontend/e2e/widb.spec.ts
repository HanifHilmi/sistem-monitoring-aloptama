// WIDB, AWOS CAT.I Tambelan (Post-MVP A, docs/design/tambelan.md), on the approved screens. The sample holds WIDB's
// real minutes (1 Sep - 10 Dec 2026) and reports; the periods without connection are assumed (src/mocks/widb.ts):
// 11-13 Sep the airport's electricity, 28 Oct Starlink then the electricity, 7 Dec Starlink only.
import { AWOS, expect, expectNoPageScroll, matrix, openRow, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: the tests rely on WIDB sample days')

const WIDB = '/systems/WIDB-CAT1'
const offline = () => sessionStorage.setItem('simola.sample.widb', 'offline')
const before = (s: string, mark: string) => s.slice(0, s.indexOf(mark))

test.describe('WIDB, AWOS CAT.I Tambelan', () => {
  test('a second system on the Dashboard, with its only site', async ({ page, t, lang }) => {
    await page.goto('/')
    const panels = page.getByTestId('system-panel')
    await expect(panels).toHaveCount(3) // and AWS Digi (Post-MVP B)
    const widb = panels.nth(1)
    await expect(widb).toContainText(`${AWOS[lang].cat1} WIDB`)
    await expect(widb).toContainText('Runway 21')
    await expect(widb).toContainText(t('kpi.olaHintOne'))
    await expect(panels.first()).toContainText(t('kpi.olaHint'))
  })

  test('its board: four figures (one CDP) and Runway 21', async ({ page, t, isMobile }) => {
    await page.goto(WIDB)
    const strip = page.getByRole('region', { name: t('board.kpis') })
    await expect(strip.locator(':scope > div')).toHaveCount(4)
    await expect(strip).toContainText(t('kpi.olaHintOne'))
    await expect(matrix(page, t, isMobile)).toContainText('Runway 21')
    await expect(page.getByTestId('no-connection')).toHaveCount(0)
    await expectNoPageScroll(page)
  })

  test('no connection: the notice, the minutes waiting, one Problems item', async ({ page, t }) => {
    await page.addInitScript(offline)
    await page.goto(WIDB)
    const notice = page.getByTestId('no-connection')
    await expect(notice).toContainText(before(t('board.noConnection'), '{time}'))
    await expect(page.getByTestId('waiting-minutes')).toBeVisible()
    await page.getByRole('button', { name: t('problems.open') }).click()
    await expect(page.getByRole('dialog')).toContainText(
      t('problems.code.no_connection').replace('{system}', 'WIDB'),
    )
    await expectNoPageScroll(page)
  })

  test('no connection: counted and named on every page, the Dashboard too', async ({ page, t, lang }) => {
    await page.addInitScript(offline)
    for (const where of ['/', '/systems/WIDN-CAT3', '/systems/DIGI-AWS']) {
      await page.goto(where)
      const button = page.getByRole('button', { name: t('problems.open') })
      await expect(button).toContainText('2') // WIDN's missing field and WIDB's connection
      await button.click()
      const first = page.getByRole('dialog').getByTestId('problem').first() // the most severe first
      await expect(first.getByTestId('problem-system')).toHaveText(AWOS[lang].cat1)
      await expect(first).toContainText(t('problems.code.no_connection').replace('{system}', 'WIDB'))
      await expect(page.getByRole('dialog').getByTestId('problem-system')).toHaveText([
        AWOS[lang].cat1,
        AWOS[lang].cat3,
      ])
      await page.keyboard.press('Escape')
    }
    await page.goto('/') // the Dashboard's panels and the button agree
    await expect(page.getByTestId('system-state').nth(1)).toContainText('1')
  })

  test('each system’s menu shows its own state, wherever you are', async ({ page, isMobile }) => {
    test.skip(isMobile, 'the system menus are in the top bar on wider screens')
    await page.addInitScript(offline)
    await page.goto('/systems/WIDN-CAT3') // on WIDN's board, WIDB's menu still shows WIDB's state
    const tones = page.getByTestId('system-menu').getByTestId('system-tone')
    await expect(tones).toHaveCount(3) // WIDN, WIDB and AWS Digi
    await expect(tones.nth(1)).toHaveAttribute('data-tone', 'bad') // WIDB: no connection
    await page.goto(WIDB) // and on WIDB's, WIDN's menu still shows WIDN's
    await expect(tones).toHaveCount(3)
    await expect(tones.first()).not.toHaveAttribute('data-tone', 'bad')
  })

  test('each system’s menu starts with its own brief, wherever you are', async ({ page, t, isMobile }) => {
    await page.addInitScript(offline)
    const server = t('aws.server')
    for (const where of [WIDB, '/']) {
      await page.goto(where)
      if (isMobile) {
        await page.getByRole('button', { name: t('nav.menu'), exact: true }).click()
        const briefs = page.locator('#mobile-nav').getByTestId('system-status')
        await expect(briefs).toHaveCount(3)
        await expect(briefs.nth(0)).toContainText(/CDP1.*CDP2.*\/21/s)
        await expect(briefs.nth(1)).toContainText(/CDP1.*\/6/s)
        await expect(briefs.nth(1).getByTestId('cdp-no-connection')).toBeVisible()
        await expect(briefs.nth(2)).toContainText(server)
        continue
      }
      const menus = page.getByTestId('system-menu')
      const brief = page.getByRole('menu').getByTestId('system-status')
      await menus.nth(0).getByRole('button').click()
      await expect(brief).toContainText(/CDP1.*CDP2.*\/21/s) // WIDN's, not the system on screen's
      await expect(brief.getByTestId('cdp-no-connection')).toHaveCount(0)
      await page.keyboard.press('Escape')
      await menus.nth(1).getByRole('button').click()
      await expect(brief).toContainText(/CDP1.*\/6/s)
      await expect(brief.getByTestId('cdp-no-connection')).toBeVisible()
      await page.keyboard.press('Escape')
      await menus.nth(2).getByRole('button').click()
      await expect(brief).toContainText(server)
      await page.keyboard.press('Escape')
    }
  })

  test('moving between the systems through the menus shows the system you chose', async ({
    page,
    t,
    isMobile,
  }) => {
    // the top-bar menus on wider screens, the ☰ menu on phones
    const go = async (to: string, quick = false) => {
      if (isMobile) {
        await page.getByRole('button', { name: t('nav.menu'), exact: true }).click()
        await page.locator(`#mobile-nav a[href="${to}"]`).click({ noWaitAfter: quick })
      } else {
        const system = to.includes('WIDB-CAT1') ? 1 : 0
        await page.getByTestId('system-menu').nth(system).getByRole('button').first().click()
        await page.locator(`[role="menuitem"][href="${to}"]`).click({ noWaitAfter: quick })
      }
    }
    const heading = page.getByRole('heading', { level: 1 })
    const notFound = page.getByText(t('site.notFound'))
    // a Runway page to a Runway page, on the other system and back
    await page.goto('/systems/WIDN-CAT3/sites/04')
    await expect(heading).toContainText('04')
    await go('/systems/WIDB-CAT1/sites/21')
    await expect(heading).toContainText('Runway 21')
    await expect(notFound).toHaveCount(0)
    await go('/systems/WIDN-CAT3/sites/22')
    await expect(heading).toContainText('22')
    await expect(notFound).toHaveCount(0)
    // a board to a board: the figures and the sites of the system chosen
    await go('/systems/WIDN-CAT3')
    const strip = page.getByRole('region', { name: t('board.kpis') })
    await expect(strip).toContainText(t('kpi.olaHint'))
    await go('/systems/WIDB-CAT1')
    await expect(strip.locator(':scope > div')).toHaveCount(4)
    await expect(strip).toContainText(t('kpi.olaHintOne'))
    await expect(matrix(page, t, isMobile)).toContainText('Runway 21')
    await expect(matrix(page, t, isMobile)).not.toContainText('Runway 04')
    // quickly back and forth, ending on WIDB's Runway 21
    for (const to of [
      '/systems/WIDN-CAT3/sites/04',
      '/systems/WIDB-CAT1/sites/21',
      '/systems/WIDN-CAT3/sites/22',
    ])
      await go(to, true)
    await go('/systems/WIDB-CAT1/sites/21', true)
    await expect(heading).toContainText('Runway 21')
    await expect(notFound).toHaveCount(0)
  })

  test('reports as logged, without AFTN, for signed-in users too', async ({ page, t }) => {
    await page.goto('/login')
    await signIn(page, t)
    await page.waitForURL((u) => !u.pathname.startsWith('/login'))
    await page.goto(`${WIDB}/reports`)
    await expect(page.getByTestId('latest-metar')).toContainText('METAR WIDB')
    await expect(page.getByText(t('reports.subtitleOne'))).toBeVisible()
    await expect(page.getByRole('tab', { name: t('reports.tab.aftn') })).toHaveCount(0)
    await expect(page.getByTestId('aftn-status')).toHaveCount(0)
  })

  test('the causes of its gaps: the electricity, the DCP, Starlink with nothing lost', async ({
    page,
    t,
    isMobile,
  }) => {
    const sla = async () => {
      await openRow(page, t, isMobile, { name: 'SLA' })
      await expect(page.getByTestId('outages')).toBeVisible()
    }
    await page.goto(`${WIDB}?p=month:2026-09-01`)
    await sla()
    const sept = page.getByTestId('outages')
    await expect(sept.getByTestId('outage').first()).toContainText(t('outages.cause.power_down'))
    await expect(sept).toContainText(t('outages.cause.dcp_down'))

    await page.goto(`${WIDB}?p=month:2026-10-01`)
    await sla()
    const oct = page.getByTestId('outages')
    await expect(oct.getByTestId('outage').first()).toContainText(t('outages.cause.link_down'))
    await expect(oct.getByTestId('outage').first()).toContainText(t('outages.noLoss'))
    await expect(oct).toContainText(t('outages.cause.power_down'))
  })

  test('an Admin sets its two Problems limits in Settings', async ({ page, t }) => {
    await page.goto('/login')
    await signIn(page, t)
    await page.waitForURL((u) => !u.pathname.startsWith('/login'))
    await page.goto('/admin/settings')
    const box = page.getByRole('region', { name: t('settings.problems.title') })
    const noData = box.getByLabel(t('settings.problems.fetch_no_data_min'))
    const late = box.getByLabel(t('settings.problems.fetch_lag_min'))
    await expect(noData).toHaveValue('6')
    await expect(late).toHaveValue('8')
    await noData.fill('0')
    await expect(box.getByText(t('settings.invalid.problems'))).toBeVisible()
    await noData.fill('10')
    await box.getByRole('button', { name: t('settings.save') }).click()
    await expect(box.getByText(t('settings.saved'))).toBeVisible()
    await page.reload()
    await expect(box.getByLabel(t('settings.problems.fetch_no_data_min'))).toHaveValue('10')
  })
})
