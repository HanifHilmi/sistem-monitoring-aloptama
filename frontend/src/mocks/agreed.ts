// Sample agreed rules (FR-DQ-010): the sample's proposed rules, and a newer limit for one that is on already. The
// count finds a few suspects on fixed days; turning the rules on puts the same ones in the review queue.
import type { AgreedCount, AgreedRule, AgreedRules, Evidence, RuleParams, RuleType } from '@/api/types'
import { enqueueJob, jobRow, runningJob } from './admin'
import { SYSTEM } from './data'
import { dqState, MANDATORY, saveDq, type StoredRule } from './dqStore'

const DAY = 86_400_000
const MIN = 60_000
const AGREED_ON = '2026-12-22'
const KEY = 'simola.mock.agreed'
const iso = (ms: number) => new Date(ms).toISOString()
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })
const problem = (status: number, code: string) => json({ code, title: code, status }, status)

const latest = (r: StoredRule) => r.versions[r.versions.length - 1]!
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)

/** Rules that are on already with an older limit. */
const NEW_LIMITS: { type: string; field: string; t: RuleType; params: RuleParams }[] = [
  { type: 'BARO', field: 'QNH', t: 'range', params: { min: 1000, max: 1020 } },
]
/** What the count finds: days after the start of the history, minutes and the value. */
const FOUND: { type: string; field: string; t: RuleType; days: number[]; minutes: number; ev: Evidence }[] = [
  { type: 'ATRH', field: 'DEWP', t: 'range', days: [31, 31, 118, 240], minutes: 6, ev: { value: 9.4 } },
  { type: 'BARO', field: 'QNH', t: 'range', days: [74, 75], minutes: 14, ev: { value: 998.6 } },
  { type: 'SOLR', field: 'SOL', t: 'stuck', days: [203], minutes: 130, ev: { value: 412 } },
]
const hitsOf = (r: { component_type: string; field: string; type: RuleType }) =>
  FOUND.find((f) => f.type === r.component_type && f.field === r.field && f.t === r.type)

function agreedParams(r: StoredRule): RuleParams | null {
  if (r.site) return null
  const newer = NEW_LIMITS.find((n) => n.type === r.component_type && n.field === r.field && n.t === r.type)
  // The list holds what each rule was proposed with.
  return newer?.params ?? (r.versions[0]!.created_by === 'system' ? r.versions[0]!.params : null)
}
interface Reviewed {
  rule: StoredRule
  item: AgreedRule
}
function review(): Reviewed[] {
  return dqState()
    .rules.map((rule) => ({ rule, params: agreedParams(rule), v: latest(rule) }))
    .filter((x) => x.params !== null)
    .map(({ rule, params, v }) => ({
      rule,
      item: {
        component_type: rule.component_type,
        field: rule.field,
        site: null,
        type: rule.type,
        params: params!,
        action:
          v.enabled && same(v.params, params)
            ? 'none'
            : !rule.proposed && v.created_at.slice(0, 10) > AGREED_ON
              ? 'kept'
              : v.enabled
                ? 'limit'
                : 'on',
        old: same(v.params, params) ? null : v.params,
      },
    }))
}
const isWaiting = ({ item }: Reviewed) => item.action === 'on' || item.action === 'limit'
const key = () =>
  dqState()
    .rules.map((r) => `${r.id}.${latest(r).version}`)
    .join('-')

function counted(from: number): AgreedCount['sensors'] {
  const waiting = review().filter(isWaiting)
  return [...new Set(waiting.map((r) => r.item.component_type))].map((type) => {
    const rules = waiting.filter((r) => r.item.component_type === type)
    const days = new Map<string, number>()
    let minutes = 0
    for (const r of rules)
      for (const d of hitsOf(r.item)?.days ?? []) {
        const at = iso(from + d * DAY).slice(0, 10)
        days.set(at, (days.get(at) ?? 0) + 1)
        if (MANDATORY[type]?.includes(r.item.field)) minutes += hitsOf(r.item)!.minutes
      }
    return {
      component_type: type,
      rules: rules.map((r) => ({
        field: r.item.field,
        type: r.item.type,
        site: null,
        suspects: hitsOf(r.item)?.days.length ?? 0,
        withdrawn: dqState().detections.filter((d) => d.rule_id === r.rule.id && d.status === 'suspect')
          .length,
      })),
      days: [...days].sort(([a], [b]) => a.localeCompare(b)),
      minutes,
    }
  })
}

interface Asked {
  job: number
  key: string
  run?: number
}
const asked = (): Asked | null => JSON.parse(sessionStorage.getItem(KEY) ?? 'null') as Asked | null
const remember = (a: Asked) => sessionStorage.setItem(KEY, JSON.stringify(a))

function view(now: number): AgreedRules {
  const from = Date.parse(SYSTEM.coverage_start)
  const last = asked()
  const count = last && last.key === key() ? jobRow(last.job, now) : null
  const span = { from: iso(from).slice(0, 10), to: iso(now).slice(0, 10) }
  return {
    system: SYSTEM.code,
    agreed_on: AGREED_ON,
    ...span,
    key: key(),
    rules: review().map((r) => r.item),
    count,
    result: count?.status === 'done' ? { ...span, sensors: counted(from) } : null,
    run: last?.run ? runningJob(last.run, now) : null,
  }
}

export function agreedRoute(
  path: string,
  method: string,
  q: URLSearchParams,
  b: Record<string, unknown>,
  user: string,
  now: number,
): Response | null {
  if (!path.startsWith('/admin/rules/agreed')) return null
  const system = method === 'GET' ? q.get('system') : b.system
  if (system !== SYSTEM.code) return method === 'GET' ? json(null) : problem(409, 'nothing_waiting')
  const from = Date.parse(SYSTEM.coverage_start)
  const days = [iso(from).slice(0, 10), iso(now).slice(0, 10)] as const
  const waiting = review().filter(isWaiting)
  if (path === '/admin/rules/agreed' && method === 'GET') return json(view(now))
  if (!waiting.length) return problem(409, 'nothing_waiting')
  if (path === '/admin/rules/agreed/count' && method === 'POST') {
    const count = view(now).count
    if (!count || !['queued', 'running', 'done'].includes(count.status))
      remember({ job: enqueueJob('count_rules', ...days, user, now).id, key: key() })
    return json(view(now), 201)
  }
  if (path === '/admin/rules/agreed/turn-on' && method === 'POST') {
    if (b.key !== key()) return problem(409, 'rules_changed')
    const types = Array.isArray(b.component_types) ? (b.component_types as string[]) : []
    const chosen = waiting.filter((r) => types.includes(r.item.component_type))
    if (!chosen.length) return problem(409, 'nothing_waiting')
    const st = dqState()
    const before = st.detections.length
    for (const { rule, item } of chosen) {
      const v = latest(rule)
      rule.versions.push({
        version: v.version + 1,
        params: item.params,
        enabled: true,
        site: null,
        created_by: user,
        created_at: iso(now),
      })
      rule.proposed = false
      st.detections = st.detections.filter((d) => !(d.rule_id === rule.id && d.status === 'suspect'))
    }
    const withdrawn = before - st.detections.length
    for (const { rule, item } of chosen) {
      const hits = hitsOf(rule)
      hits?.days.forEach((d, i) => {
        const start = from + d * DAY + (6 + 3 * i) * 60 * MIN
        st.detections.push({
          id: Math.max(0, ...st.detections.map((x) => x.id)) + 1,
          site: SYSTEM.sites[0]!.slug,
          component: rule.component_type,
          field: rule.field,
          rule_id: rule.id,
          rule_version: latest(rule).version,
          type: rule.type,
          params: item.params,
          start: iso(start),
          end: iso(start + hits.minutes * MIN),
          status: 'suspect',
          mandatory: !!MANDATORY[rule.component_type]?.includes(rule.field),
          evidence: hits.ev,
          decided_by: null,
          decided_at: null,
          note: null,
        })
      })
    }
    saveDq()
    const ids = chosen.map((r) => r.rule.id)
    const job = enqueueJob('detect', ...days, user, now, { rule_ids: ids })
    remember({ job: 0, key: '', run: job.id })
    return json({ rules: ids.length, withdrawn, job })
  }
  return null
}
