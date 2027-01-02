// The topology of a system (FR-REG-010): who sees what, and an Admin arranging it by dragging. Sample data only: a saved
// drawing must never reach a deployed site from a test run.
import type { Locator, Page } from '@playwright/test'
import { BOARD, expect, expectNoPageScroll, signIn, test } from './fixtures'

test.skip(!!process.env.SIMOLA_E2E_URL, 'sample data only: never saves a drawing on a deployed site')

const PAGE = `${BOARD}/topology`
const NONE = '/systems/WIDB-CAT1/topology'
type T = (key: string) => string
const node = (page: Page, name: string) =>
  page.getByTestId('topology-node').filter({ has: page.getByText(name, { exact: true }) })
const popup = (page: Page) => page.getByTestId('topology-popup')
const lines = (page: Page) => page.getByTestId('topology-stage').locator('path.line')

async function open(page: Page, t: T, who: string, path = PAGE) {
  await page.goto(`/login?next=${path}`)
  await signIn(page, t, who)
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(t('nav.topology'))
}
async function middle(of: Locator) {
  const b = (await of.boundingBox())!
  return { x: b.x + b.width / 2, y: b.y + b.height / 2 }
}
async function drag(page: Page, from: Locator, to: { x: number; y: number }) {
  const a = await middle(from)
  await page.mouse.move(a.x, a.y)
  await page.mouse.down()
  await page.mouse.move((a.x + to.x) / 2, (a.y + to.y) / 2, { steps: 4 })
  await page.mouse.move(to.x, to.y, { steps: 4 })
  await page.mouse.up()
}

test.describe('Topology', () => {
  test('the public sees names, areas and lines, and nothing else', async ({ page, t }) => {
    await page.goto(PAGE)
    await expect(page.getByTestId('topology-node')).toHaveCount(15)
    await expect(lines(page)).toHaveCount(14)
    const stage = page.getByTestId('topology-stage')
    await expect(stage.locator('path.line.cloud')).toHaveCount(1)
    await expect(stage).toContainText('Server & Client')
    // no status, no address, nothing that opens
    await expect(stage.locator('.dot')).toHaveCount(0)
    await expect(stage).not.toContainText(/192\.0\.2|valid/)
    await expect(page.getByTestId('topology-node').locator('xpath=self::*[@tabindex]')).toHaveCount(0)
    await node(page, 'Server 1').dispatchEvent('click')
    await expect(popup(page)).toHaveCount(0)
    await expect(page.getByRole('button', { name: t('topology.arrange') })).toHaveCount(0)
    await expect(page.getByRole('button', { name: t('topology.showAddresses') })).toHaveCount(0)
    await expectNoPageScroll(page)

    // the same as a list, without links
    await page.getByRole('button', { name: t('topology.asList') }).click()
    const list = page.getByTestId('topology-list')
    await expect(list).toContainText('Radio main')
    await expect(list.getByRole('link')).toHaveCount(0)
    await expectNoPageScroll(page)

    // a system nobody has drawn yet says so
    await page.goto(NONE)
    await expect(page.getByTestId('topology-none')).toBeVisible()
  })

  test('a Viewer opens the details, without addresses', async ({ page, t }) => {
    await open(page, t, 'siti')
    const server = node(page, 'Server 1')
    await expect(server.locator('.dot')).toHaveAttribute('data-tone', 'ok')
    await server.press('Enter')
    await expect(popup(page)).toContainText('Server 1')
    await expect(popup(page).getByTestId('topology-status')).toContainText(t('topology.status.data'))
    await expect(popup(page)).toContainText('Hub')
    await expect(popup(page).getByTestId('topology-address')).toHaveCount(0)
    await popup(page)
      .getByRole('link', { name: t('topology.open.equipment') })
      .click()
    await expect(page).toHaveURL(new RegExp(`${BOARD}/equipment/SERVER-1$`))

    // what SIMOLA doesn't read says so
    await page.goto(PAGE)
    await node(page, 'Hub').press('Enter')
    await expect(popup(page).getByTestId('topology-status')).toHaveText(t('topology.notMonitored'))
    await page.keyboard.press('Escape')
    await expect(popup(page)).toHaveCount(0)
    await expect(page.getByRole('button', { name: t('topology.arrange') })).toHaveCount(0)

    // where nothing was drawn, signed-in users still find the equipment in the list
    await page.goto(NONE)
    await expect(page.getByTestId('topology-none')).toHaveText(t('topology.none'))
    await page.getByRole('button', { name: t('topology.asList') }).click()
    await expect(page.getByRole('link', { name: 'Solar power' })).toBeVisible()
  })

  test('on a phone the details come up from below and nothing can be moved', async ({
    page,
    t,
    isMobile,
  }) => {
    test.skip(!isMobile, 'phones only')
    await open(page, t, 'andi')
    await expect(page.getByRole('button', { name: t('topology.arrange') })).toHaveCount(0)
    await page.getByRole('button', { name: t('topology.fit') }).tap()
    await node(page, 'Hub').tap()
    const sheet = (await popup(page).boundingBox())!
    expect(Math.round(sheet.y + sheet.height)).toBe(page.viewportSize()!.height)
    expect(Math.round(sheet.width)).toBe(page.viewportSize()!.width)
    await expectNoPageScroll(page)
  })
})

test.describe('Arranging a topology', () => {
  test.beforeEach(({ isMobile }) => test.skip(!!isMobile, 'arranging needs a wider screen'))

  test('an Admin drags, connects, undoes and saves', async ({ page, t }) => {
    await open(page, t, 'andi')
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    const bar = page.getByTestId('topology-bar')
    const save = bar.getByRole('button', { name: t('records.save') })
    const undo = bar.getByRole('button', { name: t('topology.undo') })
    await expect(save).toBeDisabled()
    await expect(undo).toBeDisabled()

    // a thing goes where it is let go
    const hub = node(page, 'Hub')
    const before = await middle(hub)
    await drag(page, hub, { x: before.x + 60, y: before.y - 40 })
    const after = await middle(hub)
    expect(Math.abs(after.x - before.x - 60)).toBeLessThan(12)
    expect(Math.abs(after.y - before.y + 40)).toBeLessThan(12)
    await expect(popup(page)).toHaveCount(0)

    // from the tray into the drawing, and connected with a power line
    const chip = page.getByTestId('topology-chip').filter({ hasText: 'UPS' })
    const client = await middle(node(page, 'Computer 1'))
    await drag(page, chip, { x: client.x - 120, y: client.y - 60 })
    await expect(node(page, 'UPS')).toBeVisible()
    await expect(chip).toHaveCount(0)
    await page.keyboard.press('Escape')
    await popup(page)
      .getByRole('button', { name: t('common.close') })
      .click()
    await bar.getByRole('button', { name: t('topology.line.power') }).click()
    await node(page, 'UPS').hover()
    await drag(page, node(page, 'UPS').locator('.port'), await middle(node(page, 'Server 1')))
    await expect(lines(page)).toHaveCount(15)
    await expect(page.getByTestId('topology-stage').locator('path.line.power')).toHaveCount(1)

    // Ctrl+Z takes back the line, and only the line
    await page.keyboard.press('Control+z')
    await expect(lines(page)).toHaveCount(14)
    await expect(node(page, 'UPS')).toBeVisible()

    // the same without a pointer: the item's own list, arrows and Delete
    await node(page, 'UPS').press('Enter')
    await popup(page).getByLabel(t('topology.connectTo')).selectOption({ label: 'Server 1' })
    await popup(page)
      .getByRole('button', { name: t('topology.connect'), exact: true })
      .click()
    await expect(lines(page)).toHaveCount(15)
    const x = (await middle(node(page, 'Radio A'))).x
    await node(page, 'Radio A').press('ArrowRight')
    await expect.poll(async () => (await middle(node(page, 'Radio A'))).x).toBeGreaterThan(x)
    await node(page, 'AFTN').press('Delete')
    await expect(node(page, 'AFTN')).toHaveCount(0)
    await expect(page.getByTestId('topology-chip').filter({ hasText: 'AFTN' })).toBeVisible()

    await save.click()
    await expect(page.getByText(t('topology.saved'))).toBeVisible()
    await page.reload()
    await expect(node(page, 'UPS')).toBeVisible()
    await expect(node(page, 'AFTN')).toHaveCount(0)
  })

  test('an area moves with what stands in it', async ({ page, t }) => {
    await open(page, t, 'andi')
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    const label = page.getByRole('button', { name: 'Tower', exact: true })
    const [from, inside, outside] = [
      await middle(label),
      await middle(node(page, 'AFTN')),
      await middle(node(page, 'Hub')),
    ]
    await drag(page, label, { x: from.x - 30, y: from.y + 20 })
    expect((await middle(node(page, 'AFTN'))).x).toBeLessThan(inside.x - 15)
    expect((await middle(node(page, 'Hub'))).x).toBeCloseTo(outside.x, 0)
  })

  test('an area is resized by its corner, which its card leaves free', async ({ page, t }) => {
    await open(page, t, 'andi')
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    // the largest area of the drawing, and a new one, which is chosen at once
    await page.getByRole('button', { name: 'Server & Client', exact: true }).click()
    for (const by of [-40, 60]) {
      await expect(popup(page)).toBeVisible()
      const area = page.locator('.area.chosen')
      const before = (await area.boundingBox())!
      const corner = await middle(page.locator('.corner'))
      await drag(page, page.locator('.corner'), { x: corner.x + by, y: corner.y - 30 })
      const after = (await area.boundingBox())!
      expect(Math.abs(after.width - before.width - by)).toBeLessThan(14)
      expect(Math.abs(after.height - before.height + 30)).toBeLessThan(14)
      await page.locator('[data-palette=area]').press('Enter')
    }
  })

  test('a line says what kind it is, and can be changed', async ({ page, t }) => {
    await open(page, t, 'andi')
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    await node(page, 'Hub').press('Enter')
    await popup(page).getByRole('button', { name: 'Server 1', exact: true }).click()
    const kinds = popup(page).getByRole('group', { name: t('topology.lineKind') })
    await expect(kinds.getByRole('button')).toHaveText(
      ['cable', 'wireless', 'serial', 'radio', 'power', 'cloud'].map((k) => t(`topology.line.${k}`)),
    )
    await kinds.getByRole('button', { name: t('topology.line.serial') }).click()
    await expect(page.getByTestId('topology-stage').locator('path.line.serial')).toHaveCount(1)
    await expect(lines(page)).toHaveCount(14)
  })

  test('addresses are for Admins, and never part of a name', async ({ page, t }) => {
    await open(page, t, 'andi')
    // there at once, both of a computer in two networks; hidden with one press
    const server = node(page, 'Server 1')
    await expect(server).toContainText('192.0.2.10')
    await expect(server).toContainText('198.51.100.10')
    await page.getByRole('button', { name: t('topology.hideAddresses') }).click()
    await expect(server).not.toContainText('192.0.2.10')
    await page.getByRole('button', { name: t('topology.showAddresses') }).click()
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    await node(page, 'Hub').press('Enter')
    const name = popup(page).getByLabel(t('topology.nameHere'))
    await name.fill('Hub 192.0.2.5')
    await expect(popup(page).getByRole('alert')).toHaveText(t('records.error.name_is_address'))
    await name.blur()
    await expect(node(page, 'Hub')).toBeVisible() // not taken over
    await name.fill('Hub tower')
    await popup(page).getByLabel(t('topology.addressAdmin')).fill('192.0.2.5')
    await popup(page).getByLabel(t('topology.addressAdmin')).blur()
    await expect(node(page, 'Hub tower')).toContainText('192.0.2.5')
    // a second one, and a third that has no line of its own any more
    for (const [i, address] of ['198.51.100.5', '203.0.113.5'].entries()) {
      await popup(page)
        .getByRole('button', { name: t('topology.addressAdd') })
        .click()
      await page.keyboard.type(address)
      await popup(page)
        .getByLabel(t('topology.addressNr').replace('{n}', String(i + 2)), { exact: true })
        .blur()
    }
    await expect(node(page, 'Hub tower')).toContainText('198.51.100.5 +1')
    await popup(page)
      .getByRole('button', { name: t('topology.addressDrop').replace('{n}', '1') })
      .click()
    await expect(node(page, 'Hub tower')).not.toContainText('192.0.2.5')
    await expect(node(page, 'Hub tower')).toContainText('203.0.113.5')
  })

  test('equipment has one name, in the topology and in the registry', async ({ page, t }) => {
    await open(page, t, 'andi')
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    const save = page.getByTestId('topology-bar').getByRole('button', { name: t('records.save') })
    const name = popup(page).getByLabel(t('equipment.name'), { exact: true })

    // from here to there: the box is renamed, and the registry with it
    await node(page, 'Server 1').press('Enter')
    await expect(name).toHaveValue('Server 1')
    await expect(popup(page).getByTestId('topology-one-name')).toHaveText(t('topology.nameShared'))
    await name.fill('')
    await expect(popup(page).getByRole('alert')).toHaveText(t('records.error.name_required'))
    await name.fill('Main server')
    await name.blur()
    await expect(node(page, 'Main server')).toBeVisible()
    // drawn in two places, it is still one piece of equipment
    await expect(node(page, 'Radio link')).toHaveCount(2)
    await node(page, 'Radio link').first().press('Enter')
    await expect(popup(page).getByTestId('topology-one-name')).toContainText('2')
    await name.fill('Radio 9')
    await name.blur()
    await expect(node(page, 'Radio 9')).toHaveCount(2)
    await save.click()
    await expect(page.getByText(t('topology.saved'))).toBeVisible()
    await page.goto('/admin/components?list=equipment')
    const rows = page.getByTestId('equipment-row')
    await expect(rows.filter({ hasText: 'SERVER-1' })).toContainText('Main server')
    await expect(rows.filter({ hasText: 'RADIO' })).toContainText('Radio 9')

    // and back: renamed in the registry, the box has the new name
    await page.goto(`${BOARD}/equipment/SERVER-1`)
    await page
      .getByRole('region', { name: t('equipment.details') })
      .getByRole('button', { name: t('flags.edit') })
      .click()
    const form = page.getByTestId('equipment-form')
    await form.getByLabel(t('equipment.name'), { exact: true }).fill('Server A')
    await form.getByRole('button', { name: t('records.save') }).click()
    await expect(form).toHaveCount(0)
    await page.goto(PAGE)
    await expect(node(page, 'Server A')).toBeVisible()
    await expect(node(page, 'Main server')).toHaveCount(0)
  })

  test('nothing is lost: another Admin was faster, or the changes are thrown away', async ({ page, t }) => {
    await open(page, t, 'andi')
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    const bar = page.getByTestId('topology-bar')
    await node(page, 'Hub').press('Delete')
    await page.evaluate(() => localStorage.setItem('simola-sample-topology-changed', '1'))
    await bar.getByRole('button', { name: t('records.save') }).click()
    const problem = page.getByTestId('topology-problem')
    await expect(problem).toContainText('budi')
    await expect(node(page, 'Hub')).toHaveCount(0) // still mine on the screen
    await problem.getByRole('button', { name: t('topology.keepMine') }).click()
    await expect(page.getByText(t('topology.saved'))).toBeVisible()
    await expect(node(page, 'Hub')).toHaveCount(0)

    await page.getByRole('button', { name: t('topology.arrange') }).click()
    await node(page, 'Computer 1').press('Delete')
    await bar.getByRole('button', { name: t('flags.form.cancel') }).click()
    await bar.getByRole('button', { name: t('topology.throwYes') }).click()
    await expect(node(page, 'Computer 1')).toBeVisible()
  })

  test('a first drawing is saved for everybody, with something recorded as equipment on the way', async ({
    page,
    t,
  }) => {
    await open(page, t, 'andi', NONE)
    await expect(page.getByTestId('topology-none')).toHaveText(t('topology.blank'))
    await page.getByRole('button', { name: t('topology.arrange') }).click()
    // a blank sheet: everything waits on the left, and there is nothing to save yet
    await expect(node(page, 'Solar power')).toHaveCount(0)
    await expect(page.getByTestId('topology-chip').filter({ hasText: 'Solar power' })).toBeVisible()
    await expect(page.getByText(t('topology.dropHere'))).toBeVisible()
    await expect(
      page.getByTestId('topology-bar').getByRole('button', { name: t('records.save') }),
    ).toBeDisabled()
    await page.locator('[data-palette=radio]').press('Enter')
    await popup(page).getByLabel(t('topology.nameHere')).fill('Radio 7')
    await popup(page)
      .getByRole('button', { name: t('topology.record') })
      .click()
    const form = page.getByTestId('equipment-form')
    await expect(form.getByLabel(t('equipment.code'), { exact: true })).toHaveValue('RADIO-7')
    await form.getByRole('button', { name: t('equipment.server') }).click()
    await form.getByRole('button', { name: t('records.save') }).click()
    await expect(form).toHaveCount(0)
    await expect(popup(page)).toContainText(t('topology.kind.equipment'))
    await page
      .getByTestId('topology-bar')
      .getByRole('button', { name: t('records.save') })
      .click()
    await expect(page.getByText(t('topology.saved'))).toBeVisible()
    await expect(node(page, 'Radio 7')).not.toHaveClass(/drawn/)
  })
})
