// Sample topologies (FR-REG-010) for dev:sample and CI. The names are made up, like the sample equipment's: the
// station's own drawing is in its database, not here. The first system has a saved drawing; the others have none yet.
// The browser's store `simola-sample-topology` can hold drawings to show instead ({system: Saved}).
import type {
  TopoArea,
  TopoCheck,
  TopoEquipment,
  TopoIcon,
  TopoKind,
  TopoLine,
  TopoLink,
  TopoNode,
  TopologyDraft,
  Topology,
  TopoWaiting,
  Equipment,
  Role,
  SystemInfo,
} from '@/api/types'
import { addressesOf, looksLikeAddress, onTailscale } from '@/utils/topology'
import { SYSTEM } from './data'
import * as digi from './digi'
import * as equipment from './equipment'
import * as widb from './widb'

type Stored = Omit<TopologyDraft, 'version'> & { version: number; saved_at: string; saved_by: string }
const KEY = 'simola.mock.topology'
const SHOW = 'simola-sample-topology'
const SYSTEMS: SystemInfo[] = [SYSTEM, widb.SYSTEM, digi.SYSTEM]
const FIXED: Partial<Record<TopoKind, string>> = { aftn: 'AFTN', intranet: 'Intranet BMKG' }

const at = (
  id: string,
  kind: TopoKind,
  what: string | number | null,
  icon: TopoIcon,
  x: number,
  y: number,
  name: string | null = null,
  address: string | null = null,
  check: TopoCheck | null = null,
): Stored['nodes'][number] => ({
  id,
  kind,
  equipment: typeof what === 'number' ? what : null,
  site: typeof what === 'string' ? what : null,
  name,
  icon,
  x,
  y,
  address,
  check,
})
const box = (id: string, label: string, x: number, y: number, w: number, h: number): TopoArea => ({
  id,
  kind: 'area',
  label,
  left: null,
  right: null,
  x,
  y,
  w,
  h,
})
const line = (id: string, a: string, b: string, type: TopoLine = 'cable'): TopoLink => ({ id, a, b, type })

const seed = (): Record<string, Stored> => ({
  [SYSTEM.code]: {
    version: 3,
    saved_at: '2026-10-02T03:15:00Z',
    saved_by: 'andi',
    areas: [
      { ...box('a1', '', 40, 20, 1080, 80), kind: 'runway', label: null, left: '22', right: '04' },
      box('a2', 'Server & Client', 40, 420, 700, 260),
      box('a3', 'Tower', 800, 420, 320, 260),
    ],
    nodes: [
      at('n1', 'site', '22', 'site', 180, 180),
      at('n2', 'site', 'middle', 'site', 580, 180),
      at('n3', 'site', '04', 'site', 980, 180),
      at('n4', 'free', null, 'radio', 180, 300, 'Radio A'),
      at('n5', 'equipment', 5, 'ap', 580, 300, null, '192.0.2.21', 'alert'),
      at('n6', 'free', null, 'radio', 980, 300, 'Radio B'),
      at('n7', 'free', null, 'radio', 180, 480, 'Radio main'),
      at('n8', 'free', null, 'hub', 390, 600, 'Hub', null),
      at('n9', 'equipment', 1, 'server', 160, 600, null, '192.0.2.10, 198.51.100.10', 'alert'),
      at('n10', 'equipment', 3, 'pc', 620, 600, null, '192.0.2.31', 'from'),
      at('n11', 'equipment', 5, 'ap', 580, 480, null, '192.0.2.22', 'alert'),
      at('n12', 'aftn', null, 'aftn', 960, 480),
      at('n13', 'intranet', null, 'server', 960, 600),
      at('n14', 'equipment', 8, 'camera', 790, 300, null, '192.0.2.40', 'alert'),
      at('n15', 'equipment', 9, 'pc', 390, 480, null, '192.0.2.32', 'quiet'),
    ],
    links: [
      line('l1', 'n1', 'n4'),
      line('l2', 'n2', 'n5'),
      line('l3', 'n3', 'n6'),
      line('l4', 'n4', 'n7', 'radio'),
      line('l5', 'n6', 'n7', 'radio'),
      line('l6', 'n5', 'n11', 'wireless'),
      line('l7', 'n7', 'n8'),
      line('l8', 'n11', 'n8'),
      line('l9', 'n8', 'n9'),
      line('l10', 'n8', 'n10'),
      line('l11', 'n10', 'n13', 'cloud'),
      line('l12', 'n13', 'n12'),
      line('l13', 'n5', 'n14'),
      line('l14', 'n15', 'n8'),
    ],
  },
})

let state: Record<string, Stored> | null = null
function current(): Record<string, Stored> {
  if (state) return state
  try {
    const mine = globalThis.sessionStorage?.getItem(KEY)
    const shown = globalThis.localStorage?.getItem(SHOW)
    state = mine ? JSON.parse(mine) : { ...seed(), ...(shown ? JSON.parse(shown) : {}) }
  } catch {
    /* start fresh */
  }
  return (state ??= seed())
}
function store() {
  try {
    globalThis.sessionStorage?.setItem(KEY, JSON.stringify(current()))
  } catch {
    /* ignore */
  }
}
/** What is ticked to be checked, and the computer that checks (simola.topology.take_checks). */
export const ticked = (system: string) => {
  const out = new Map<number, { id: number; icon: TopoIcon; check: TopoCheck }>()
  for (const n of current()[system]?.nodes ?? [])
    if (n.equipment !== null && n.check)
      out.set(n.equipment, { id: n.equipment, icon: n.icon, check: n.check })
  return [...out.values()]
}
export const has = (system: string) => !!current()[system]?.nodes.length

const thing = (e: Equipment & { id: number }): TopoEquipment => ({
  id: e.id,
  code: e.code,
  name: e.name,
  place: e.place,
  place_name: e.place_name,
  cdp: e.cdp,
  in_service: e.in_service,
  parts: e.parts.length,
})
function guess(e: TopoEquipment): TopoIcon {
  const said = `${e.name} ${e.code}`.toLowerCase()
  if (/ups/.test(said)) return 'ups'
  if (/solar/.test(said)) return 'solar'
  if (/vpn|starlink|internet/.test(said)) return 'cloud'
  if (/link/.test(said)) return 'ap'
  if (/radio/.test(said)) return 'radio'
  if (/server|cdp/.test(said)) return 'server'
  return /\bpc\b|computer/.test(said) ? 'pc' : 'box'
}

/** GET /systems/{code}/topology for one role (simola.topology.view). */
export function view(code: string, role: Role | null, now: number): Topology | null {
  const system = SYSTEMS.find((s) => s.code === code)
  if (!system) return null
  const items = equipment.numbered(code, now).map(thing)
  const saved = current()[code]
  const byId = new Map(items.map((e) => [e.id, e]))
  const drawing = saved ?? { areas: [], nodes: [], links: [] }
  const own = (n: Stored['nodes'][number]): string | null =>
    n.kind === 'equipment'
      ? (byId.get(n.equipment ?? 0)?.name ?? null)
      : n.kind === 'site'
        ? (system.sites.find((s) => s.slug === n.site)?.name.en ?? null)
        : (FIXED[n.kind] ?? null)
  const there = drawing.nodes.filter((n) => n.kind !== 'equipment' || byId.has(n.equipment ?? 0))
  const known = new Set(there.map((n) => n.id))
  const nodes: TopoNode[] = there.map((n) => ({
    id: n.id,
    name: n.name ?? own(n) ?? '',
    icon: n.icon,
    x: n.x,
    y: n.y,
    ...(role && {
      kind: n.kind,
      own_name: own(n),
      site: n.site,
      equipment: n.equipment === null ? null : byId.get(n.equipment)!,
      check: n.check ?? null,
    }),
    ...(role === 'admin' && { address: n.address }),
  }))
  const out: Topology = {
    system: code,
    saved: !!saved,
    areas: drawing.areas,
    nodes,
    links: drawing.links.filter((l) => known.has(l.a) && known.has(l.b)),
  }
  if (!role) return out
  const placed = (kind: TopoKind, what: string | number | null) =>
    there.some((n) => n.kind === kind && (n.equipment ?? n.site) === what)
  const fixed = (['aftn', 'intranet'] as const).filter((k) => code === SYSTEM.code && !placed(k, null))
  const tray: TopoWaiting[] = [
    ...items
      .filter((e) => e.in_service && !placed('equipment', e.id))
      .map((e) => ({ kind: 'equipment' as const, name: e.name, icon: guess(e), site: null, equipment: e })),
    ...system.sites
      .filter((s) => !placed('site', s.slug))
      .map((s) => ({
        kind: 'site' as const,
        name: s.name.en,
        icon: 'site' as const,
        site: s.slug,
        equipment: null,
      })),
    ...fixed.map((kind) => ({
      kind,
      name: FIXED[kind]!,
      icon: kind === 'aftn' ? ('aftn' as const) : ('server' as const),
      site: null,
      equipment: null,
    })),
  ]
  return {
    ...out,
    saved_at: saved?.saved_at ?? null,
    tray,
    ...(role === 'admin' && { version: saved?.version ?? 0, saved_by: saved?.saved_by ?? null }),
  }
}

/** PUT /admin/topology: the Admin's view of what was saved, or why it was refused. */
export function save(code: string, d: TopologyDraft, by: string, now: number): string | Topology {
  if (!SYSTEMS.some((s) => s.code === code)) return 'system_not_found'
  if ((current()[code]?.version ?? 0) !== d.version) return 'topology_changed'
  const names = [...d.nodes.map((n) => n.name), ...d.areas.map((a) => a.label)]
  if (names.some((n) => n && looksLikeAddress(n))) return 'name_is_address'
  if (d.nodes.some((n) => n.kind === 'free' && !n.name?.trim())) return 'name_required'
  const checks = d.nodes.filter((n) => n.kind === 'equipment' && n.check)
  const from = new Set(checks.filter((n) => n.check === 'from').map((n) => n.equipment))
  if (from.size > 1) return 'check_one_from'
  if (checks.some((n) => n.check !== 'from' && !addressesOf(n.address).length)) return 'check_needs_address'
  if (checks.some((n) => n.check !== 'from' && !onTailscale(n.address)) && !from.size)
    return 'check_needs_from'
  // a piece of equipment has one name: a new one goes to its record, and the drawing keeps none
  const renamed = new Map<number, string>()
  for (const n of d.nodes)
    if (n.kind === 'equipment' && n.equipment !== null && n.name) {
      if ((renamed.get(n.equipment) ?? n.name) !== n.name) return 'two_names'
      renamed.set(n.equipment, n.name)
    }
  for (const [id, name] of renamed) equipment.rename(id, name)
  d = { ...d, nodes: d.nodes.map((n) => (n.kind === 'equipment' ? { ...n, name: null } : n)) }
  current()[code] = { ...d, version: d.version + 1, saved_at: new Date(now).toISOString(), saved_by: by }
  store()
  return view(code, 'admin', now)!
}
/** Another Admin saves the same drawing meanwhile (for the browser tests). */
export function saveElsewhere(code: string, now: number): void {
  const mine = current()[code]
  if (!mine) return
  Object.assign(mine, { version: mine.version + 1, saved_by: 'budi', saved_at: new Date(now).toISOString() })
  store()
}
