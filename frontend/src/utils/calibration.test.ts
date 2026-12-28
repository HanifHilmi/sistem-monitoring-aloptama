import { describe, expect, it } from 'vitest'
import type { CalibrationResult, Part } from '@/api/types'
import {
  calibratedParts,
  dueShare,
  emptyForm,
  formBody,
  formDue,
  formIssue,
  installedOn,
  laikCounts,
  laikState,
  sensorBefore,
} from './calibration'
import { mainPart } from './parts'

// Laik operasi (FR-REG-005, D:LAIK): the same cases as the server's test_a_component_is_laik_operasi_as_agreed.
describe('laikState', () => {
  const next_due = '2027-10-08'
  const on = (day: string, validated_on: string | null, result: CalibrationResult | null) =>
    laikState({ next_due, validated_on, result }, day)

  it('counts from the calibration on, also while the certificate is in process', () => {
    expect(laikState(null, '2026-12-23')).toBe('none')
    expect(laikState({ next_due: null, validated_on: null, result: null }, '2026-12-23')).toBe('none')
    expect(on('2026-10-08', null, null)).toBe('process')
  })
  it('follows the certificate from the day it was validated', () => {
    expect(on('2027-01-11', '2027-01-12', 'tidak_laik')).toBe('process')
    expect(on('2027-01-12', '2027-01-12', 'tidak_laik')).toBe('tidak_laik')
    expect(on('2027-01-12', '2027-01-12', 'laik')).toBe('laik')
    expect(on('2027-01-13', '2027-01-12', null)).toBe('laik') // entered before the results were kept
  })
  it('counts on the due day and not after it', () => {
    expect(on('2027-10-08', '2027-01-12', 'laik')).toBe('laik')
    expect(on('2027-10-09', '2027-01-12', 'laik')).toBe('overdue')
    expect(on('2027-10-09', null, null)).toBe('overdue')
    expect(on('2027-10-09', '2027-01-12', 'tidak_laik')).toBe('tidak_laik')
  })
  it('adds the states up', () => {
    const states = ['laik', 'process', 'process', 'tidak_laik', 'overdue', 'replaced', 'none'] as const
    const list = states.map((state) => ({ state, in_service: true }))
    // a component out of service is not counted (v2.18)
    expect(laikCounts([...list, { state: 'overdue', in_service: false }])).toEqual({
      laik: 3,
      total: 7,
      by: { laik: 1, process: 2, tidak_laik: 1, overdue: 1, replaced: 1, none: 1 },
    })
  })
})

describe('the calibration form', () => {
  const today = '2026-12-23'
  const f = { ...emptyForm(today), date: '2026-10-08', performed_by: 'BMKG' }
  it('fills the due date from the interval', () => {
    expect(formDue(f)).toBe('2027-10-08')
    expect(formDue({ ...f, mode: 'date', next_due: '2027-01-01' })).toBe('2027-01-01')
  })
  it('refuses what the server refuses', () => {
    expect(formIssue(f, today)).toBeNull()
    expect(formIssue({ ...f, performed_by: ' ' }, today)).toBe('performed_by_required')
    expect(formIssue({ ...f, date: '2026-12-24' }, today)).toBe('date_in_future')
    expect(formIssue({ ...f, mode: 'date', next_due: '2026-10-08' }, today)).toBe('next_due_before_date')
    expect(formIssue({ ...f, result: 'laik' }, today)).toBe('validated_on_required')
    const done = { ...f, validated_on: '2026-12-01' }
    expect(formIssue({ ...done, result: 'laik' }, today)).toBeNull()
    expect(formIssue(done, today)).toBe('result_required')
    expect(formIssue(done, today, true)).toBeNull() // entered before the results were kept
    expect(formIssue({ ...done, result: 'laik', validated_on: '2026-10-07' }, today)).toBe(
      'validated_before_date',
    )
  })
  it('sends an interval or a date, never both', () => {
    expect(formBody(f)).toMatchObject({
      interval_months: 12,
      next_due: null,
      result: null,
      validated_on: null,
    })
    expect(formBody({ ...f, mode: 'date', next_due: '2027-01-01' })).toMatchObject({
      interval_months: null,
      next_due: '2027-01-01',
    })
  })
})

describe('dueShare', () => {
  it('places a day between the calibration and its due date', () => {
    expect(dueShare('2026-01-01', '2026-01-11', '2026-01-06')).toBeCloseTo(0.5)
    expect(dueShare('2026-01-01', '2026-01-11', '2026-02-01')).toBe(1)
    expect(dueShare('2026-01-01', '2026-01-01', '2026-01-01')).toBe(1)
  })
})

const part = (id: number, role: string, installed: string | null, extra: Partial<Part> = {}): Part => ({
  id,
  component_id: 1,
  role,
  manufacturer: null,
  model: null,
  firmware: null,
  installed_on: installed,
  removed_on: null,
  replaces: null,
  replaced_by: null,
  notes: null,
  ...extra,
})

// The same cases as the server's test (tests/unit/test_records.py): calibrated on 8 October, replaced on the 14th.
describe('which sensor a calibration was done on (D:SWAP)', () => {
  const old = part(2, 'Thermohygrometer', '2025-12-23', { removed_on: '2026-10-14', replaced_by: 41 })
  const shield = part(40, 'MARS', '2025-12-23')
  const now = part(41, 'thermohygrometer ', '2026-10-14', { replaces: 2 })
  const parts = [old, shield, now]
  const of = (date: string, part_id: number | null = null) =>
    calibratedParts({ date, part_id }, parts, 'ATRH')

  it('is the sensor installed that day, or the part the certificate names', () => {
    expect(of('2026-10-08')).toEqual([old])
    expect(of('2026-10-13')).toEqual([old])
    expect(of('2026-10-14')).toEqual([now]) // the day of the swap
    expect(of('2026-09-01', 41)).toEqual([now]) // calibrated before it was sent
    expect(of('2026-10-08', 40)).toEqual([shield, old]) // an accessory: with the sensor of that day
    expect(of('2025-01-01')).toEqual([old]) // the first one to go in
    expect(calibratedParts({ date: '2026-10-08', part_id: null }, [], 'ATRH')).toEqual([])
    expect(calibratedParts({ date: '2026-10-08', part_id: null }, [shield], 'ATRH')).toEqual([])
  })

  it('stops counting on the day it came out', () => {
    expect(installedOn(old, '2026-10-13')).toBe(true)
    expect(installedOn(old, '2026-10-14')).toBe(false)
    expect(installedOn(now, '2026-10-13')).toBe(false)
    expect(installedOn(now, '2026-10-14')).toBe(true)
    expect(installedOn(part(1, 'Barometer', null), '2020-01-01')).toBe(true)
  })

  it('warns while a form that does not name the new sensor is dated before the sensor now installed', () => {
    const c = { parts: [shield, now], type: 'ATRH' }
    expect(sensorBefore(c, '2026-10-13')).toBe(now)
    expect(sensorBefore(c, '2026-10-13', 40)).toBe(now) // naming an accessory
    expect(sensorBefore(c, '2026-10-13', 41)).toBeNull()
    expect(sensorBefore(c, '2026-10-14')).toBeNull()
    expect(
      sensorBefore({ parts: [part(3, 'Barometer', '2026-10-14')], type: 'BARO' }, '2026-10-01'),
    ).toBeNull()
  })

  it('knows the sensor of every component type', () => {
    expect(mainPart('RVR')).toBe('Visibility sensor')
    expect(mainPart('EVLEVEL')).toBe('Water level sensor')
    expect(mainPart('SOMETHING')).toBeUndefined()
  })
})
