import type {
  CalibrationCert,
  CalibrationDraft,
  CalibrationResult,
  CalibrationSummary,
  LaikState,
  Part,
} from '@/api/types'
import { LAIK_STATES } from '@/api/types'
import { mainPart, samePart } from './parts'
import { addMonths } from './time'

// Laik operasi (FR-REG-005, D:LAIK): the same rule as the server (simola/records.py laik_state), for the sample data
// and for showing what a form would change before it is saved.
export function laikState(c: CalibrationCert | null, day: string): LaikState {
  if (!c?.next_due) return 'none'
  const known = c.validated_on !== null && c.validated_on <= day
  if (known && c.result === 'tidak_laik') return 'tidak_laik'
  if (day > c.next_due) return 'overdue'
  return known ? 'laik' : 'process'
}
export const counted = (s: LaikState) => s === 'laik' || s === 'process'

/** How many components count as laik operasi, of how many, and how many are in each state; without the components out
 * of service (v2.18). */
export function laikCounts(list: Pick<CalibrationSummary, 'state' | 'in_service'>[]) {
  const by = Object.fromEntries(LAIK_STATES.map((s) => [s, 0])) as Record<LaikState, number>
  const counted = list.filter((c) => c.in_service)
  for (const c of counted) by[c.state]++
  return { laik: by.laik + by.process, total: counted.length, by }
}

// ---- which sensor a calibration was done on (D:SWAP): the same rule as the server's calibrated_parts -------------
type SensorPart = Pick<Part, 'id' | 'role' | 'installed_on' | 'removed_on'>
export const installedOn = (p: SensorPart, day: string) =>
  (!p.installed_on || p.installed_on <= day) && (!p.removed_on || p.removed_on > day)

/** The sensor itself that it names, or the one installed that day, or the next one to go in; and the accessory it
 * names, if it names one. Empty when that is not on record. */
export function calibratedParts<T extends SensorPart>(
  c: { date: string; part_id: number | null },
  parts: readonly T[],
  type: string,
): T[] {
  const main = mainPart(type)
  const named = parts.find((p) => p.id === c.part_id)
  const sensors = parts.filter((p) => main && samePart(p.role, main))
  if (named && sensors.includes(named)) return [named]
  const there = sensors.filter((p) => installedOn(p, c.date)).sort((a, b) => b.id - a.id)[0]
  const later = sensors
    .filter((p) => p.installed_on && p.installed_on > c.date)
    .sort((a, b) => a.installed_on!.localeCompare(b.installed_on!) || a.id - b.id)[0]
  return [named, there ?? later].filter((p) => p !== undefined)
}

/** The day the first of these parts came out, or null while all are installed. */
export const firstRemoval = (parts: readonly SensorPart[]): string | null =>
  parts.flatMap((p) => p.removed_on ?? []).sort()[0] ?? null

/** The sensor installed now, when a calibration of this date is of the one before it: unless it names the new one. */
export function sensorBefore(
  c: { parts: readonly Part[]; type: string },
  date: string,
  part_id: number | null = null,
): Part | null {
  const main = mainPart(c.type)
  const now = c.parts.find((p) => main && samePart(p.role, main) && !p.removed_on)
  return now?.replaces && now.id !== part_id && now.installed_on && date < now.installed_on ? now : null
}

/** Where a day lies between a calibration and its due date, 0 to 1. */
export function dueShare(last: string, nextDue: string, day: string): number {
  const [a, b, d] = [last, nextDue, day].map((x) => Date.parse(`${x}T00:00:00Z`)) as [number, number, number]
  return b <= a ? 1 : Math.min(1, Math.max(0, (d - a) / (b - a)))
}

// ---- the form's fields, for one component or several ------------------------------------------------------------
export interface CalibrationForm {
  date: string
  performed_by: string
  certificate: string
  mode: 'interval' | 'date'
  interval: number
  next_due: string
  validated_on: string
  result: CalibrationResult | ''
  notes: string
}
export const emptyForm = (today: string): CalibrationForm => ({
  date: today,
  performed_by: '',
  certificate: '',
  mode: 'interval',
  interval: 12,
  next_due: '',
  validated_on: '',
  result: '',
  notes: '',
})

export const formDue = (f: CalibrationForm) =>
  f.mode === 'interval' && f.date && Number.isInteger(f.interval) && f.interval > 0
    ? addMonths(f.date, f.interval)
    : f.next_due

/**
 * Why the form can't be saved, as the server would answer (PRD §9.5), or null. `noResult`: a certificate entered
 * before the results were kept may stay without one.
 */
export function formIssue(f: CalibrationForm, today: string, noResult = false): string | null {
  const due = formDue(f)
  if (!f.date) return 'invalid_date'
  if (f.date > today) return 'date_in_future'
  if (!f.performed_by.trim()) return 'performed_by_required'
  if (f.mode === 'interval' && !(Number.isInteger(f.interval) && f.interval >= 1 && f.interval <= 120))
    return 'invalid_interval'
  if (!due) return 'next_due_required'
  if (due <= f.date) return 'next_due_before_date'
  if (f.validated_on && f.validated_on > today) return 'date_in_future'
  if (f.validated_on && f.validated_on < f.date) return 'validated_before_date'
  if (f.result && !f.validated_on) return 'validated_on_required'
  if (f.validated_on && !f.result && !noResult) return 'result_required'
  return null
}

export const formBody = (f: CalibrationForm): Omit<CalibrationDraft, 'component_id' | 'part_id'> => ({
  date: f.date,
  performed_by: f.performed_by.trim(),
  certificate: f.certificate.trim() || null,
  next_due: f.mode === 'date' ? f.next_due : null,
  interval_months: f.mode === 'interval' ? f.interval : null,
  validated_on: f.validated_on || null,
  result: f.result || null,
  notes: f.notes.trim() || null,
})
