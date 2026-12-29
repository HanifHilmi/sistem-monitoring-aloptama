// Pictures of a system's own web page (FR-PIC): which month's saved days go with a period, and its day boxes.
import type { PictureDay } from '@/api/types'
import { addMonths, isoDay, type Period } from '@/utils/time'

export interface DayBox {
  day: string
  n: number
  /** the day's picture, if it has one */
  picture: PictureDay | null
  /** not come yet */
  future: boolean
}

/** The first and last UTC day of the month a period ends in; never a month that hasn't come yet. */
export function monthOf(p: Period, now = new Date()): { from: string; to: string } {
  const last = new Date(Math.min(p.to.getTime() - 60_000, Math.max(p.from.getTime(), now.getTime())))
  const from = `${isoDay(last).slice(0, 7)}-01`
  return { from, to: isoDay(new Date(Date.parse(addMonths(from, 1)) - 86_400_000)) }
}

/** A box for every day of the month. */
export function dayBoxes(
  month: { from: string; to: string },
  days: PictureDay[],
  now = new Date(),
): DayBox[] {
  const byDay = new Map(days.map((d) => [d.day, d]))
  return Array.from({ length: Number(month.to.slice(8)) }, (_, i) => {
    const day = `${month.from.slice(0, 8)}${String(i + 1).padStart(2, '0')}`
    return { day, n: i + 1, picture: byDay.get(day) ?? null, future: day > isoDay(now) }
  })
}

/** A picture as an address an <img> may show: the page's rules allow its own files and data, no blob: addresses. */
export function dataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(reader.error ?? new Error('unreadable'))
    reader.readAsDataURL(blob)
  })
}
