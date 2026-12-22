// Shared wording for validity rules and detections (R2.4): "Range 15–40 °C", "Stuck ≥ 180 min",
// "Step > 3 °C per minute", and what a detection saw.
import type { Detection, Evidence, RuleParams, RuleType } from '@/api/types'
import type { Locale } from '@/i18n'
import { num } from './format'
import { formatDuration } from './flags'

type T = (key: string, values?: Record<string, unknown>) => string

/** Digits for a field's values: one decimal for temperatures, pressure and rain, none otherwise. */
const DIGITS: Record<string, number> = { '°C': 1, hPa: 1, mm: 1 }
export function value(v: number | null | undefined, unit: string | null, lc: Locale): string {
  if (v === null || v === undefined) return '—'
  const digits = Number.isInteger(v) ? 0 : (DIGITS[unit ?? ''] ?? 1)
  const n = num(v, lc, digits)
  if (!unit) return n
  return /^\d/.test(unit)
    ? `${n} ×${unit}`
    : unit === '%' || unit === '°'
      ? `${n}${unit === '%' ? ' %' : '°'}`
      : `${n} ${unit}`
}

const signed = (v: number, unit: string | null, lc: Locale) =>
  `${v > 0 ? '+' : v < 0 ? '−' : ''}${value(Math.abs(v), unit, lc)}`

/** The fields a detection marks: "RH", or "WS + WD" for a stuck rule with a second field (FR-DQ-005). */
export const markedFields = (d: Pick<Detection, 'field' | 'params'>) =>
  d.params.with ? `${d.field} + ${d.params.with}` : d.field

/** "15–40 °C", "≥ 180 min", "> 3 °C" with the rule's parameters. */
export function ruleText(type: RuleType, p: RuleParams, unit: string | null, lc: Locale, t: T): string {
  if (type === 'range') {
    if (p.min !== null && p.min !== undefined && p.max !== null && p.max !== undefined)
      return t('rules.text.range', { min: value(p.min, null, lc), max: value(p.max, unit, lc) })
    if (p.min !== null && p.min !== undefined)
      return t('rules.text.rangeMin', { min: value(p.min, unit, lc) })
    return t('rules.text.rangeMax', { max: value(p.max, unit, lc) })
  }
  if (type === 'stuck') {
    const d = formatDuration(p.minutes ?? 0, t)
    const base = p.with ? t('rules.text.stuckWith', { d, field: p.with }) : t('rules.text.stuck', { d })
    return p.ignore?.length
      ? `${base} ${t('rules.text.ignore', { values: p.ignore.map((v) => value(v, unit, lc)).join(', ') })}`
      : base
  }
  if (type === 'spatial')
    return t('rules.text.spatial', {
      diff: value(p.max_diff, unit, lc),
      d: formatDuration(p.minutes ?? 0, t),
    })
  const change = value(p.max_change, unit, lc)
  if (type === 'spike') return t('rules.text.spike', { change, n: p.back ?? 30 })
  return (p.window ?? 1) > 1
    ? t('rules.text.stepWindow', { change, n: p.window })
    : t('rules.text.step', { change })
}

/** What the rule saw: "value 87 %", "values 104–106 %", "jumped +6.4 °C". `withUnit`: the second field's. */
export function evidenceText(
  type: RuleType,
  e: Evidence,
  unit: string | null,
  lc: Locale,
  t: T,
  withUnit: string | null = null,
): string {
  if (type === 'step' || type === 'spike')
    return t(`detections.evidence.${type}`, { change: signed(e.change ?? 0, unit, lc) })
  if (type === 'spatial') return t('detections.evidence.spatial', { diff: signed(e.diff ?? 0, unit, lc) })
  if (e.with_value !== undefined)
    return t('detections.evidence.stuckWith', {
      value: value(e.value, unit, lc),
      other: value(e.with_value, withUnit, lc),
    })
  if (e.low !== undefined && e.high !== undefined && e.low !== e.high)
    return t('detections.evidence.values', { low: value(e.low, null, lc), high: value(e.high, unit, lc) })
  return t(`detections.evidence.${type}`, { value: value(e.value, unit, lc) })
}
