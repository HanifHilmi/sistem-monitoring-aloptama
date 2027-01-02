// Fetch interceptor for sample-data mode (VITE_MOCK=1). Only bundled when that flag is set at build time.
import type { MatrixBucket } from '@/api/types'
import { accountsRoute, currentUser, signedIn } from './accounts'
import { adminRoute, assets, calibrationProblems, componentRows, recalculating, trace } from './admin'
import * as alarms from './alarms'
import * as quality from './quality'
import * as reports from './reports'
import * as data from './data'
import { exportFile, reportFile } from './exports'
import { dqRoute, isAdmin, pendingSuspects, pendingSuspectsIn, publicDetections } from './dq'
import { driftProblems, siteDrift } from './drift'
import * as equipment from './equipment'
import { flagsRoute, publicFlags } from './flags'
import { awosNetworks, awosProblems } from './awosnet'
import { network, networkProblems } from './network'
import { picture, pictures } from './pictures'
import * as topology from './topology'
import { wallProblems } from './wall'
import * as widb from './widb'
import * as digi from './digi'

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })
}

const SEVERITY_RANK: Record<string, number> = { critical: 0, major: 1, minor: 2, info: 3 }
const bySeverity = <T extends { severity: string }>(list: T[]): T[] =>
  [...list].sort((a, b) => (SEVERITY_RANK[a.severity] ?? 9) - (SEVERITY_RANK[b.severity] ?? 9))

/** WIDB, AWOS CAT.I Tambelan (docs/design/tambelan.md): its real minutes and reports, no AFTN. */
function widbRoute(rest: string, q: URLSearchParams, from: number, to: number, now: number): Response {
  const signInFirst = () => json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
  if (rest === '') return json(widb.SYSTEM)
  if (rest === '/kpis') return json(widb.kpis(from, to, now))
  if (rest === '/matrix') return json(widb.matrix(from, to, (q.get('bucket') ?? 'day') as MatrixBucket, now))
  if (rest === '/minutes') return json(widb.minutes(q.get('day') ?? '', q.get('scope') ?? 'sla', now))
  if (rest === '/outages') {
    if (to - from > data.MAX_OUTAGE_SPAN)
      return json({ code: 'period_too_long', title: 'period longer than 93 days', status: 422 }, 422)
    return json(widb.outages(from, to, q.get('scope') ?? 'sla', now, Number(q.get('limit') ?? 100)))
  }
  if (rest === '/status') return json(widb.status(now))
  if (rest === '/problems')
    return json({ generated_at: new Date(now).toISOString(), problems: widb.problems(now, signedIn()) })
  if (rest.startsWith('/reports') && !signedIn()) return signInFirst()
  if (rest === '/reports/latest') return json(widb.latestReports(now))
  if (rest === '/reports/search') return json(widb.reportSearch(now, q))
  if (rest === '/reports')
    return json(widb.reportDay(now, q.get('day') ?? '', (q.get('type') ?? 'metar') as never))
  if (rest === '/flags' || rest === '/detections') return json([])
  if (rest === '/assets') return json(widb.assets())
  if (rest === '/alarms/active') return signedIn() ? json(widb.noAlarms()) : signInFirst()
  if (rest === '/alarms') return signedIn() ? json(widb.noAlarmHistory()) : signInFirst()
  if (rest === '/trace') return signedIn() ? json([]) : signInFirst()
  // WIDB doesn't use AFTN (D:WIDB-T2); nothing else is drafted for it yet
  return json({ code: 'not_found', title: 'Not found', status: 404 }, 404)
}

/** AWS Digi (docs/design/aws-digi.md): its real minutes and daily values; no reports, alarms or AFTN. */
function digiRoute(rest: string, q: URLSearchParams, from: number, to: number, now: number): Response {
  const signInFirst = () => json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
  if (rest === '') return json(digi.SYSTEM)
  if (rest === '/kpis') return json(digi.kpis(from, to, now))
  if (rest === '/matrix') return json(digi.matrix(from, to, (q.get('bucket') ?? 'day') as MatrixBucket, now))
  if (rest === '/minutes') return json(digi.minutes(q.get('day') ?? '', q.get('scope') ?? 'sla', now))
  if (rest === '/outages') {
    if (to - from > data.MAX_OUTAGE_SPAN)
      return json({ code: 'period_too_long', title: 'period longer than 93 days', status: 422 }, 422)
    return json(digi.outages(from, to, q.get('scope') ?? 'sla', now, Number(q.get('limit') ?? 100)))
  }
  if (rest === '/daily') return json(digi.daily(from, to, now))
  if (rest === '/status') return json(digi.status(now))
  if (rest === '/problems')
    return json({ generated_at: new Date(now).toISOString(), problems: digi.problems(now) })
  const s = rest.match(/^\/sites\/[^/]+\/components\/([^/]+)\/series$/)
  if (s) return json(digi.series(decodeURIComponent(s[1]!), from, to, now))
  if (rest === '/reports/latest') return signedIn() ? json(digi.noReports()) : signInFirst()
  if (rest === '/flags' || rest === '/detections') return json([])
  if (rest === '/assets') return json(digi.assets())
  if (rest === '/alarms/active') return signedIn() ? json(digi.noAlarms()) : signInFirst()
  if (rest === '/alarms') return signedIn() ? json(digi.noAlarmHistory()) : signInFirst()
  if (rest === '/trace') return signedIn() ? json([]) : signInFirst()
  return json({ code: 'not_found', title: 'Not found', status: 404 }, 404)
}

/** A file reader on the health page (sample): its newest record some minutes ago. */
function fileFeed(
  cdp: string,
  dir: string,
  lagMin: number,
  now: number,
  extra: Record<string, unknown> = {},
) {
  return {
    cdp,
    available: true,
    lag_min: lagMin,
    last_record_time: new Date(now - lagMin * 60_000).toISOString(),
    parse_warnings: 0,
    path: `/mnt/${cdp.toLowerCase()}/${dir}`,
    last_error: null,
    ...extra,
  }
}

function route(url: URL, method: string, body: unknown): Response {
  const now = Date.now()
  const p = url.pathname.replace(/^\/api\/v1/, '')
  const accounts = accountsRoute(p, url, method, body)
  if (accounts) return accounts
  if (p === '/network' || p === '/network/problems' || p === '/network/awos') {
    if (!signedIn()) return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
    if (p === '/network') return json(network((url.searchParams.get('period') ?? '24h') as never, now))
    if (p === '/network/awos')
      return json(awosNetworks((url.searchParams.get('period') ?? '24h') as never, now))
    return json({ generated_at: new Date(now).toISOString(), problems: networkProblems(now) })
  }
  // Supporting equipment and one sensor's own page (FR-REG-008), for signed-in users
  const own = p.match(/^\/systems\/([^/]+)\/(?:equipment(?:\/([^/]+))?|sites\/([^/]+)\/components\/([^/]+))$/)
  if (own) {
    if (!signedIn()) return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
    const [code, item, slug, type] = own.slice(1).map((x) => (x === undefined ? x : decodeURIComponent(x)))
    if (type) {
      const found = equipment.componentRecord(componentRows(now), code!, slug!, type)
      return found
        ? json(found)
        : json({ code: 'component_not_found', title: 'no such component', status: 404 }, 404)
    }
    if (!item) return json(equipment.list(code!, now))
    const found = equipment.one(code!, item, now)
    return found
      ? json(found)
      : json({ code: 'equipment_not_found', title: 'no such equipment', status: 404 }, 404)
  }
  // The drawing of a system's topology (FR-REG-010): for everybody, each role with its own answer
  const drawn = p.match(/^\/systems\/([^/]+)\/topology$/)
  if (drawn) {
    const found = topology.view(decodeURIComponent(drawn[1]!), currentUser()?.role ?? null, now)
    return found ? json(found) : json({ code: 'system_not_found', title: 'no such system', status: 404 }, 404)
  }
  const pic = p.match(/^\/systems\/([^/]+)\/pictures(?:\/(?:days\/)?([^/]+)\.jpg)?$/)
  if (pic) {
    if (!signedIn()) return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
    const code = decodeURIComponent(pic[1]!)
    const [first, last] = [url.searchParams.get('from') ?? '', url.searchParams.get('to') ?? '']
    if (!pic[2]) return json(pictures(code, first, last, now))
    const drawn = picture(code, pic[2], now)
    if (!drawn) return json({ code: 'picture_not_found', title: 'no such picture', status: 404 }, 404)
    return new Response(drawn, { headers: { 'content-type': 'image/svg+xml' } })
  }
  if (p.startsWith('/admin/')) {
    const me = currentUser()
    if (!me) return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
    if (me.role !== 'admin') return json({ code: 'forbidden', title: 'Admins only', status: 403 }, 403)
    const flags = flagsRoute(p, url, method, body, me.username)
    if (flags) return flags
    const dq = dqRoute(p, url, method, body, me.username)
    if (dq) return dq
    const admin = adminRoute(p, url, method, body, me.username)
    if (admin) return admin
    if (p === '/admin/topology' && method === 'PUT') {
      const system = url.searchParams.get('system') ?? ''
      // the browser's store `simola-sample-topology-changed`: another Admin was faster, once
      if (localStorage.getItem('simola-sample-topology-changed')) {
        localStorage.removeItem('simola-sample-topology-changed')
        topology.saveElsewhere(system, now)
      }
      const saved = topology.save(system, body as never, me.username, now)
      if (typeof saved !== 'string') return json(saved)
      const status = saved === 'topology_changed' ? 409 : saved === 'system_not_found' ? 404 : 422
      return json({ code: saved, title: saved, status }, status)
    }
    if (p === '/admin/alarm-names' && method === 'GET') return json(alarms.names(Date.now()))
    const an = p.match(/^\/admin\/alarm-names\/([^/]+)$/)
    if (an && method === 'PUT') {
      const saved = alarms.setPlace(decodeURIComponent(an[1]!), body as never, me.username, Date.now())
      return typeof saved === 'string'
        ? json(
            { code: saved, title: saved, status: saved === 'alarm_not_found' ? 404 : 422 },
            saved === 'alarm_not_found' ? 404 : 422,
          )
        : json(saved)
    }
  }
  const q = url.searchParams
  const from = Date.parse(q.get('from') ?? '')
  const to = Date.parse(q.get('to') ?? '')
  const w = p.match(/^\/systems\/WIDB-CAT1(\/.*)?$/)
  if (w) return widbRoute(w[1] ?? '', q, from, to, now)
  const g = p.match(/^\/systems\/DIGI-AWS(\/.*)?$/)
  if (g) return digiRoute(g[1] ?? '', q, from, to, now)
  // CSV exports are for signed-in users (FR-EXP-003).
  const ex = p.match(/^\/systems\/[^/]+\/exports\/([a-z]+)\.csv$/)
  if (ex) {
    if (!signedIn()) return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
    const file = exportFile(ex[1]!, q, now)
    if (typeof file === 'string') {
      const status = file.endsWith('not_found') ? 404 : file === 'too_many_exports' ? 429 : 422
      return json({ code: file, title: file, status }, status)
    }
    return new Response(file.body, {
      headers: {
        'content-type': 'text/csv; charset=utf-8',
        'content-disposition': `attachment; filename="${file.name}"`,
      },
    })
  }
  // The monthly PDF (R3.5): signed-in users; the server draws it, sample mode answers with a placeholder.
  if (/^\/systems\/[^/]+\/exports\/monthly-report$/.test(p) && method === 'POST') {
    if (!signedIn()) return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
    const file = reportFile(body, now)
    if (typeof file === 'string') {
      const status = file === 'too_many_exports' ? 429 : 422
      return json({ code: file, title: file, status }, status)
    }
    return new Response(file.body, {
      headers: {
        'content-type': 'application/pdf',
        'content-disposition': `attachment; filename="${file.name}"`,
      },
    })
  }
  if (p === '/settings/display')
    return json({ color_thresholds: { good: 99, warning: 95 }, grace_minutes: 3 })
  if (p === '/registry')
    return json(
      [data.SYSTEM, widb.SYSTEM, digi.SYSTEM].map((s) => ({ ...s, topology: topology.has(s.code) })),
    )
  if (p === '/systems') return json([...data.systems(now), widb.summary(now), digi.summary(now)])
  if (p === `/systems/${data.SYSTEM.code}`) return json(data.SYSTEM)
  if (p.endsWith('/kpis')) return json(data.kpis(from, to, now))
  if (p.endsWith('/matrix')) {
    const m = data.matrix(from, to, (q.get('bucket') ?? 'day') as MatrixBucket, now)
    const busy = recalculating(now).filter(
      (r) => Date.parse(r.from) < to && Date.parse(r.to) + 86_400_000 > from,
    )
    return json(busy.length ? { ...m, period: { ...m.period, recalculating: busy } } : m)
  }
  if (p.endsWith('/flags')) return publicFlags(url)
  if (p.endsWith('/detections')) return publicDetections(url)
  if (p.endsWith('/assets')) return json(assets(signedIn(), now))
  // Data quality is public; the pending suspect count only for signed-in users (D7). Definitions are public.
  if (p === '/definitions') return json(quality.DEFINITIONS)
  if (p.endsWith('/data-quality')) {
    const s = quality.summary(from, to, now, signedIn() ? pendingSuspectsIn(from, to) : null)
    return typeof s === 'string' ? json({ code: s, title: s, status: 422 }, 422) : json(s)
  }
  // METAR, MET REPORT and TAF are for signed-in users (D:RPT).
  if (/\/reports(\/|$)/.test(p) && !signedIn())
    return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
  if (p.endsWith('/reports/latest')) return json(reports.latest(now, signedIn()))
  if (p.endsWith('/reports/search')) return json(reports.search(now, q, signedIn()))
  if (p.endsWith('/reports'))
    return json(reports.day(now, q.get('day') ?? '', (q.get('type') ?? 'metar') as never, signedIn()))
  if (p.endsWith('/aftn')) {
    if (!signedIn()) return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
    return json(reports.aftnDay(now, q.get('day') ?? ''))
  }
  // AWOS alarms are for signed-in users only; the public does not even see the count (OPEN-13).
  if (/\/alarms(\/active)?$/.test(p)) {
    if (!signedIn()) return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
    if (p.endsWith('/active')) return json(alarms.active(now, q.get('scope')))
    return json(alarms.history(now, q))
  }
  if (p.endsWith('/trace')) {
    if (!signedIn()) return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
    return json(trace(q.get('scope') ?? '', from, to, now))
  }
  if (p.endsWith('/minutes'))
    return json(data.minutes(q.get('day') ?? '', q.get('scope') ?? 'sla', now, signedIn()))
  if (p.endsWith('/outages')) {
    if (to - from > data.MAX_OUTAGE_SPAN)
      return json({ code: 'period_too_long', title: 'period longer than 93 days', status: 422 }, 422)
    return json(data.outages(from, to, q.get('scope') ?? 'sla', now, Number(q.get('limit') ?? 100)))
  }
  if (p.endsWith('/status')) return json(data.status(now))
  if (p.endsWith('/problems'))
    return json({
      generated_at: new Date(now).toISOString(),
      // Most severe first, as the API sorts them (simola.kpi.status.SEVERITY_ORDER).
      problems: bySeverity([
        ...(wallProblems(now) ?? [
          {
            code: 'component_field_missing',
            severity: 'minor',
            link: '/systems/WIDN-CAT3/sites/04',
            params: { site: 'RWY04', component: 'PWX', since: new Date(now - 3_600_000).toISOString() },
          },
        ]),
        ...reports.aftnProblems(now, signedIn()),
        ...alarms.alarmProblems(now, signedIn()),
        ...(signedIn() ? awosProblems(data.SYSTEM.code, now) : []),
        ...driftProblems(now),
        ...calibrationProblems(now, signedIn()),
        // Pending suspect detections are for signed-in users only (PRD FR-DSH-010, OPEN-13).
        ...(signedIn() && pendingSuspects()
          ? [
              {
                code: 'suspects_pending',
                severity: 'info',
                link: isAdmin() ? '/admin/review?system=WIDN-CAT3' : '/systems/WIDN-CAT3',
                params: { n: pendingSuspects() },
              },
            ]
          : []),
      ]),
    })
  const m = p.match(/^\/systems\/[^/]+\/sites\/([^/]+)\/components\/([^/]+)\/series$/)
  if (m) return json(data.series(decodeURIComponent(m[1]!), decodeURIComponent(m[2]!), from, to, now))
  const drift = p.match(/^\/internal\/systems\/([^/]+)\/drift$/)
  if (drift && signedIn()) return json(siteDrift(decodeURIComponent(drift[1]!), now))
  if (p.startsWith('/internal/') && !signedIn())
    return json({ code: 'not_authenticated', title: 'Sign in first', status: 401 }, 401)
  if (p === '/internal/health')
    return json({
      version: 'sample-data',
      environment: 'development',
      probe_method: 'tcp:445',
      workers: [
        {
          worker: 'worker-1',
          version: 'sample',
          leader: true,
          last_beat: new Date(now - 12_000).toISOString(),
        },
      ],
      database: { size_bytes: 138 * 1_048_576 },
      backups: [
        {
          started_at: new Date(now - 9 * 3_600_000).toISOString(),
          ok: true,
          size_bytes: 61 * 1_048_576,
          message: 'local copy only',
        },
      ],
      jobs: [
        {
          id: 2,
          type: 'reprocess',
          status: 'done',
          progress: 1,
          message: 'reprocessed 316 day(s)',
          created_at: new Date(now - 86_400_000).toISOString(),
        },
      ],
      systems: [
        {
          code: data.SYSTEM.code,
          ingestion: data.status(now).ingestion.map((i) => ({
            ...i,
            parse_warnings: 0,
            oldest_file_date: '2025-12-24',
            path: '/mnt/cdp',
            last_error: null,
          })),
          cdps: data.status(now).cdps.map((c) => ({ ...c, address: '192.0.2.10' })),
          // the file readers (R3.1, R3.2, R3.12): alarm rows and reports come only when something happens; AFTN
          // only from CDP1 [D:AFTN-D9]; CDP2's report share has dropped, so one feed shows an error
          alarm_files: ['CDP1', 'CDP2'].map((cdp) => fileFeed(cdp, 'alarms', 47, now)),
          report_files: [
            fileFeed('CDP1', 'reports', 14, now, { parse_warnings: 2 }),
            fileFeed('CDP2', 'reports', 95, now, {
              available: false,
              last_error: "[Errno 116] Stale file handle: '/mnt/cdp2/reports'",
            }),
          ],
          aftn_files: [fileFeed('CDP1', 'aftn', 14, now)],
        },
        {
          // WIDB: its AWOS web page, fetched over Tailscale (FR-ING-016)
          code: widb.SYSTEM.code,
          ingestion: widb.status(now).ingestion.map((i) => ({
            ...i,
            parse_warnings: 0,
            oldest_file_date: '2026-11-20',
            path: null,
            last_error: null,
          })),
          fetch: widb.status(now).ingestion.map((i) => ({
            ...fileFeed('CDP1', 'fetch', i.lag_min ?? 1, now),
            path: 'http://awos-tambelan/',
          })),
          cdps: widb.status(now).cdps.map((c) => ({ ...c, address: '198.51.100.20' })),
        },
      ],
    })
  return json({ code: 'not_found', title: 'Not found', status: 404 }, 404)
}

export function installMocks(): void {
  const real = window.fetch.bind(window)
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(
      typeof input === 'string' ? input : input instanceof URL ? input.href : input.url,
      window.location.origin,
    )
    if (!url.pathname.startsWith('/api/v1/')) return real(input, init)
    // a report takes a moment on the server too, so the page's progress shows
    const slow = url.pathname.endsWith('/monthly-report')
    await new Promise((r) => setTimeout(r, slow ? 1500 : 80))
    const method = (init?.method ?? 'GET').toUpperCase()
    let body: unknown = undefined
    try {
      body = typeof init?.body === 'string' ? JSON.parse(init.body) : undefined
    } catch {
      /* not JSON */
    }
    return route(url, method, body)
  }
  console.info('[SIMOLA] sample-data mode: all API responses are generated in the browser')
}
