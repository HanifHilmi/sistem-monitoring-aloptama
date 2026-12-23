import { expect, expectNoPageScroll, signIn, test, text } from './fixtures'

// Keys of other applications (FR-INT-001, D:KEY): made once, shown once, turned off for good.
test.describe('application keys', () => {
  test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: needs the sample Admin')

  test('an Admin makes a key, sees it once and turns it off', async ({ page, t, lang }) => {
    const named = (key: string, values: Record<string, string>) =>
      Object.entries(values).reduce((s, [k, v]) => s.replace(`{${k}}`, v), text(lang, key))
    await page.goto('/login?next=/admin/keys')
    await signIn(page, t)
    const cards = page.getByTestId('key-cards').locator(':scope > li')
    await expect(cards).toHaveCount(2)
    await expect(page.getByTestId('keys-open-access')).toBeVisible()
    const history = page.getByTestId('key-history').locator('li')
    await expect(history).toHaveCount(3)
    await expect(page.locator('main table')).toHaveCount(0) // UX-013
    await expectNoPageScroll(page)

    // nothing is chosen for the Admin: a key needs a name and what it may read
    await page.getByRole('button', { name: t('keys.new') }).click()
    const panel = page.getByRole('dialog')
    const make = panel.getByRole('button', { name: t('keys.new') })
    await expect(make).toBeDisabled()
    await panel.getByLabel(t('keys.name')).fill('LOGTEK 2027')
    await expect(make).toBeDisabled()
    await panel.getByRole('radio', { name: t('keys.scope.reports.title') }).check()
    await make.click()
    await expect(panel.getByRole('alert')).toHaveText(t('keys.error.name_taken'))
    await panel.getByLabel(t('keys.name')).fill('Aplikasi uji')
    await make.click()
    const issued = panel.getByTestId('key-issued')
    await expect(issued).toContainText(named('keys.issued.title', { name: 'Aplikasi uji' }))
    const secret = (await issued.locator('code').textContent())!
    expect(secret).toMatch(/^simola_/)
    await panel
      .getByRole('button', { name: t('common.close') })
      .last()
      .click()

    // shown once: the page doesn't have it any more, and the key waits to be used
    await expect(cards).toHaveCount(3)
    expect(await page.content()).not.toContain(secret)
    await expect(cards.first()).toContainText(t('keys.state.unused'))
    await expect(cards.first().getByTestId('key-flow')).toHaveAttribute('data-used', 'false')

    await page.getByRole('button', { name: named('keys.off.title', { name: 'Aplikasi uji' }) }).click()
    await page
      .getByRole('dialog')
      .getByRole('button', { name: t('keys.off.yes'), exact: true })
      .click()
    await expect(cards).toHaveCount(2)
    await expect(history).toHaveCount(4)
    await expect(history.filter({ hasText: 'Aplikasi uji' })).toContainText(t('keys.state.off'))

    await page.goto('/admin/audit')
    await expect(page.locator('ol > li', { hasText: t('audit.action.key_revoked') }).first()).toBeVisible()
    await expect(page.locator('body')).not.toContainText(secret)
  })
})
