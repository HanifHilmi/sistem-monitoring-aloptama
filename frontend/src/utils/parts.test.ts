import { describe, expect, it } from 'vitest'
import type { Part } from '@/api/types'
import {
  equipmentParts,
  missingParts,
  partLanes,
  partModel,
  partName,
  partsSummary,
  sortParts,
  suggestCode,
  usualParts,
} from './parts'

const part = (role: string, extra: Partial<Part> = {}): Part => ({
  id: 1,
  component_id: 1,
  role,
  manufacturer: null,
  model: null,
  firmware: null,
  installed_on: null,
  removed_on: null,
  replaces: null,
  replaced_by: null,
  notes: null,
  ...extra,
})

describe('sensor parts (R3.7)', () => {
  it('lists the usual parts; an RVR with ambient light also has the ALS unit', () => {
    expect(usualParts('ATRH')).toEqual(['Thermohygrometer', 'MARS'])
    expect(usualParts('RVR', ['RVR', 'VIS'])).not.toContain('ALS')
    expect(usualParts('RVR', ['RVR', 'VIS', 'ALS'])).toEqual([
      'Transmitter 1',
      'Transmitter 2',
      'Receiver 1',
      'Receiver 2',
      'Logger',
      'ALS',
    ])
    expect(usualParts('UNKNOWN')).toEqual([])
  })

  it('offers the usual parts not recorded yet, whatever their case or spacing', () => {
    const installed = [part('receiver  1'), part('Transmitter 1'), part('Spare cable')]
    expect(missingParts(usualParts('RVR'), installed)).toEqual(['Transmitter 2', 'Receiver 2', 'Logger'])
  })

  it('sorts installed parts in the usual order, others after by name', () => {
    const sorted = sortParts(
      [part('Blower'), part('Heater'), part('Ceilometer'), part('Cable')],
      usualParts('CEL'),
    )
    expect(sorted.map((p) => p.role)).toEqual(['Ceilometer', 'Blower', 'Cable', 'Heater'])
  })

  it('sums a sensor up in one line', () => {
    const parts = [
      part('Thermohygrometer', { manufacturer: 'Vaisala', model: 'HMP155', serial_number: 'K1' }),
    ]
    expect(partsSummary(parts)).toEqual({ model: 'Vaisala HMP155', more: 0, serial: 'K1' })
    expect(partsSummary([...parts, part('MARS')]).more).toBe(1)
    expect(partsSummary([])).toEqual({ model: '', more: 0, serial: null })
    expect(partModel(part('MARS', { manufacturer: 'Vaisala' }))).toBe('Vaisala')
  })
})

describe('supporting equipment (FR-REG-008)', () => {
  it('offers the parts its code speaks of, and the main unit for everything', () => {
    const offered = (code: string, name = 'X') => equipmentParts({ code, name })
    expect(offered('UPS')).toEqual(['Main unit', 'Battery'])
    expect(offered('PC-2')).toEqual(['Main unit', 'Monitor'])
    expect(offered('SOLAR')).toContain('Charge controller')
    expect(offered('SWITCH')).toEqual(['Main unit'])
    // the name says it too: a code can be changed to anything
    expect(offered('A1', 'UPS, rack 2')).toEqual(['Main unit', 'Battery'])
    expect(offered('SUPS', 'Supply')).toEqual(['Main unit'])
  })

  it('tells one unit from the other by its serial number', () => {
    expect(partName({ role: 'Battery', serial_number: 'B-1' })).toBe('Battery (S/N B-1)')
    expect(partName({ role: 'Battery', serial_number: null })).toBe('Battery')
  })

  it('suggests a code the server accepts: capitals, digits and hyphens, 20 at most', () => {
    expect(suggestCode('Computer 2')).toBe('COMPUTER-2')
    expect(suggestCode('  Média   converter (north) ')).toBe('MEDIA-CONVERTER')
    expect(suggestCode('Uninterruptiblepowersupply')).toBe('UNINTERRUPTIBLEPOWER')
    expect(suggestCode('!?')).toBe('')
    for (const n of ['Computer 2', 'Média converter (north)', 'A -- B'])
      expect(suggestCode(n)).toMatch(/^[A-Z0-9]+(-[A-Z0-9]+)*$/)
  })
})

describe('the replacement timeline (partLanes)', () => {
  it('puts the units that followed each other on one line, in the usual order', () => {
    const first = part('Battery', {
      id: 1,
      installed_on: '2019-08-14',
      removed_on: '2022-08-19',
      replaced_by: 2,
    })
    const second = part('Battery', { id: 2, installed_on: '2022-08-19', replaces: 1 })
    const main = part('Main unit', { id: 3, installed_on: '2019-08-14' })
    const lanes = partLanes([second, main, first], ['Main unit', 'Battery'])
    expect(lanes.map((l) => [l.role, l.bars.map((b) => b.part.id)])).toEqual([
      ['Main unit', [3]],
      ['Battery', [1, 2]],
    ])
  })

  it('starts a replacement without an installation date where the part before it came out', () => {
    const first = part('Main unit', { id: 1, removed_on: '2024-03-12', replaced_by: 2 })
    const second = part('Main unit', { id: 2, replaces: 1 })
    const [lane] = partLanes([first, second], [])
    expect(lane!.bars.map((b) => [b.from, b.to])).toEqual([
      [null, '2024-03-12'],
      ['2024-03-12', null],
    ])
  })

  it('gives two units of one name their own lines while both are installed', () => {
    const a = part('Battery', { id: 1, installed_on: '2020-01-01' })
    const b = part('Battery', { id: 2, installed_on: '2021-01-01' })
    expect(partLanes([a, b], [])).toHaveLength(2)
  })

  it('keeps the line, under its new name, when a part is renamed at its replacement', () => {
    const a = part('Receiver', {
      id: 1,
      installed_on: '2020-01-01',
      removed_on: '2021-01-01',
      replaced_by: 2,
    })
    const b = part('Receiver 1', { id: 2, installed_on: '2021-01-01', replaces: 1 })
    expect(partLanes([a, b], []).map((l) => [l.role, l.bars.length])).toEqual([['Receiver 1', 2]])
  })
})
