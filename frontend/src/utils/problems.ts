// Problems (FR-DSH-010) as text, shared by the Problems panel and the dashboard.
import type { Problem, Severity } from '@/api/types'
import type { Locale } from '@/i18n'
import { offsetText } from './drift'

export const SEVERITY_ORDER: Severity[] = ['critical', 'major', 'minor', 'info']

type T = (key: string, values?: Record<string, unknown>, plural?: number) => string

/** "CDP2 isn't producing data", from the problem's code and parameters. */
export function problemMessage(p: Problem, t: T, lc: Locale): string {
  const params: Record<string, string | number> = {}
  for (const [k, v] of Object.entries(p.params))
    if (v !== null && v !== undefined) params[k === 'lag_min' ? 'lag' : k] = v
  // where a network line is broken (FR-NET-001)
  if (p.code.startsWith('net_')) params.cause = t(`network.at.${params.cause}`)
  // the devices that are cut off with another (FR-NET-007)
  if (typeof params.names === 'string')
    params.names = new Intl.ListFormat(lc === 'id' ? 'id-ID' : 'en-GB').format(params.names.split(', '))
  if (typeof params.offset === 'number')
    params.offset = offsetText(params.offset, String(params.field), String(params.unit ?? '') || null, lc)
  const said =
    typeof params.n === 'number'
      ? t(`problems.code.${p.code}`, params, params.n)
      : t(`problems.code.${p.code}`, params)
  // a CDP that SIMOLA doesn't reach: whether it answers the computer inside the AWOS's own network
  return params.inside ? said + t(`problems.inside.${p.code}.${params.inside}`, params) : said
}

/** Severity label colours, the same in the panel and on the dashboard. */
export const SEVERITY_TONE: Record<Severity, string> = {
  critical: 'bg-bad text-on-bad',
  major: 'bg-bad/5 text-bad ring-1 ring-bad/40 ring-inset',
  minor: 'bg-warn/15 text-warn',
  info: 'bg-sunken text-ink-2',
}
