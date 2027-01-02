import type {
  ActiveAlarms,
  AdminSettings,
  AftnDay,
  AgreedRules,
  AlarmFilter,
  AlarmName,
  AlarmPage,
  AlarmPlace,
  ApplicationKey,
  Assets,
  AuditFilter,
  AuditPage,
  AwosNetResponse,
  CalendarResponse,
  Calibration,
  CalibrationDraft,
  CalibrationsDraft,
  ComponentMeta,
  ComponentRecord,
  ComponentRow,
  DailyValuesResponse,
  DataQualitySummary,
  Decision,
  DecisionResult,
  Definitions,
  Detection,
  DetectionFilter,
  DetectionPage,
  DisplaySettings,
  Equipment,
  EquipmentDraft,
  FieldHistory,
  Flag,
  FlagChange,
  FlagDraft,
  FlagPreview,
  FlagRow,
  HistoryResponse,
  IssuedKey,
  JobDetail,
  JobRow,
  KeyList,
  KeyScope,
  KpiResponse,
  LatestReports,
  MandatoryPreview,
  MandatoryType,
  MatrixBucket,
  MatrixResponse,
  Me,
  MinutesResponse,
  NetPeriod,
  NetworkResponse,
  NewJob,
  NewUser,
  OutagesResponse,
  Part,
  PartDraft,
  PartReplacement,
  Pictures,
  ProblemsResponse,
  ReportDay,
  ReportSearch,
  ReportType,
  ResultsDraft,
  Rule,
  RuleChange,
  RuleDraft,
  RuleDryRun,
  RuleVersion,
  SeriesResponse,
  SettingKey,
  SiteDrift,
  SiteMeta,
  StationMeta,
  StatusResponse,
  SystemInfo,
  SystemSummary,
  TemporaryPassword,
  TraceEvent,
  UserRow,
  Topology,
  TopologyDraft,
} from './types'

/** RFC 9457 problem returned by the API; `code` is stable and translatable. */
export class ApiProblem extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message)
  }
}

const BASE = '/api/v1'

async function problem(res: Response): Promise<ApiProblem> {
  let code = 'http_error'
  let title = res.statusText
  try {
    const body = (await res.json()) as { code?: string; title?: string }
    code = body.code ?? code
    title = body.title ?? title
  } catch {
    /* not JSON */
  }
  return new ApiProblem(res.status, code, title)
}

type Params = Record<string, string | number | undefined>
const query = (params: Params) => {
  const qs = new URLSearchParams(
    Object.entries(params)
      .filter(([, v]) => v !== undefined && v !== '')
      .map(([k, v]) => [k, String(v)]),
  ).toString()
  return qs ? `?${qs}` : ''
}

async function get<T>(path: string, params: Params = {}): Promise<T> {
  const res = await fetch(`${BASE}${path}${query(params)}`, { headers: { Accept: 'application/json' } })
  if (!res.ok) throw await problem(res)
  return (await res.json()) as T
}

/** CSRF double-submit (PRD §11.6): every change sends the value of the `simola_csrf` cookie in a header. */
function csrfToken(): string {
  const m = document.cookie.match(/(?:^|;\s*)simola_csrf=([^;]+)/)
  return m ? decodeURIComponent(m[1]!) : ''
}

async function send<T>(
  method: 'POST' | 'PATCH' | 'PUT' | 'DELETE',
  path: string,
  body?: unknown,
): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: {
      Accept: 'application/json',
      'X-CSRF-Token': csrfToken(),
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'same-origin',
  })
  if (!res.ok) throw await problem(res)
  return (res.status === 204 ? undefined : await res.json()) as T
}

const period = (from: Date, to: Date) => ({ from: from.toISOString(), to: to.toISOString() })

/** The API lists outages for up to 93 days at a time (FR-KPI-009); longer periods go month by month. */
export const MAX_OUTAGE_DAYS = 93
const OUTAGE_LIMIT = 200

export const api = {
  displaySettings: () => get<DisplaySettings>('/settings/display'),
  /** Every system without figures, for the menus; the Dashboard's figures are in `systems`. */
  registry: () => get<SystemInfo[]>('/registry'),
  systems: () => get<SystemSummary[]>('/systems'),
  system: (code: string) => get<SystemInfo>(`/systems/${encodeURIComponent(code)}`),
  kpis: (code: string, from: Date, to: Date) =>
    get<KpiResponse>(`/systems/${encodeURIComponent(code)}/kpis`, period(from, to)),
  status: (code: string) => get<StatusResponse>(`/systems/${encodeURIComponent(code)}/status`),
  problems: (code: string) => get<ProblemsResponse>(`/systems/${encodeURIComponent(code)}/problems`),
  /** The station's networks (FR-NET), for signed-in users. */
  network: (period: NetPeriod) => get<NetworkResponse>('/network', { period }),
  networkProblems: () => get<ProblemsResponse>('/network/problems'),
  /** The devices inside the AWOS's own networks (FR-NET-006), for signed-in users. */
  awosNetworks: (period: NetPeriod) => get<AwosNetResponse>('/network/awos', { period }),
  /** Pictures of the system's own web page (FR-PIC), for signed-in users: the newest, and the days that have one. */
  pictures: (code: string, from: string, to: string) =>
    get<Pictures>(`/systems/${encodeURIComponent(code)}/pictures`, { from, to }),
  /** One picture itself: the newest, or a UTC day's. */
  picture: async (code: string, which: 'latest' | string): Promise<Blob> => {
    const name = which === 'latest' ? 'latest' : `days/${encodeURIComponent(which)}`
    const res = await fetch(`${BASE}/systems/${encodeURIComponent(code)}/pictures/${name}.jpg`)
    if (!res.ok) throw await problem(res)
    return res.blob()
  },
  history: (code: string, from: Date, to: Date, bucket: string) =>
    get<HistoryResponse>(`/systems/${encodeURIComponent(code)}/history`, { ...period(from, to), bucket }),
  calendar: (code: string, year: number, metric: string) =>
    get<CalendarResponse>(`/systems/${encodeURIComponent(code)}/calendar`, { year, metric }),
  series: (code: string, site: string, component: string, from: Date, to: Date) =>
    get<SeriesResponse>(
      `/systems/${encodeURIComponent(code)}/sites/${encodeURIComponent(site)}/components/${encodeURIComponent(component)}/series`,
      period(from, to),
    ),
  /** An AWS's daily values worked out from its minutes (FR-DSH-014). */
  daily: (code: string, from: Date, to: Date) =>
    get<DailyValuesResponse>(`/systems/${encodeURIComponent(code)}/daily`, period(from, to)),
  matrix: (code: string, from: Date, to: Date, bucket: MatrixBucket) =>
    get<MatrixResponse>(`/systems/${encodeURIComponent(code)}/matrix`, { ...period(from, to), bucket }),
  minutes: (code: string, day: string, scope: string) =>
    get<MinutesResponse>(`/systems/${encodeURIComponent(code)}/minutes`, { day, scope }),
  outages: (code: string, from: Date, to: Date, scope: string, limit = OUTAGE_LIMIT) =>
    get<OutagesResponse>(`/systems/${encodeURIComponent(code)}/outages`, {
      ...period(from, to),
      scope,
      limit,
    }),
  /** Flags touching a scope (`component:<site>:<type>`, `site:<site>` or all) in a period (FR-DQ-007). */
  flags: (code: string, from: Date, to: Date, scope?: string) =>
    get<Flag[]>(`/systems/${encodeURIComponent(code)}/flags`, { ...period(from, to), scope }),
  /** Detections touching a scope in a period: confirmed for everyone, suspect and rejected for signed-in users. */
  detections: (code: string, from: Date, to: Date, scope?: string) =>
    get<Detection[]>(`/systems/${encodeURIComponent(code)}/detections`, { ...period(from, to), scope }),
  /** Station, site and sensor records (serial and part numbers and calibrations for signed-in users only). */
  assets: (code: string) => get<Assets>(`/systems/${encodeURIComponent(code)}/assets`),
  /** Changes that moved a scope's figures in a period (signed-in users). */
  trace: (code: string, scope: string, from: Date, to: Date) =>
    get<TraceEvent[]>(`/systems/${encodeURIComponent(code)}/trace`, { ...period(from, to), scope }),
  internalHealth: () => get<Record<string, unknown>>('/internal/health'),
  /** Daily offsets between the system's sites, with the drift warnings (viewers). */
  siteDrift: (code: string) => get<SiteDrift>(`/internal/systems/${encodeURIComponent(code)}/drift`),

  // AWOS alarms (R3.1, signed-in users)
  activeAlarms: (code: string, scope?: string) =>
    get<ActiveAlarms>(`/systems/${encodeURIComponent(code)}/alarms/active`, { scope }),
  alarms: (code: string, filter: AlarmFilter, offset = 0) =>
    get<AlarmPage>(`/systems/${encodeURIComponent(code)}/alarms`, {
      ...filter,
      active: filter.active === undefined ? undefined : String(filter.active),
      offset,
      limit: 50,
    }),
  alarmNames: (system: string) => get<AlarmName[]>('/admin/alarm-names', { system }),
  saveAlarmName: (system: string, name: string, place: AlarmPlace) =>
    send<AlarmName>(
      'PUT',
      `/admin/alarm-names/${encodeURIComponent(name)}?system=${encodeURIComponent(system)}`,
      place,
    ),

  // Data quality and definitions (R3.3, public; the suspect count only for signed-in users)
  dataQuality: (code: string, from: Date, to: Date) =>
    get<DataQualitySummary>(`/systems/${encodeURIComponent(code)}/data-quality`, period(from, to)),
  definitions: () => get<Definitions>('/definitions'),
  /** Monthly PDF (R3.5, Viewers and Admins): drawn on the server for one UTC month, in Indonesian or English. */
  monthlyReport: async (system: string, month: string, lang: 'id' | 'en'): Promise<Blob> => {
    const res = await fetch(`${BASE}/systems/${encodeURIComponent(system)}/exports/monthly-report`, {
      method: 'POST',
      headers: {
        Accept: 'application/pdf, application/problem+json',
        'Content-Type': 'application/json',
        'X-CSRF-Token': csrfToken(),
      },
      body: JSON.stringify({ month, lang }),
      credentials: 'same-origin',
    })
    if (!res.ok) throw await problem(res)
    return res.blob()
  },

  // AWOS reports (R3.2), for signed-in users (D:RPT)
  latestReports: (code: string) => get<LatestReports>(`/systems/${encodeURIComponent(code)}/reports/latest`),
  reportDay: (code: string, day: string, type: ReportType) =>
    get<ReportDay>(`/systems/${encodeURIComponent(code)}/reports`, { day, type }),
  searchReports: (code: string, q: { type: ReportType; from: string; to: string; q: string }, offset = 0) =>
    get<ReportSearch>(`/systems/${encodeURIComponent(code)}/reports/search`, { ...q, offset, limit: 50 }),
  aftnDay: (code: string, day: string) => get<AftnDay>(`/systems/${encodeURIComponent(code)}/aftn`, { day }),

  // Accounts (R2.1)
  /** null for a visitor */
  me: () => get<Me | null>('/auth/me'),
  login: (username: string, password: string) => send<Me>('POST', '/auth/login', { username, password }),
  logout: () => send<void>('POST', '/auth/logout'),
  changePassword: (current_password: string, new_password: string) =>
    send<Me>('POST', '/auth/password', { current_password, new_password }),
  users: () => get<UserRow[]>('/admin/users'),
  createUser: (user: NewUser) => send<TemporaryPassword>('POST', '/admin/users', user),
  updateUser: (id: number, patch: Partial<Pick<UserRow, 'display_name' | 'email' | 'role' | 'active'>>) =>
    send<UserRow>('PATCH', `/admin/users/${id}`, patch),
  resetPassword: (id: number) => send<TemporaryPassword>('POST', `/admin/users/${id}/reset-password`),
  // Keys of other applications (FR-INT-001)
  keys: () => get<KeyList>('/admin/keys'),
  createKey: (key: { name: string; scope: KeyScope }) => send<IssuedKey>('POST', '/admin/keys', key),
  revokeKey: (id: number) => send<ApplicationKey>('POST', `/admin/keys/${id}/revoke`),
  audit: (filter: AuditFilter, before?: number) =>
    get<AuditPage>('/admin/audit', { ...filter, before, limit: 50 }),
  auditCsvUrl: (filter: AuditFilter) => `${BASE}/admin/audit${query({ ...filter, format: 'csv' })}`,

  // Admin operations (R2.2)
  jobs: () => get<JobRow[]>('/admin/jobs'),
  job: (id: number) => get<JobDetail>(`/admin/jobs/${id}`),
  startJob: (job: NewJob) => send<JobRow>('POST', '/admin/jobs', job),
  cancelJob: (id: number) => send<JobRow>('POST', `/admin/jobs/${id}/cancel`),
  adminSettings: () => get<AdminSettings>('/admin/settings'),
  saveSetting: <K extends SettingKey>(key: K, value: AdminSettings[K]) =>
    send<AdminSettings>('PUT', `/admin/settings/${key}`, { value }),
  mandatoryFields: (system: string) => get<MandatoryType[]>('/admin/mandatory-fields', { system }),
  previewMandatory: (system: string, type: string, fields: string[]) =>
    get<MandatoryPreview>(`/admin/mandatory-fields/${encodeURIComponent(type)}/preview`, {
      system,
      fields: fields.join(','),
    }),
  saveMandatory: (system: string, type: string, fields: string[]) =>
    send<{ job: JobRow }>('PUT', `/admin/mandatory-fields/${encodeURIComponent(type)}`, { system, fields }),
  components: (system: string) => get<ComponentRow[]>('/admin/components', { system }),
  // Supporting equipment, and one sensor's own page (FR-REG-008, signed-in users)
  equipment: (code: string) => get<Equipment[]>(`/systems/${encodeURIComponent(code)}/equipment`),
  equipmentItem: (code: string, item: string) =>
    get<Equipment>(`/systems/${encodeURIComponent(code)}/equipment/${encodeURIComponent(item)}`),
  addEquipment: (system: string, draft: EquipmentDraft) =>
    send<Equipment>('POST', `/admin/equipment?system=${encodeURIComponent(system)}`, draft),
  saveEquipment: (system: string, item: string, draft: EquipmentDraft) =>
    send<Equipment>(
      'PUT',
      `/admin/equipment/${encodeURIComponent(item)}?system=${encodeURIComponent(system)}`,
      draft,
    ),
  deleteEquipment: (system: string, item: string) =>
    send<{ deleted: string }>(
      'DELETE',
      `/admin/equipment/${encodeURIComponent(item)}?system=${encodeURIComponent(system)}`,
    ),
  addEquipmentPart: (system: string, item: string, draft: PartDraft) =>
    send<Part>(
      'POST',
      `/admin/equipment/${encodeURIComponent(item)}/parts?system=${encodeURIComponent(system)}`,
      draft,
    ),
  // The drawing of a system's topology (FR-REG-010): the answer depends on who asks
  topology: (code: string) => get<Topology>(`/systems/${encodeURIComponent(code)}/topology`),
  saveTopology: (system: string, draft: TopologyDraft) =>
    send<Topology>('PUT', `/admin/topology?system=${encodeURIComponent(system)}`, draft),
  componentRecord: (code: string, slug: string, type: string) =>
    get<ComponentRecord>(
      `/systems/${encodeURIComponent(code)}/sites/${encodeURIComponent(slug)}/components/${encodeURIComponent(type)}`,
    ),
  saveInService: (id: number, from: string | null, to: string | null) =>
    send<{ component: ComponentRow; job: JobRow | null }>('PATCH', `/admin/components/${id}`, {
      in_service_from: from,
      in_service_to: to,
    }),

  // Manual flags (R2.3)
  adminFlags: (system: string, removed: boolean) =>
    get<FlagRow[]>('/admin/flags', { system, removed: removed ? 1 : undefined }),
  previewFlag: (draft: Pick<FlagDraft, 'system' | 'component_ids' | 'start' | 'end'>, exclude?: number) =>
    get<FlagPreview>('/admin/flags/preview', {
      system: draft.system,
      components: draft.component_ids.join(','),
      from: draft.start,
      to: draft.end ?? undefined,
      exclude,
    }),
  createFlag: (draft: FlagDraft) => send<FlagChange>('POST', '/admin/flags', draft),
  updateFlag: (id: number, draft: FlagDraft) => send<FlagChange>('PATCH', `/admin/flags/${id}`, draft),
  removeFlag: (id: number) => send<FlagChange>('DELETE', `/admin/flags/${id}`),

  // Rules and detections (R2.4)
  rules: (system: string) => get<Rule[]>('/admin/rules', { system }),
  ruleVersions: (system: string, id: number) => get<RuleVersion[]>(`/admin/rules/${id}/versions`, { system }),
  fieldHistory: (system: string, componentType: string, field: string) =>
    get<FieldHistory>('/admin/rules/history', { system, component_type: componentType, field }),
  dryRun: (draft: RuleDraft, ruleId?: number) =>
    get<RuleDryRun>('/admin/rules/dry-run', {
      system: draft.system,
      component_type: draft.component_type,
      field: draft.field,
      site: draft.site ?? undefined,
      type: draft.type,
      params: JSON.stringify(draft.params),
      rule_id: ruleId,
    }),
  createRule: (draft: RuleDraft) => send<RuleChange>('POST', '/admin/rules', draft),
  updateRule: (id: number, draft: RuleDraft) => send<RuleChange>('PUT', `/admin/rules/${id}`, draft),
  deleteRule: (system: string, id: number) =>
    send<{ deleted: number }>('DELETE', `/admin/rules/${id}?system=${encodeURIComponent(system)}`),
  // A station's agreed rules, counted and turned on together (FR-DQ-010); null for a station without a list
  agreedRules: (system: string) => get<AgreedRules | null>('/admin/rules/agreed', { system }),
  countAgreedRules: (system: string) => send<AgreedRules>('POST', '/admin/rules/agreed/count', { system }),
  turnOnAgreedRules: (system: string, componentTypes: string[], key: string) =>
    send<{ rules: number; withdrawn: number; job: JobRow }>('POST', '/admin/rules/agreed/turn-on', {
      system,
      component_types: componentTypes,
      key,
    }),

  // Records and calibration (R2.5)
  station: (system: string) => get<StationMeta>('/admin/station', { system }),
  saveStation: (system: string, meta: Omit<StationMeta, 'name'>) =>
    send<StationMeta>('PUT', `/admin/station?system=${encodeURIComponent(system)}`, meta),
  saveSiteMeta: (system: string, slug: string, meta: SiteMeta) =>
    send<SiteMeta>(
      'PUT',
      `/admin/sites/${encodeURIComponent(slug)}?system=${encodeURIComponent(system)}`,
      meta,
    ),
  saveComponentMeta: (id: number, meta: ComponentMeta) =>
    send<ComponentMeta>('PUT', `/admin/components/${id}/meta`, meta),
  addCalibration: (draft: CalibrationDraft) => send<Calibration>('POST', '/admin/calibrations', draft),
  /** the same calibration for several components, and what several certificates say: all are saved, or none */
  addCalibrations: (draft: CalibrationsDraft) =>
    send<Calibration[]>('POST', '/admin/calibrations/batch', draft),
  addResults: (draft: ResultsDraft) => send<Calibration[]>('POST', '/admin/calibrations/results', draft),
  updateCalibration: (id: number, draft: CalibrationDraft) =>
    send<Calibration>('PATCH', `/admin/calibrations/${id}`, draft),
  removeCalibration: (id: number) => send<{ removed: number }>('DELETE', `/admin/calibrations/${id}`),
  // Sensor parts (R3.7): every change is audited; removed parts stay as history
  addPart: (componentId: number, draft: PartDraft) =>
    send<Part>('POST', `/admin/components/${componentId}/parts`, draft),
  updatePart: (id: number, draft: PartDraft) => send<Part>('PATCH', `/admin/parts/${id}`, draft),
  replacePart: (id: number, body: PartReplacement) =>
    send<{ removed: Part; added: Part }>('POST', `/admin/parts/${id}/replace`, body),
  removePart: (id: number, removed_on: string, notes: string | null) =>
    send<Part>('POST', `/admin/parts/${id}/remove`, { removed_on, notes }),
  /** supporting equipment's only: a sensor's calibrations count by its parts */
  deletePart: (id: number) => send<{ deleted: number }>('DELETE', `/admin/parts/${id}`),
  reviewQueue: (system: string, filter: DetectionFilter, offset = 0) =>
    get<DetectionPage>('/admin/detections', { system, ...filter, offset, limit: 50 }),
  decide: (decision: Decision) => send<DecisionResult>('POST', '/admin/detections/decide', decision),
}
