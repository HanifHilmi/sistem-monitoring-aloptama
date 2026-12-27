// Sample daily offsets between the three sites over a year (FR-DQ-009): quiet, with one drift that was calibrated
// away and one that goes on, for dev:sample and CI. Days are relative to today.
import type { SiteDrift } from '@/api/types'
import { signedIn } from './accounts'
import { SYSTEM } from './data'
import { dqState } from './dqStore'
import { runningOn } from './flagStore'
import { calibrations } from './records'

const DAY = 86_400_000
const DAYS = 365
const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10)

/** Usual scatter of the daily average, in the field's unit. */
const SCATTER: Record<string, number> = { QNH: 0.05, TEMP: 0.25, RH: 2 }
/** Slow offsets: from, until (days ago), and how far off at the end. */
const SLOW: Record<string, [number, number, number]> = {
  'QNH:04': [70, 0, -0.46],
  'TEMP:22': [215, 150, 1.5],
}

function offsets(field: string, site: string): (number | null)[] {
  const slow = SLOW[`${field}:${site}`]
  const phase = field.length * 7 + site.length * 13
  return Array.from({ length: DAYS }, (_, i) => {
    const ago = DAYS - i // 1 is yesterday
    if (ago === 97 || ago === 98) return null // two days with too little to compare
    const noise = Math.sin(i * 0.9 + phase) * 0.6 + Math.sin(i * 0.23 + phase * 2) * 0.4
    const drift =
      slow && ago <= slow[0] && ago > slow[1] ? ((slow[0] - ago) / (slow[0] - slow[1])) * slow[2] : 0
    return Math.round((noise * SCATTER[field]! * 0.6 + drift) * 1000) / 1000
  })
}

/** Three days running beyond the limit start a warning, three within it end it; days without a value are skipped. */
export function driftsOf(values: (number | null)[], limit: number): { start: number; end: number | null }[] {
  const out: { start: number; end: number | null }[] = []
  let beyond: number[] = []
  let within = 0
  let last = 0
  values.forEach((v, i) => {
    if (v === null) return
    if (Math.abs(v) > limit) {
      beyond.push(i)
      within = 0
      last = i
    } else {
      beyond = []
      within++
    }
    const open = out[out.length - 1]
    if (open && open.end === null) {
      if (within === 3) open.end = last
    } else if (beyond.length === 3) out.push({ start: beyond[0]!, end: null })
  })
  return out
}

export function siteDrift(code: string, now: number): SiteDrift {
  const to = Math.floor(now / DAY) * DAY - DAY
  const from = to - (DAYS - 1) * DAY
  const day = (i: number) => iso(from + i * DAY)
  const rules =
    code === SYSTEM.code
      ? dqState().rules.filter((r) => {
          const v = r.versions[r.versions.length - 1]!
          return r.type === 'spatial' && v.enabled && v.params.drift
        })
      : []
  const fields = rules
    .sort((a, b) => ['QNH', 'TEMP', 'RH'].indexOf(a.field) - ['QNH', 'TEMP', 'RH'].indexOf(b.field))
    .map((r) => {
      const limit = r.versions[r.versions.length - 1]!.params.drift!
      return {
        field: r.field,
        component: r.component_type,
        unit: SYSTEM.fields[r.field]?.unit ?? null,
        limit,
        sites: SYSTEM.sites
          .filter((s) => s.components.some((c) => c.type === r.component_type && c.fields.includes(r.field)))
          .map((s) => {
            const values = offsets(r.field, s.slug)
            const found = driftsOf(values, limit)
            const running = found[found.length - 1]
            return {
              site: s.slug,
              site_code: s.code,
              offsets: values,
              latest: { day: day(DAYS - 1), offset: values[DAYS - 1]! },
              drifts: found.map((d) => ({ start: day(d.start), end: d.end === null ? null : day(d.end) })),
              drifting_since: running && running.end === null ? day(running.start) : null,
              calibrations: calibrations(s.slug, r.component_type)
                .map((c) => c.date)
                .sort(),
            }
          }),
      }
    })
  return {
    system: code,
    from: fields.length ? iso(from) : null,
    to: fields.length ? iso(to) : null,
    fields,
  }
}

/** Problems panel: one minor item per drifting sensor, for signed-in users only. */
export function driftProblems(now: number) {
  if (!signedIn()) return []
  return siteDrift(SYSTEM.code, now).fields.flatMap((f) =>
    f.sites
      .filter((s) => s.drifting_since && !runningOn(s.site, f.component))
      .map((s) => ({
        code: 'sensor_drifting',
        severity: 'minor',
        link: '/internal/health',
        params: {
          site: s.site_code,
          component: f.component,
          field: f.field,
          offset: s.latest!.offset,
          unit: f.unit,
          since: s.drifting_since,
          calibrated: s.calibrations[s.calibrations.length - 1] ?? null,
        },
      })),
  )
}
