// The AWOS's own network, seen from inside it (FR-NET-006): how its devices are grouped, marked and explained.
import type { AwosDevice, AwosNet, AwosRun } from '@/api/types'

export interface AwosGroup {
  /** the device that receives the last radio link on the way; null: cable all the way */
  radio: AwosDevice | null
  devices: AwosDevice[]
}
/** The devices by the radio link they are reached through, in the order of the answer: the nearest first. */
export function groupsOf(net: AwosNet): AwosGroup[] {
  const groups = new Map<number | null, AwosDevice[]>()
  for (const d of net.devices) groups.set(d.group, [...(groups.get(d.group) ?? []), d])
  return [...groups].map(([id, devices]) => ({
    radio: net.devices.find((d) => d.id === id) ?? null,
    devices,
  }))
}

/** The devices that went silent along with this one. */
export const takenAlong = (net: AwosNet, d: AwosDevice) => net.devices.filter((x) => x.cut_by === d.id)

/** What needs an explanation: devices that don't answer and aren't just switched off, or that take others along. */
export const faults = (net: AwosNet) =>
  net.devices.filter((d) => d.state === 'self' && (d.alert || takenAlong(net, d).length > 0))

/** Computers that somebody may have switched off. */
export const switchedOff = (net: AwosNet) =>
  net.devices.filter((d) => d.state === 'self' && !d.alert && !takenAlong(net, d).length)

/** Nothing answers at all: the computer that checks lost its own connection. Since when, or null. */
export function allSilentSince(net: AwosNet): string | null {
  const all = net.devices.filter((d) => d.state === 'all' && d.since)
  return all.length
    ? all
        .map((d) => d.since!)
        .sort()
        .at(-1)!
    : null
}

/** Where the fault may lie, by the piece of the way just before the device. */
export function whereText(d: AwosDevice): 'radio' | 'cable' | 'own' {
  if (!d.before.length) return 'own'
  return d.over === 'wireless' ? 'radio' : 'cable'
}
/** The last checked device on the way that does answer. */
export const lastAnswering = (net: AwosNet, d: AwosDevice) =>
  [...d.before]
    .reverse()
    .map((id) => net.devices.find((x) => x.id === id))
    .find((x) => x?.state === 'up') ?? null

/** How a stretch of a device's strip is drawn. */
export const markClass = (d: AwosDevice, kind: AwosRun['kind']) =>
  kind === 'off' ? 'off' : kind !== 'self' ? 'behind' : d.alert ? 'down' : 'quiet'

export type Mark = 'up' | 'down' | 'quiet' | 'behind' | 'off'
export const markOf = (d: AwosDevice): Mark =>
  d.state === 'up'
    ? 'up'
    : d.state === 'self'
      ? d.alert
        ? 'down'
        : 'quiet'
      : d.state === 'before' || d.state === 'all'
        ? 'behind'
        : 'off'

/** Milliseconds as whole ones, at least 1. */
export const whole = (v: number) => Math.max(1, Math.round(v))

/** How a CDP is doing, seen from both sides (FR-NET-007): what to say about it, or null when there's nothing to say. */
export function bothSides(
  simola: AwosNet['cdps'][number]['simola'],
  inside: AwosDevice['state'],
): 'way' | 'nobody' | 'inside' | null {
  if (simola === 'lost')
    return inside === 'up' ? 'way' : inside === 'self' || inside === 'before' ? 'nobody' : null
  return (simola === 'data' || simola === 'answers') && inside === 'self' ? 'inside' : null
}
