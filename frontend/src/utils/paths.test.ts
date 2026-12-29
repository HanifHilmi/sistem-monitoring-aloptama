import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import { adminPath, componentPath, equipmentPath } from './paths'

describe('links into the Admin area', () => {
  it('name their system', () => {
    expect(adminPath('WIDB-CAT1', 'review')).toBe('/admin/review?system=WIDB-CAT1')
    expect(adminPath('WIDB-CAT1', 'review', { status: 'suspect', id: 7 })).toBe(
      '/admin/review?system=WIDB-CAT1&status=suspect&id=7',
    )
  })
})

describe('the pages other applications link to (FR-REG-008)', () => {
  it('never change their form', () => {
    expect(componentPath('WIDN-CAT3', '04', 'ATRH')).toBe('/systems/WIDN-CAT3/sites/04/components/ATRH')
    expect(equipmentPath('WIDN-CAT3', 'UPS')).toBe('/systems/WIDN-CAT3/equipment/UPS')
  })
})

describe("requests about one rule name the rule's system", () => {
  afterEach(() => vi.unstubAllGlobals())
  it('for its versions and for deleting it', async () => {
    const asked: string[] = []
    vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
      asked.push(`${init?.method ?? 'GET'} ${url}`)
      return Promise.resolve(new Response('{}', { headers: { 'Content-Type': 'application/json' } }))
    })
    await api.ruleVersions('WIDB-CAT1', 43)
    await api.deleteRule('WIDB-CAT1', 43)
    expect(asked[0]).toContain('/admin/rules/43/versions?system=WIDB-CAT1')
    expect(asked[1]).toMatch(/^DELETE .*\/admin\/rules\/43\?system=WIDB-CAT1$/)
  })
})
