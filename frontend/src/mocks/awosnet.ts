// Sample answers for the AWOS's own network (FR-NET-006), made up around the present minute from the ticks in the
// sample topology. The browser's store `simola-sample-awos` can hold a state to show: 'link-down' (a radio link, and
// the camera behind it), 'way-down' (SIMOLA doesn't reach the CDP, the computer inside does), 'cdp-silent' (the other way
// round), 'pc-silent', 'all-silent' or 'never'. Without it everything answers, but for a computer that somebody switched off in the night.
import type { AwosDevice, AwosNet, AwosNetResponse, AwosRun, NetPeriod, Problem } from '@/api/types'
import { SYSTEM } from './data'
import * as equipment from './equipment'
import { ticked } from './topology'

const MIN = 60_000
const DAY = 86_400_000
const LENGTH: Record<NetPeriod, number> = { '24h': DAY, '7d': 7 * DAY, '30d': 30 * DAY }
const iso = (t: number) => new Date(t).toISOString()
const shown = () => localStorage.getItem('simola-sample-awos') ?? 'fine'

/** The radio link, and the camera behind it (mocks/equipment.ts). */
const LINK = 5
const BEHIND: Record<number, number[]> = { 8: [LINK] }
const DELAY: Record<number, number> = { 1: 0.6, [LINK]: 3.2, 8: 4.1, 9: 0.9 }

interface Fault {
  /** minutes ago that it began, and how long it lasted */
  ago: number
  long: number
  kind: AwosRun['kind']
}
function faultsOf(id: number): Fault[] {
  const scene = shown()
  const out: Fault[] = [{ ago: 861, long: 6, kind: 'off' }]
  const own = (kind: AwosRun['kind']) => (BEHIND[id] ? 'before' : kind)
  if (id === LINK || BEHIND[id]) {
    out.push({ ago: 1120, long: 7, kind: own('self') })
    if (scene === 'link-down') out.push({ ago: 37, long: 37, kind: own('self') })
  }
  if (id === 9) out.push({ ago: 905, long: 380, kind: 'self' })
  if (id === 1 && scene === 'cdp-silent') out.push({ ago: 9, long: 9, kind: 'self' })
  if (scene === 'pc-silent') out.push({ ago: 26, long: 26, kind: 'off' })
  if (scene === 'all-silent') out.push({ ago: 12, long: 12, kind: 'all' })
  return out.sort((a, b) => b.ago - a.ago)
}

function device(
  e: { id: number; name: string; cdp: string | null },
  icon: AwosDevice['icon'],
  alert: boolean,
) {
  return (period: NetPeriod, end: number): AwosDevice => {
    const start = end - LENGTH[period]
    const never = shown() === 'never'
    const faults = never ? [] : faultsOf(e.id)
    const running = faults.find((f) => f.ago === f.long)
    const off = faults.filter((f) => f.kind === 'off').reduce((n, f) => n + f.long, 0)
    const down = faults.filter((f) => f.kind !== 'off').reduce((n, f) => n + f.long, 0)
    const measured = never ? 0 : LENGTH[period] / MIN - off
    const state = never ? 'none' : !running ? 'up' : running.kind === 'off' ? 'unknown' : running.kind
    return {
      id: e.id,
      name: e.name,
      icon,
      cdp: e.cdp,
      via: 'computer',
      alert,
      area: e.id === LINK ? 'Middle' : null,
      group: e.id === LINK || BEHIND[e.id] ? LINK : null,
      over: e.id === LINK ? 'wireless' : 'cable',
      before: BEHIND[e.id] ?? [],
      state,
      since: state === 'up' || state === 'none' || state === 'unknown' ? null : iso(end - running!.ago * MIN),
      cut_by: state === 'before' ? LINK : null,
      delay_ms: state === 'up' ? (DELAY[e.id] ?? 1) : null,
      usual_ms: never ? null : [DELAY[e.id] ?? 1, (DELAY[e.id] ?? 1) + 1.4],
      measured,
      up: measured - (never ? 0 : down),
      runs:
        period === '30d'
          ? []
          : never
            ? [{ kind: 'off', from: iso(start), to: iso(end), before: null }]
            : faults.map((f) => ({
                kind: f.kind,
                from: iso(end - f.ago * MIN),
                to: iso(end - (f.ago - f.long) * MIN),
                before: f.kind === 'before' ? LINK : null,
              })),
      ...(period === '30d' && {
        days: Array.from({ length: 30 }, (_, i) => ({
          day: iso(start + i * DAY).slice(0, 10),
          measured: never ? 0 : i === 29 ? 1440 - off : 1440,
          up: never ? 0 : i === 29 ? 1440 - off - down : 1440,
        })),
      }),
    }
  }
}

/** GET /network/awos. */
export function awosNetworks(period: NetPeriod, now: number): AwosNetResponse {
  const end = Math.floor(now / MIN) * MIN
  const scene = shown()
  const systems = [SYSTEM.code].flatMap((code): AwosNet[] => {
    const ticks = ticked(code)
    const things = new Map(equipment.numbered(code, now).map((e) => [e.id, e]))
    const pc = ticks.find((x) => x.check === 'from')
    const devices = ticks
      .filter((x) => x.check !== 'from' && things.has(x.id))
      .map((x) => device(things.get(x.id)!, x.icon, x.check === 'alert')(period, end))
      .sort((a, b) => (a.group ?? 0) - (b.group ?? 0) || a.before.length - b.before.length || a.id - b.id)
    if (!devices.length || !pc) return []
    const state = scene === 'never' ? 'none' : scene === 'pc-silent' ? 'silent' : 'reporting'
    return [
      {
        system: code,
        from: iso(end - LENGTH[period]),
        to: iso(end),
        measuring_since: scene === 'never' ? null : iso(end - 40 * DAY),
        computer: {
          id: pc.id,
          name: things.get(pc.id)!.name,
          state,
          since: state === 'silent' ? iso(end - 26 * MIN) : null,
        },
        devices,
        cdps: devices
          .filter((d) => d.cdp)
          .map((d) => ({ id: d.id, code: d.cdp!, simola: scene === 'way-down' ? 'lost' : 'data' })),
      },
    ]
  })
  return { as_of: iso(now), period, systems }
}

/** What they add to a system's problems, for signed-in users (FR-NET-007). */
export function awosProblems(system: string, now: number): Problem[] {
  const net = awosNetworks('24h', now).systems.find((s) => s.system === system)
  if (!net?.computer) return []
  const pc = net.computer.name
  const item = (c: string, severity: Problem['severity'], params: Problem['params']): Problem => ({
    code: c,
    severity,
    link: `/systems/${system}/topology#awos-net`,
    params,
  })
  const scene = shown()
  if (scene === 'pc-silent') return [item('awos_pc_silent', 'minor', { since: net.computer.since, pc })]
  if (scene === 'all-silent') return [item('awos_all_silent', 'major', { since: net.devices[0]!.since, pc })]
  if (scene === 'way-down')
    return [item('cdp_unreachable', 'major', { cdp: net.cdps[0]?.code ?? 'CDP1', inside: 'answers', pc })]
  return net.devices
    .filter((d) => d.state === 'self' && d.alert)
    .map((d) => {
      const names = net.devices.filter((x) => x.cut_by === d.id).map((x) => x.name)
      const code = d.cdp ? 'awos_cdp_silent' : names.length ? 'awos_cut_off' : 'awos_device_silent'
      return item(code, 'major', {
        since: d.since,
        device: d.name,
        pc,
        ...(names.length && !d.cdp && { names: names.join(', ') }),
      })
    })
}
