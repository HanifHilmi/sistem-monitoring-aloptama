import { test as base, expect, type Locator, type Page } from '@playwright/test'
import en from '../src/i18n/en.json' with { type: 'json' }
import id from '../src/i18n/id.json' with { type: 'json' }

export type Lang = 'en' | 'id'
const messages: Record<Lang, unknown> = { en, id }

/** Text of an i18n key in a language; fails loudly on a missing key so a renamed key breaks the test, not the UI. */
export function text(lang: Lang, key: string): string {
  const v = key
    .split('.')
    .reduce<unknown>((o, k) => (o as Record<string, unknown> | undefined)?.[k], messages[lang])
  if (typeof v !== 'string') throw new Error(`missing i18n key "${key}" (${lang})`)
  return v
}

export interface Options {
  lang: Lang
}

interface Fixtures {
  t: (key: string) => string
  errors: string[]
}

export const test = base.extend<Options & Fixtures>({
  lang: ['id', { option: true }],
  t: async ({ lang }, use) => use((key) => text(lang, key)),
  page: async ({ page, lang }, use) => {
    await page.addInitScript((l) => localStorage.setItem('simola.locale', l), lang)
    await use(page)
  },
  // Every test also fails on an uncaught script error or a console error (CSP violations included).
  errors: [
    async ({ page }, use) => {
      const errors: string[] = []
      page.on('pageerror', (e) => errors.push(e.message))
      page.on('console', (m) => {
        if (m.type() === 'error') errors.push(m.text())
      })
      await use(errors)
      expect(errors, 'browser errors').toEqual([])
    },
    { auto: true },
  ],
})

export { expect }

/** The category is the one part of a name that differs per language (FR-L10N-001). */
export const AWOS: Record<Lang, { cat3: string; cat1: string }> = {
  en: { cat3: 'AWOS CAT.III', cat1: 'AWOS CAT.I' },
  id: { cat3: 'AWOS Kat. III', cat1: 'AWOS Kat. I' },
}

/** The page itself never scrolls sideways (wide tables scroll inside their own box). */
export async function expectNoPageScroll(page: Page): Promise<void> {
  const { scroll, client } = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    client: document.documentElement.clientWidth,
  }))
  expect(scroll, 'page width').toBeLessThanOrEqual(client + 1)
}

/** The system board (the Dashboard at / lists every system). */
export const BOARD = '/systems/WIDN-CAT3'
/** The board's availability: a grid on wider screens; on phones one large button per row (UX-006). */
export const matrix = (page: Page, t: (key: string) => string, isMobile: boolean): Locator =>
  page.getByRole(isMobile ? 'group' : 'grid', { name: t('board.matrix') })

/** Opens a row of the board. Phones show a component's full name, and fold away the ones that did well. */
export async function openRow(
  page: Page,
  t: (key: string) => string,
  isMobile: boolean,
  row: { name: string; long?: string },
  box: Locator = matrix(page, t, isMobile),
): Promise<void> {
  if (!isMobile) return box.getByRole('rowheader', { name: row.name, exact: true }).first().click()
  const button = box.getByRole('button', { name: new RegExp(`^${row.long ?? row.name}:`) }).first()
  await expect(box.getByTestId('phone-row').first()).toBeVisible()
  if (!(await button.isVisible())) await box.getByTestId('phone-quiet').first().click()
  await button.click()
}

export const site = (slug: string) => `${BOARD}/sites/${slug}`

/** Password of every sample account (src/mocks/accounts.ts). Against a deployed site, set
 *  SIMOLA_E2E_USER and SIMOLA_E2E_PASSWORD instead. */
export const SAMPLE_PASSWORD = 'sampel-sandi-12'
export const hasAccount = () => !process.env.SIMOLA_E2E_URL || !!process.env.SIMOLA_E2E_PASSWORD

/** Fills the sign-in page that is on screen and submits it. */
export async function signIn(page: Page, t: (key: string) => string, username = 'andi'): Promise<void> {
  await page.getByLabel(t('auth.username')).fill(process.env.SIMOLA_E2E_USER ?? username)
  await page
    .getByLabel(t('auth.password'), { exact: true })
    .fill(process.env.SIMOLA_E2E_PASSWORD ?? SAMPLE_PASSWORD)
  await page.getByRole('button', { name: t('auth.signIn'), exact: true }).click()
}
