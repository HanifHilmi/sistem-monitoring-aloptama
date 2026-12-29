// Sample supporting equipment (FR-REG-008) for dev:sample and CI. The station's own list is not public, so nothing here
// is real: names, codes, models and numbers are made up.
import type { ComponentRecord, Equipment, EquipmentDraft, Part, PartDraft } from '@/api/types'
import { SERVER_PLACE } from '@/api/types'
import { SYSTEM } from './data'
import * as digi from './digi'
import * as rec from './records'
import * as widb from './widb'

type Stored = Omit<Equipment, 'place_name' | 'in_service' | 'parts'> & { id: number; system: string }
const KEY = 'simola.mock.equipment.v1'
const SYSTEMS = [SYSTEM, widb.SYSTEM, digi.SYSTEM]

const item = (id: number, code: string, name: string, more: Partial<Stored> = {}): Stored => ({
  id,
  system: SYSTEM.code,
  code,
  name,
  place: SERVER_PLACE,
  cdp: null,
  in_service_from: null,
  in_service_to: null,
  notes: null,
  ...more,
})
const seed = (): Stored[] => [
  item(1, 'SERVER-1', 'Server 1', { cdp: 'CDP1' }),
  item(2, 'UPS', 'UPS', { notes: 'Rack 2, behind the server.' }),
  item(3, 'PC-1', 'Computer 1'),
  item(4, 'PC-OLD', 'Computer 2', { in_service_to: '2026-03-01T00:00:00Z' }),
  item(5, 'RADIO', 'Radio link', { place: 'middle' }),
  item(6, 'SERVER-1', 'Server 1', { system: widb.SYSTEM.code, cdp: 'CDP1' }),
  item(7, 'SOLAR', 'Solar power', { system: widb.SYSTEM.code, place: widb.SYSTEM.sites[0]!.slug }),
]

let state: Stored[] | null = null
function current(): Stored[] {
  if (state) return state
  try {
    const s = globalThis.sessionStorage?.getItem(KEY)
    if (s) return (state = JSON.parse(s) as Stored[])
  } catch {
    /* start fresh */
  }
  return (state = seed())
}
function save() {
  try {
    globalThis.sessionStorage?.setItem(KEY, JSON.stringify(current()))
  } catch {
    /* ignore */
  }
}

function view(e: Stored, removed: boolean, now: number): Equipment {
  const { id, system, ...rest } = e
  const today = Math.floor(now / 86_400_000) * 86_400_000
  const site = SYSTEMS.find((s) => s.code === system)?.sites.find((s) => s.slug === e.place)
  return {
    ...rest,
    place_name: site?.name.en ?? 'Server & Client',
    in_service:
      !(e.in_service_from && Date.parse(e.in_service_from) >= today + 86_400_000) &&
      !(e.in_service_to && Date.parse(e.in_service_to) <= today),
    parts: rec.equipmentPartsOf(id, removed),
  }
}
const find = (system: string, code: string) =>
  current().find((e) => e.system === system && e.code === code) ?? null

export const list = (system: string, now: number): Equipment[] =>
  current()
    .filter((e) => e.system === system)
    .map((e) => view(e, false, now))
export function one(system: string, code: string, now: number): Equipment | null {
  const e = find(system, code)
  return e && view(e, true, now)
}

/** Refusal code, or null (simola.equipment.check_fields). */
function check(system: string, d: EquipmentDraft, cdp: string | null): string | null {
  const sites = SYSTEMS.find((s) => s.code === system)?.sites ?? []
  if (!d.name?.trim()) return 'name_required'
  if (d.place !== SERVER_PLACE && !sites.some((s) => s.slug === d.place)) return 'place_required'
  if (d.in_service_from && d.in_service_to && d.in_service_from >= d.in_service_to) return 'invalid_period'
  if (cdp && d.in_service_to) return 'equipment_is_read'
  return null
}
const fields = (d: EquipmentDraft): EquipmentDraft => ({
  name: d.name.trim().replace(/\s+/g, ' '),
  place: d.place,
  in_service_from: d.in_service_from,
  in_service_to: d.in_service_to,
  notes: d.notes?.trim() || null,
})

export function add(system: string, d: EquipmentDraft & { code: string }, now: number): string | Equipment {
  if (!d.code) return 'code_required'
  if (d.code.length > 20 || !/^[A-Z0-9]+(-[A-Z0-9]+)*$/.test(d.code)) return 'invalid_code'
  if (SYSTEMS.some((s) => s.sites.some((x) => x.components.some((c) => c.type === d.code))))
    return 'code_is_a_sensor'
  const refused = check(system, d, null)
  if (refused) return refused
  if (find(system, d.code)) return 'code_taken'
  const id = Math.max(...current().map((e) => e.id)) + 1
  const added = item(id, d.code, d.name, { system, ...fields(d) })
  current().push(added)
  save()
  return view(added, true, now)
}
export function update(system: string, code: string, d: EquipmentDraft, now: number): string | Equipment {
  const e = find(system, code)
  if (!e) return 'equipment_not_found'
  const refused = check(system, d, e.cdp)
  if (refused) return refused
  Object.assign(e, fields(d))
  save()
  return view(e, true, now)
}
export function addPart(system: string, code: string, d: PartDraft, by: string, now: number): string | Part {
  const e = find(system, code)
  if (!e) return 'equipment_not_found'
  return rec.checkPart(d, now) ?? rec.publicPartOf(rec.addPart({ equipment_id: e.id }, d, by, now), true)
}

/** One sensor's page; only the first system's sensors have sample records. */
export function componentRecord(
  rows: ComponentRecord['component'][],
  system: string,
  slug: string,
  type: string,
): ComponentRecord | null {
  const component = system === SYSTEM.code && rows.find((c) => c.site === slug && c.type === type)
  if (!component) return null
  return { component, parts: rec.parts(slug, type, true, true), calibrations: rec.calibrations(slug, type) }
}
