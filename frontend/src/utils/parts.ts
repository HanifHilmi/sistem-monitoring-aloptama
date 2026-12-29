// Sensor parts (R3.7). A sensor (component) is what counts for availability; its parts are the physical units on the
// mast, each with its own part and serial number. The lists below are what a sensor of each type usually has: the
// screens offer the ones not recorded yet. They are names, so they read the same in both languages.
import type { Equipment, Part } from '@/api/types'

const USUAL: Record<string, string[]> = {
  DCP: ['Data logger', 'Power supply'],
  ATRH: ['Thermohygrometer', 'MARS'],
  BARO: ['Barometer', 'Quadplate'],
  ANEM: ['Wind sensor'],
  RVR: ['Transmitter 1', 'Transmitter 2', 'Receiver 1', 'Receiver 2', 'Logger'],
  CEL: ['Ceilometer', 'Blower'],
  PWX: ['Present weather sensor'],
  RAIN: ['Rain gauge'],
  SOLR: ['Pyranometer'],
  LIGH: ['Lightning detector'],
  LOGGER: ['Data logger'],
  EVLEVEL: ['Water level sensor'],
  EVTEMP: ['Water thermometer'],
  EVWIND: ['Wind sensor'],
}

/** The part that is the sensor itself, as the server names it (records.py MAIN_PART): a calibration that names no part
 * was done on it (D:SWAP). */
export const mainPart = (type: string): string | undefined =>
  type === 'RVR' ? 'Visibility sensor' : USUAL[type]?.[0]
export const samePart = (a: string, b: string) => nameKey(a) === nameKey(b)
const nameKey = (s: string) => s.trim().replace(/\s+/g, ' ').toLowerCase()

/** The parts a sensor of this type usually has. An RVR that reports ambient light (ALS) also has the ALS unit. */
export function usualParts(type: string, fields: readonly string[] = []): string[] {
  const list = [...(USUAL[type] ?? [])]
  if (type === 'RVR' && fields.includes('ALS')) list.push('ALS')
  return list
}

/** Part names offered for supporting equipment (FR-REG-008), by what its code or name says it is. Any other can be
 * typed. */
export function equipmentParts({ code, name }: Pick<Equipment, 'code' | 'name'>): string[] {
  const says = `${code} ${name}`
  if (/solar/i.test(says)) return ['Solar panel', 'Battery', 'Charge controller']
  if (/\bPC\b/i.test(says)) return ['Main unit', 'Monitor']
  if (/\bUPS\b/i.test(says)) return ['Main unit', 'Battery']
  if (/radio|link|wave/i.test(says)) return ['Main unit', 'Radio', 'Antenna']
  return ['Main unit']
}

/** A code for new equipment from its name: "PC Client 2" → "PC-CLIENT-2", whole words up to 20 characters. */
export function suggestCode(name: string): string {
  const words = name
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toUpperCase()
    .split(/[^A-Z0-9]+/)
    .filter(Boolean)
  let code = ''
  for (const w of words) {
    const next = code ? `${code}-${w}` : w.slice(0, 20)
    if (next.length > 20) break
    code = next
  }
  return code
}

/** One line of the replacement timeline: the parts that were in the same place one after another. */
export interface PartLane {
  role: string
  bars: { part: Part; from: string | null; to: string | null }[]
}

/** The timeline of a sensor's or a piece of equipment's parts, in the usual order. A replacement without an installation
 * date counts from the day the part before it came out, as on the server (records.parts_on). */
export function partLanes(parts: readonly Part[], expected: readonly string[]): PartLane[] {
  const byId = new Map(parts.map((p) => [p.id, p]))
  const bars = parts
    .map((part) => ({
      part,
      from: part.installed_on ?? byId.get(part.replaces ?? -1)?.removed_on ?? null,
      to: part.removed_on,
    }))
    .sort((a, b) => (a.from ?? '').localeCompare(b.from ?? '') || a.part.id - b.part.id)
  const lanes: PartLane[] = []
  for (const bar of bars) {
    const last = (l: PartLane) => l.bars[l.bars.length - 1]!
    const free = (l: PartLane) => last(l).to !== null && (bar.from ?? '') >= last(l).to!
    const lane =
      lanes.find((l) => last(l).part.id === bar.part.replaces) ??
      lanes.find((l) => samePart(l.role, bar.part.role) && free(l))
    if (lane) {
      lane.bars.push(bar)
      lane.role = bar.part.role // the name the part has now
    } else lanes.push({ role: bar.part.role, bars: [bar] })
  }
  return sortParts(lanes, expected)
}

/** Usual parts with no installed part of that name yet (names compared without case or extra spaces). */
export function missingParts(
  expected: readonly string[],
  installed: readonly Pick<Part, 'role'>[],
): string[] {
  const have = new Set(installed.map((p) => nameKey(p.role)))
  return expected.filter((r) => !have.has(nameKey(r)))
}

/** "Vaisala HMP155", or '' when neither is known. */
export const partModel = (p: Pick<Part, 'manufacturer' | 'model'>) =>
  [p.manufacturer, p.model].filter(Boolean).join(' ')

/** "Battery (S/N B-11850)", to tell one unit from the other. */
export const partName = (p: Pick<Part, 'role' | 'serial_number'>) =>
  p.serial_number ? `${p.role} (S/N ${p.serial_number})` : p.role

/** One line for lists: the first part's model, and how many parts the sensor has. */
export function partsSummary(parts: readonly Part[]): { model: string; more: number; serial: string | null } {
  const first = parts[0]
  return {
    model: first ? partModel(first) : '',
    more: Math.max(0, parts.length - 1),
    serial: first?.serial_number ?? null,
  }
}

/** Installed parts in the usual order, then the others by name. */
export function sortParts<T extends Pick<Part, 'role'>>(
  parts: readonly T[],
  expected: readonly string[],
): T[] {
  const rank = (p: T) => {
    const i = expected.findIndex((r) => r.toLowerCase() === p.role.trim().toLowerCase())
    return i === -1 ? expected.length : i
  }
  return [...parts].sort((a, b) => rank(a) - rank(b) || a.role.localeCompare(b.role))
}
