// The Admin area's system chooser (2026-11-20): every Admin page says which monitored system it changes, or that it
// is for all of SIMOLA; systems still to come are listed as "coming soon". Read-only, so it can run on a deployed site.
import { expect, expectNoPageScroll, hasAccount, signIn, test } from './fixtures'

// "CAT.III" in English, "Kat. III" in Indonesian (FR-L10N-001)
const CAT3 = /AWOS (CAT\.|Kat\. )III/
const CAT1 = /AWOS (CAT\.|Kat\. )I(?!I)/

test.describe('Admin system chooser', () => {
  test.skip(!hasAccount(), 'needs SIMOLA_E2E_USER and SIMOLA_E2E_PASSWORD on a deployed site')

  test('each Admin page names the system it changes; systems still to come are listed', async ({
    page,
    t,
  }) => {
    await page.goto('/login?next=/admin/components')
    await signIn(page, t)
    await expect(page).toHaveURL(/\/admin\/components/)
    const scope = page.getByTestId('admin-scope')
    await expect(scope).toContainText(CAT3)
    await expect(scope).toContainText(t('admin.scope.system'))
    await expectNoPageScroll(page)

    await page.locator('[data-testid="admin-system"]:visible').click()
    const menu = page.getByRole('menu', { name: t('admin.system.choose') })
    await expect(menu.getByRole('menuitemradio', { checked: true })).toContainText(CAT3)
    await expect(menu.getByTestId('admin-system-soon')).toHaveCount(1) // WIDB and AWS Digi are in SIMOLA now
    await expect(menu.getByTestId('admin-system-soon').first()).toContainText(t('nav.comingSoon'))
    await page.keyboard.press('Escape')
    await expect(menu).toHaveCount(0)

    await page.locator('nav a[href="/admin/users"]:visible').click()
    await expect(scope).toContainText('SIMOLA')
    await expect(scope).toContainText(t('admin.scope.shared'))
    await expect(scope).not.toContainText(CAT3)
  })

  test('the chosen system stays chosen after a reload and when Admin is opened again', async ({
    page,
    t,
  }) => {
    await page.goto('/login?next=/admin/components')
    await signIn(page, t)
    const scope = page.getByTestId('admin-scope')
    await expect(scope).toContainText(CAT3)
    await page.locator('[data-testid="admin-system"]:visible').click()
    await page
      .getByRole('menu', { name: t('admin.system.choose') })
      .getByRole('menuitemradio', { name: CAT1 })
      .click()
    await expect(scope).toContainText(CAT1)
    await page.reload()
    await expect(scope).toContainText(CAT1)
    await page.goto('/')
    await page.goto('/admin/rules')
    await expect(scope).toContainText(CAT1)
  })

  test("a link from a system's page opens Admin on that system, and Back returns", async ({ page, t }) => {
    await page.goto('/login?next=/admin/review?system=WIDB-CAT1')
    await signIn(page, t)
    const scope = page.getByTestId('admin-scope')
    await expect(scope).toContainText(CAT1)
    await expect(page).toHaveURL(/\/admin\/review$/) // the address goes on without the system

    // whatever was chosen before, the link decides
    await page.goto('/systems/WIDN-CAT3/data-quality')
    await page.getByTestId('quality-suspects').getByRole('link').click()
    await expect(scope).toContainText(CAT3)
    await expect(page).toHaveURL(/\/admin\/review$/)
    await page.goBack()
    await expect(page).toHaveURL(/\/systems\/WIDN-CAT3\/data-quality$/)

    // the rest of a link's address stays; a system that isn't in SIMOLA changes nothing
    await page.goto('/admin/review?system=WIDB-CAT1&status=rejected')
    await expect(scope).toContainText(CAT1)
    await expect(page).toHaveURL(/\/admin\/review\?status=rejected$/)
    await page.goto('/admin/review?system=NOT-HERE')
    await expect(page).toHaveURL(/\/admin\/review$/)
    await expect(scope).toContainText(CAT1)
  })

  test('on phones the open section is in view and the station card keeps its name readable', async ({
    page,
    t,
  }) => {
    test.skip(page.viewportSize()!.width >= 1024, 'phones only: wide screens list every section')
    await page.goto('/login?next=/admin/components')
    await signIn(page, t)
    await expect(page).toHaveURL(/\/admin\/components/)
    // Registry sits past the right edge of the section row unless the row scrolls to it
    await expect(page.getByTestId('admin-sections-row').locator('a[aria-current="page"]')).toBeInViewport({
      ratio: 1,
    })
    // the station's details wrap below its name instead of squeezing it into a narrow column
    const station = page.getByTestId('station')
    await expect(station).toBeVisible()
    const name = (await station.locator('div').first().boundingBox())!
    const details = (await station.locator('dl').boundingBox())!
    expect(details.y).toBeGreaterThanOrEqual(name.y + name.height - 1)
    expect(name.width).toBeGreaterThan(250)
    await expectNoPageScroll(page)
  })
})
