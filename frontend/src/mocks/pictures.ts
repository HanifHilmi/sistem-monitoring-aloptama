// Sample pictures of a system's own web page (FR-PIC): plain stand-ins with made-up values, not the real pages.
import type { Pictures } from '@/api/types'

const DAY = 86_400_000
const EVERY = 5 * 60_000
const NONE = 14 // the day of each month without a picture, to show what that looks like
const DARK = { bg: '#000', head: '#8f8fff', name: '#1f9d2f', value: '#ff0' }
const LIGHT = { bg: '#eef1f5', head: '#2f3b52', name: '#5b6b86', value: '#111a2b' }

const isoDate = (ms: number) => new Date(ms).toISOString().slice(0, 10)
const time = (ms: number) => new Date(ms).toISOString().slice(0, 19) + 'Z'
const newest = (code: string, now: number) =>
  // Tambelan's page doesn't answer in the sample: its last picture is some time old
  Math.floor(now / EVERY) * EVERY + 4_000 - (code === 'WIDB-CAT1' ? 20 * 60_000 : 0)
const has = (day: string, now: number) =>
  Number(day.slice(8)) !== NONE && Date.parse(day) <= now && day >= '2026-10-01'

export function pictures(code: string, from: string, to: string, now: number): Pictures {
  const days = []
  for (let t = Date.parse(from); t <= Date.parse(to); t += DAY) {
    const day = isoDate(t)
    if (has(day, now)) days.push({ day, taken_at: time(t + 65_000), cdp: 'CDP1' })
  }
  const taken = newest(code, now)
  return {
    generated_at: time(now),
    every_min: EVERY / 60_000,
    latest: {
      state: code === 'WIDB-CAT1' ? 'no_answer' : 'ok',
      tried_at: time(newest('', now)),
      taken_at: time(taken),
      shown_at: time(taken - 60_000),
      cdp: code === 'DIGI-AWS' ? 'SERVER' : 'CDP1',
    },
    days,
    broken:
      code === 'DIGI-AWS' ? [{ component: 'EVLEVEL', site: 'aws-digi', since: '2026-04-09T01:43:00Z' }] : [],
  }
}

/** A stand-in for one picture; null when that day has none. */
export function picture(code: string, which: string, now: number): string | null {
  if (which !== 'latest' && !has(which, now)) return null
  const at = which === 'latest' ? newest(code, now) : Date.parse(which) + 65_000
  const c = code === 'DIGI-AWS' ? LIGHT : DARK
  const values = [
    ['Wind', '010° 9 kt'],
    ['Temperature', '28.6 °C'],
    ['Dew Point', '25.0 °C'],
    ['QNH', '1013.7 hPa'],
  ]
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="800" viewBox="0 0 1280 800" font-family="Arial, sans-serif">
<rect width="1280" height="800" fill="${c.bg}"/>
<text x="60" y="80" font-size="44" font-weight="700" fill="${c.head}">${code}</text>
<text x="1220" y="80" font-size="44" font-weight="700" fill="${c.head}" text-anchor="end">${time(at).slice(0, 16).replace('T', ' ')} Z</text>
${values
  .map(
    ([n, v], i) =>
      `<text x="${60 + (i % 2) * 600}" y="${230 + Math.floor(i / 2) * 200}" font-size="30" fill="${c.name}">${n}</text><text x="${60 + (i % 2) * 600}" y="${300 + Math.floor(i / 2) * 200}" font-size="60" font-weight="700" fill="${c.value}">${v}</text>`,
  )
  .join('\n')}
<text x="60" y="740" font-size="26" fill="${c.name}">Sample picture, not the real page</text>
</svg>`
}
