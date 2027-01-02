// The AWOS's own network (FR-NET-005 to FR-NET-007): under the drawing of the topology, the dots in it, the ticks an
// Admin sets, and the Problems panel. The sample shows a state chosen in the browser's store (src/mocks/awosnet.ts).
import type { Page } from '@playwright/test'
import { BOARD, expect, expectNoPageScroll, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: the tests rely on made-up faults')

type T = (key: string) => string
const show = (page: Page, state: string) =>
  page.addInitScript((s) => localStorage.setItem('simola-sample-awos', s), state)
const section = (page: Page) => page.getByTestId('awos-net-WIDN-CAT3')
const device = (page: Page, id: number) => page.getByTestId(`awos-device-${id}`)
const fill = (text: string, values: Record<string, string>) =>
  Object.entries(values).reduce((s, [k, v]) => s.replaceAll(`{${k}}`, v), text)

const PAGE = `${BOARD}/topology`
async function open(page: Page, t: T, path = PAGE, who = 'siti') {
  await page.goto(`/login?next=${encodeURIComponent(path)}`)
  await signIn(page, t, who)
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
}

test.describe('the AWOS network', () => {
  test('shows every ticked device, by the way to it', async ({ page, t }) => {
    await open(page, t)
    await expect(section(page)).toContainText('Computer 1')
    await expect(page.getByTestId('awos-net-head')).toContainText(t('awosNet.head.up'))
    await expect(page.getByTestId('awos-net-count')).toContainText('4/4')
    for (const id of [1, 5, 8, 9]) await expect(device(page, id)).toHaveAttribute('data-state', 'up')
    await expect(section(page)).toContainText(
      fill(t('awosNet.group.area'), { area: 'Middle', name: 'Radio link' }),
    )
    await expect(page.getByTestId('awos-net-cdps')).toContainText('CDP1')
    await expect(section(page)).not.toContainText('192.0.2')
    await expect(page.locator('table')).toHaveCount(0)
    await expectNoPageScroll(page)
    // what a place in a strip was
    const strip = device(page, 9).getByRole('img')
    const box = (await strip.boundingBox())!
    await strip.hover({ position: { x: box.width * 0.5, y: 5 } })
    await expect(page.getByTestId('net-tip')).toContainText(t('awosNet.legend.down'))
    // by day
    await page.getByRole('button', { name: t('network.period.30d') }).click()
    await expect(device(page, 8).getByRole('img').locator('i')).toHaveCount(30)
    await expectNoPageScroll(page)
  })

  test('names the first silent device, and what was cut off with it', async ({ page, t }) => {
    await show(page, 'link-down')
    await open(page, t)
    await expect(device(page, 5)).toHaveAttribute('data-state', 'down')
    await expect(device(page, 8)).toHaveAttribute('data-state', 'behind')
    await expect(page.getByTestId('awos-net-count')).toContainText('2/4')
    const note = page.getByTestId('awos-net-note')
    await expect(note).toHaveCount(1)
    await expect(note).toContainText('Radio link')
    await expect(note).toContainText('Camera 1')
    await expectNoPageScroll(page)

    await page.goto(BOARD)
    await page.getByRole('button', { name: t('problems.open') }).click()
    const problem = fill(t('problems.code.awos_cut_off'), { device: 'Radio link', names: 'Camera 1' })
    const item = page.getByTestId('problem').filter({ hasText: problem })
    await expect(item).toHaveCount(1)
    // it leads to the section, under the drawing
    await item.getByRole('link').first().click()
    await expect(page).toHaveURL(/\/topology#awos-net$/)
    await expect(section(page).getByRole('heading', { level: 2 })).toBeInViewport()
  })

  test('stands with its system only: not on the network page, not while arranging, not for a visitor', async ({
    page,
    t,
    isMobile,
  }) => {
    await page.goto(PAGE)
    await expect(page.getByTestId('topology-stage')).toBeVisible()
    await expect(section(page)).toHaveCount(0)
    await open(page, t, PAGE, 'andi')
    await expect(section(page)).toBeVisible()
    if (!isMobile) {
      await page.getByRole('button', { name: t('topology.arrange') }).click()
      await expect(section(page)).toHaveCount(0)
      await page.getByRole('button', { name: t('flags.form.cancel') }).click()
      await expect(section(page)).toBeVisible()
    }
    await page.goto('/network')
    await expect(page.getByTestId('net-aftn')).toBeVisible()
    await expect(section(page)).toHaveCount(0)
  })

  test('a broken way to a CDP reads as that, not as a computer that is off', async ({ page, t }) => {
    await show(page, 'way-down')
    await open(page, t)
    await expect(page.getByTestId('awos-net-sides')).toContainText(t('awosNet.sides.wayText'))
    await expect(page.getByTestId('awos-net-head')).toContainText(t('awosNet.head.up'))
    await page.goto(BOARD)
    await page.getByRole('button', { name: t('problems.open') }).click()
    await expect(page.getByTestId('problem').filter({ hasText: 'Computer 1' })).toContainText('CDP1')
  })

  test('a CDP that only the computer inside misses is running: the cable is red, not the CDP', async ({
    page,
    t,
    isMobile,
  }) => {
    await show(page, 'cdp-silent')
    await open(page, t)
    await expect(device(page, 1)).toHaveAttribute('data-state', 'down')
    const note = page.getByTestId('awos-net-note')
    await expect(note).toContainText(t('awosNet.where.inside').replace('{name}', 'Server 1'))
    await expect(page.getByTestId('awos-net-sides')).toHaveCount(0) // said once, at the top
    if (!isMobile) {
      const cdp = page
        .getByTestId('topology-node')
        .filter({ has: page.getByText('Server 1', { exact: true }) })
      await expect(cdp.locator('.dot')).toHaveAttribute('data-tone', 'ok')
      await expect(page.locator('path.line.silent')).not.toHaveCount(0)
    }
    await page.goto(BOARD)
    await page.getByRole('button', { name: t('problems.open') }).click()
    await expect(page.getByTestId('problem').filter({ hasText: 'Computer 1' })).toContainText('Server 1')
  })

  test('a computer that stopped reporting leaves the devices unknown, never down', async ({ page, t }) => {
    await show(page, 'pc-silent')
    await open(page, t)
    await expect(page.getByTestId('awos-net-note')).toContainText(t('awosNet.unknown'))
    await expect(page.getByTestId('awos-net-count')).toContainText('—/4')
    for (const id of [1, 5, 8, 9]) await expect(device(page, id)).toHaveAttribute('data-state', 'off')
  })

  test('nothing answering at all is said once', async ({ page, t, isMobile }) => {
    await show(page, 'all-silent')
    await open(page, t)
    await expect(page.getByTestId('awos-net-note')).toContainText(t('awosNet.allSilentText'))
    await expect(page.getByTestId('awos-net-count')).toContainText('0/4')
    // in the drawing: the computer's own cable
    if (!isMobile) await expect(page.locator('path.line.silent')).toHaveCount(1)
  })
})

test.describe('the AWOS network in the topology', () => {
  const node = (page: Page, name: string) =>
    page.getByTestId('topology-node').filter({ has: page.getByText(name, { exact: true }) })
  const popup = (page: Page) => page.getByTestId('topology-popup')
  /** Opens a thing of the drawing; the details of the one before may lie over it. */
  async function pick(page: Page, t: T, name: string) {
    const close = popup(page).getByRole('button', { name: t('common.close') })
    if (await close.isVisible()) await close.click()
    await node(page, name).first().click()
  }

  test('a visitor sees no status, a Viewer what was found', async ({ page, t }) => {
    await show(page, 'link-down')
    await page.goto(PAGE)
    await expect(node(page, 'Camera 1')).toBeVisible()
    await expect(page.getByTestId('topology-stage').locator('.dot')).toHaveCount(0)

    await open(page, t, PAGE)
    await pick(page, t, 'Radio link')
    await expect(popup(page).getByTestId('topology-status')).toContainText(t('topology.status.silent'))
    await expect(popup(page)).toContainText('Camera 1')
    await expect(popup(page)).not.toContainText('192.0.2')
    await popup(page)
      .getByRole('button', { name: t('common.close') })
      .click()
    await pick(page, t, 'Camera 1')
    await expect(popup(page).getByTestId('topology-status')).toContainText(t('topology.status.cutOff'))
  })

  test('an Admin ticks what is checked', async ({ page, t, isMobile }) => {
    test.skip(isMobile, 'a drawing is arranged on a wider screen')
    await open(page, t, PAGE, 'andi')
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    const check = page.getByTestId('topology-check')
    const each = check.getByLabel(fill(t('topology.check.each'), { pc: 'Computer 1' }))
    const alert = check.getByLabel(t('topology.check.alert'))
    await pick(page, t, 'Camera 1')
    await expect(each).toBeChecked()
    await expect(alert).toBeChecked()
    await alert.uncheck()
    await pick(page, t, 'Computer 3')
    await expect(alert).not.toBeChecked()
    await each.uncheck()
    await expect(alert).toHaveCount(0)
    await pick(page, t, 'Computer 1')
    await expect(check.getByLabel(t('topology.check.from'))).toBeChecked()
    // a thing that is only drawn can't be checked
    await pick(page, t, 'Hub')
    await expect(check).toHaveCount(0)
    await page.getByRole('button', { name: t('records.save') }).click()
    await expect(page.getByText(t('topology.saved'))).toBeVisible()
    await pick(page, t, 'Computer 3')
    await expect(popup(page).getByTestId('topology-status')).toHaveText(t('topology.notMonitored'))
  })

  test('the computer that checks can only go once nothing is checked from it', async ({
    page,
    t,
    isMobile,
  }) => {
    test.skip(isMobile, 'a drawing is arranged on a wider screen')
    await open(page, t, PAGE, 'andi')
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    await pick(page, t, 'Computer 1')
    await page.getByTestId('topology-check').getByLabel(t('topology.check.from')).uncheck()
    await page.getByRole('button', { name: t('records.save') }).click()
    await expect(page.getByText(t('records.error.check_needs_from'))).toBeVisible()
  })
})
