import type { ApplicationKey } from '@/api/types'

// The "Riwayat kunci" timeline (FR-INT-001): one bar per key from the day it was made until it was turned off or now.
export interface KeyBar {
  key: ApplicationKey
  /** where the bar starts and ends on the axis, 0 to 100 */
  left: number
  right: number
  /** where its text goes: in a wide bar, else beside it on the side with room */
  text: 'in' | 'before' | 'after'
}
const DAY = 86_400_000
const MONTH = 30 * DAY

export type KeyState = 'active' | 'unused' | 'off'
export const keyState = (k: ApplicationKey): KeyState =>
  k.revoked_at ? 'off' : k.last_used_at ? 'active' : 'unused'

/** The axis runs from the first key, and at least a month back, until now. */
export function keyTimeline(keys: ApplicationKey[], now: number) {
  const from = Math.min(now - MONTH, ...keys.map((k) => Date.parse(k.created_at)))
  const at = (ms: number) => Math.min(100, Math.max(0, ((ms - from) / (now - from)) * 100))
  const bars: KeyBar[] = keys.map((key) => {
    const right = key.revoked_at ? at(Date.parse(key.revoked_at)) : 100
    const left = Math.min(at(Date.parse(key.created_at)), right - 2 < 0 ? 0 : right - 2) // a new key still shows
    const text = right - left >= 40 ? 'in' : left >= 50 ? 'before' : 'after'
    return { key, left, right: Math.max(right, left + 2), text }
  })
  // the first days of the months between, at most six, none under the labels at both ends
  const months: { at: number; ms: number }[] = []
  const first = new Date(from)
  for (let i = 1; ; i++) {
    const ms = Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + i, 1)
    if (ms >= now) break
    months.push({ ms, at: at(ms) })
  }
  const step = Math.ceil(months.length / 6)
  const ticks = months.filter((m, i) => i % step === 0 && m.at > 14 && m.at < 82)
  return { from, bars, ticks }
}
