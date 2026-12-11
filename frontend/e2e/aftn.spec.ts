// The AFTN check (R3.12, FR-RPT-005/006): for Viewers and Admins only. The sample fixes yesterday's data: the METAR
// and MET REPORT logged at 19:59 were not sent, a METAR COR went out at 12:07 with no report behind it, CDP2 logged
// five METARs of its own from 21:30 (not checked, D9) and sent one MET REPORT at about 16:00 (a fault), and two
// routine METARs went out under the SPECI heading SPID32 (D10).
import { BOARD, expect, expectNoPageScroll, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: the tests rely on the fixed sample day')

const REPORTS = `${BOARD}/reports`
const yesterday = () => new Date(Date.now() - 86_400_000).toISOString().slice(0, 10)

test.describe('AFTN check', () => {
  test('the public sees the reports without their AFTN status', async ({ page, t }) => {
    await page.goto(`${REPORTS}?tab=archive&day=${yesterday()}`)
    await expect(page.getByTestId('report-row').first()).toBeVisible()
    await expect(page.getByTestId('aftn-status')).toHaveCount(0)
    await expect(page.getByTestId('aftn-day-summary')).toHaveCount(0)
    await expect(page.getByRole('tab', { name: t('reports.tab.aftn') })).toHaveCount(0)
  })

  test("a day's reports with their AFTN status, and only those not sent", async ({ page, t }) => {
    await page.goto('/login')
    await signIn(page, t)
    await page.waitForURL((u) => !u.pathname.startsWith('/login'))
    await page.goto(`${REPORTS}?tab=archive&day=${yesterday()}`)
    const list = page.getByTestId('report-day-list')
    await expect(page.getByTestId('aftn-day-summary')).toBeVisible()
    await expect(list.locator('[data-aftn="sent"]').first()).toBeVisible()
    // CDP2's own METARs are not checked: AFTN goes out from CDP1 only
    const mine = list.getByTestId('report-row').filter({ has: page.locator('[data-aftn="not_checked"]') })
    await expect(mine).toHaveCount(5)
    await expect(mine.first()).toContainText('CDP2')
    await page.getByTestId('aftn-not-sent-only').check()
    await expect(page).toHaveURL(/aftn=not_sent/)
    const rows = list.getByTestId('report-row')
    await expect(rows).toHaveCount(1)
    await expect(rows.first()).toContainText(/19:59:\d\d/)
    await expect(rows.first().locator('[data-aftn="not_sent"]')).toBeVisible()
    await expectNoPageScroll(page)
  })

  test("a day's AFTN messages, CDP2's marked, and the one without a report", async ({ page, t }) => {
    await page.goto('/login')
    await signIn(page, t)
    await page.waitForURL((u) => !u.pathname.startsWith('/login'))
    await page.goto(`${REPORTS}?tab=aftn&day=${yesterday()}`)
    const list = page.getByTestId('aftn-message-list')
    await expect(list.getByTestId('aftn-message').first()).toBeVisible()
    const files = page.getByTestId('aftn-files')
    await expect(files.locator('[data-file="found"]')).toHaveCount(2)
    await expect(list.getByTestId('aftn-other-cdp')).toHaveCount(1)
    await expect(list.getByTestId('aftn-message').filter({ hasText: 'XXXXYYYY' })).toHaveCount(1)
    await page.getByLabel(t('reports.aftn.onlyUnmatched')).check()
    await expect(list.getByTestId('aftn-message')).toHaveCount(1)
    await expect(list.getByTestId('aftn-no-report')).toBeVisible()
    await expect(list).toContainText('METAR COR')
    await expectNoPageScroll(page)
  })

  test('a METAR under the SPECI heading is marked, on the message and on the report', async ({ page, t }) => {
    await page.goto('/login')
    await signIn(page, t)
    await page.waitForURL((u) => !u.pathname.startsWith('/login'))
    await page.goto(`${REPORTS}?tab=aftn&day=${yesterday()}`)
    const list = page.getByTestId('aftn-message-list')
    await expect(list.getByTestId('aftn-message').first()).toBeVisible()
    await expect(list.getByTestId('aftn-wrong-heading')).toHaveCount(2)
    await page.getByLabel(t('reports.aftn.onlyWrongHeading')).check()
    const rows = list.getByTestId('aftn-message')
    await expect(rows).toHaveCount(2)
    for (const row of await rows.all()) {
      await expect(row.getByTestId('aftn-wrong-heading')).toContainText('SPID32')
      await expect(row.locator('pre')).toContainText(/^METAR /)
    }
    await expectNoPageScroll(page)

    await page.goto(`${REPORTS}?tab=archive&day=${yesterday()}`)
    const reports = page.getByTestId('report-day-list')
    await expect(reports.getByTestId('aftn-status').first()).toBeVisible()
    const marked = reports.getByTestId('aftn-wrong-heading')
    await expect(marked).toHaveCount(2)
    await expect(marked.first()).toHaveText(`SPID32 · ${t('reports.aftn.wrongHeading')}`)
    const markedRows = reports
      .getByTestId('report-row')
      .filter({ has: page.getByTestId('aftn-wrong-heading') })
    await expect(markedRows.locator('[data-aftn="sent"]')).toHaveCount(2) // still sent
    await expectNoPageScroll(page)
  })
})
