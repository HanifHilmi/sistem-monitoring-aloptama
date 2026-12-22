// Drift between sites (FR-DQ-009): how a sensor's daily offset from the other sites is written.
import type { Locale } from '@/i18n'
import { num } from './format'

/** QNH drifts by tenths of a hectopascal; temperature and humidity by whole units. */
const DIGITS: Record<string, number> = { QNH: 2 }

/** "−0.43 hPa", "+1.2 °C"; an offset that rounds to nothing has no sign. */
export function offsetText(v: number, field: string, unit: string | null, lc: Locale): string {
  const digits = DIGITS[field] ?? 1
  const zero = Number(Math.abs(v).toFixed(digits)) === 0
  return `${zero ? '' : v < 0 ? '−' : '+'}${num(Math.abs(v), lc, digits)}${unit ? ` ${unit}` : ''}`
}
