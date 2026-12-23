import { describe, expect, it } from 'vitest'
import type { CalibrationResult } from '@/api/types'
import { dueShare, emptyForm, formBody, formDue, formIssue, laikCounts, laikState } from './calibration'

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
    const states = ['laik', 'process', 'process', 'tidak_laik', 'overdue', 'none'] as const
    const list = states.map((state) => ({ state, in_service: true }))
    // a component out of service is not counted (v2.18)
    expect(laikCounts([...list, { state: 'overdue', in_service: false }])).toEqual({
      laik: 3,
      total: 6,
      by: { laik: 1, process: 2, tidak_laik: 1, overdue: 1, none: 1 },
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
