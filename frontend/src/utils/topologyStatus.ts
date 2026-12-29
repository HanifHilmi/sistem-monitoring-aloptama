// What SIMOLA knows of the things in a topology (FR-REG-010): only from what it already reads. Nothing is asked for the
// drawing, so most things have no status, which means "not monitored" and never "all is well".
import type { NetworkResponse, StatusResponse, TopoNode } from '@/api/types'

export type TopoTone = 'ok' | 'warn' | 'bad' | 'off'
export interface TopoStatus {
  tone: TopoTone
  text: string
  /** since when there has been no data, or a line has been down or up */
  since: string | null
}
type Translate = (key: string, named?: Record<string, unknown>) => string

function siteStatus(slug: string, live: StatusResponse, t: Translate): TopoStatus | null {
  const site = live.sites.find((s) => s.slug === slug)
  if (!site) return null
  if (site.no_data) return { tone: 'bad', text: t('topology.status.noData'), since: site.last_data_minute }
  const known = site.components.filter((c) => c.status !== 'not_in_service')
  if (known.every((c) => c.status === 'unknown'))
    return { tone: 'off', text: t('topology.status.unknown'), since: null }
  const valid = known.filter((c) => c.status === 'valid').length
  // a sensor under a mark that is still running is a known fault (utils/systemTone.ts)
  const fine = known.every((c) => c.status === 'valid' || c.status === 'flagged')
  return {
    tone: fine ? 'ok' : 'warn',
    text: t('topology.status.valid', { n: valid, total: known.length }),
    since: null,
  }
}

function cdpStatus(code: string, live: StatusResponse, t: Translate): TopoStatus | null {
  const cdp = live.cdps.find((c) => c.code === code)
  if (!cdp) return null
  if (cdp.contact?.state === 'lost')
    return { tone: 'bad', text: t('topology.status.lost'), since: cdp.contact.since }
  if (cdp.data_flow === 'unknown') return { tone: 'off', text: t('topology.status.unknown'), since: null }
  return cdp.data_flow === 'producing'
    ? { tone: 'ok', text: t('topology.status.data'), since: null }
    : { tone: 'bad', text: t('topology.status.noData'), since: cdp.last_data_minute }
}

function lineStatus(kind: 'aftn' | 'intranet', net: NetworkResponse, t: Translate): TopoStatus | null {
  if (kind === 'aftn') {
    if (!net.aftn) return null
    const { state, since } = net.aftn
    const tone = state === 'sending' ? 'ok' : state === 'stopped' ? 'bad' : 'off'
    return { tone, text: t(`network.aftn.state.${state}`), since: tone === 'bad' ? since : null }
  }
  const line = net.lines.find((l) => l.line === 'intranet')
  if (!line || line.state === 'none') return null // no server set up: not monitored
  const tone = line.state === 'up' ? 'ok' : line.state === 'down' ? 'bad' : 'off'
  return { tone, text: t(`network.state.${line.state}`), since: tone === 'bad' ? line.since : null }
}

/** The status of every thing SIMOLA knows something about, by its id in the drawing. */
export function statusesOf(
  nodes: TopoNode[],
  live: StatusResponse | null,
  net: NetworkResponse | null,
  t: Translate,
): Record<string, TopoStatus> {
  const out: Record<string, TopoStatus> = {}
  for (const n of nodes) {
    let found: TopoStatus | null = null
    if (n.kind === 'site' && n.site && live) found = siteStatus(n.site, live, t)
    else if (n.kind === 'equipment' && n.equipment?.cdp && live) found = cdpStatus(n.equipment.cdp, live, t)
    else if ((n.kind === 'aftn' || n.kind === 'intranet') && net) found = lineStatus(n.kind, net, t)
    if (found) out[n.id] = found
  }
  return out
}
