// What SIMOLA knows of the things in a topology (FR-REG-010): from what it already reads, and from the computer that
// checks the ticked devices on the AWOS's own network (FR-NET-006). Anything else has no status, which means "not
// monitored" and never "all is well".
import type { AwosNet, NetworkResponse, StatusResponse, TopoNode } from '@/api/types'
import { whole } from './awosNet'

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

/** A device of the AWOS's own network, or the computer in it that checks (FR-NET-006). */
function insideStatus(id: number, awos: AwosNet, t: Translate): TopoStatus | null {
  if (awos.computer?.id === id) {
    const { state, since } = awos.computer
    const tone = state === 'reporting' ? 'ok' : state === 'silent' ? 'warn' : 'off'
    return { tone, text: t(`topology.status.pc_${state}`), since }
  }
  const d = awos.devices.find((x) => x.id === id)
  if (!d) return null
  const said = (tone: TopoTone, key: string, since: string | null = null) => ({
    tone,
    text: t(`topology.status.${key}`, { ms: d.delay_ms === null ? 0 : whole(d.delay_ms) }),
    since,
  })
  if (d.via === 'tailscale' && d.state === 'up') return said('ok', 'online')
  if (d.via === 'tailscale' && d.state === 'self') return said('off', 'offline', d.since)
  if (d.state === 'up') return said('ok', d.delay_ms === null ? 'present' : 'answers')
  // a computer that somebody may have switched off is no fault
  if (d.state === 'self') return said(d.alert ? 'bad' : 'off', 'silent', d.since)
  if (d.state === 'before') return said('off', 'cutOff')
  return said('off', d.state === 'none' ? 'neverMeasured' : 'unknown')
}

/** The status of every thing SIMOLA knows something about, by its id in the drawing. */
export function statusesOf(
  nodes: TopoNode[],
  live: StatusResponse | null,
  net: NetworkResponse | null,
  t: Translate,
  awos: AwosNet | null = null,
): Record<string, TopoStatus> {
  const out: Record<string, TopoStatus> = {}
  for (const n of nodes) {
    let found: TopoStatus | null = null
    if (n.kind === 'site' && n.site && live) found = siteStatus(n.site, live, t)
    else if (n.kind === 'equipment' && n.equipment?.cdp && live) found = cdpStatus(n.equipment.cdp, live, t)
    else if ((n.kind === 'aftn' || n.kind === 'intranet') && net) found = lineStatus(n.kind, net, t)
    // a CDP says whether its data comes; whether it answers inside is among its details
    if (!found && n.kind === 'equipment' && n.equipment && awos) found = insideStatus(n.equipment.id, awos, t)
    if (found) out[n.id] = found
  }
  return out
}
