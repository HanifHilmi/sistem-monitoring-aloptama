// Response types of the public SIMOLA API (/api/v1). Times are ISO-8601 UTC strings.

export interface Names {
  en: string
  id: string
}

export interface Availability {
  valid: number
  expected: number
  missing: number
  pct: number | null
}

export interface ComponentInfo {
  type: string
  is_dcp: boolean
  name: Names
  fields: string[]
  mandatory: string[]
  in_service_from: string | null
  in_service_to: string | null
}

export interface SiteInfo {
  code: string
  slug: string
  station_code: string
  name: Names
  components: ComponentInfo[]
}

export interface FieldInfo {
  unit: string | null
  type: 'numeric' | 'text'
  name: Names
}

export interface SystemInfo {
  code: string
  type: string
  kpi_profile: string
  name: Names
  icao: string | null
  coverage_start: string
  cdps: { code: string; preference: number }[]
  sites: SiteInfo[]
  fields: Record<string, FieldInfo>
  /** how the CDP files arrive: a mounted share, or fetched from the AWOS web page (WIDB, FR-ING-016) */
  source?: 'share' | 'fetch'
  /** false for a system that doesn't use AFTN (WIDB, D:WIDB-T2): no AFTN status, tab or Problems items */
  aftn?: boolean
  /** false for a system without AWOS alarm and report logs (AWS Digi): no Reports or Alarms pages */
  logs?: boolean
  /** whether an Admin has saved a drawing of its topology: the public's menu shows the page only then (FR-REG-010) */
  topology?: boolean
}

export interface SystemSummary {
  code: string
  type: string
  name: Names
  icao: string | null
  sla_today: Availability
  sla_month: Availability
  ola_month: { pct: number | null }
  problems: number
  last_data_minute: string | null
}

export interface KpiResponse {
  system: string
  period: {
    from: string
    to: string
    evaluated_from: string
    evaluated_to: string
    as_of: string
    open: boolean
    coverage_start: string
    /** fetched systems: minutes after the last fetch while there's no connection, not counted yet (FR-KPI-003) */
    waiting_minutes?: number
  }
  sla: Availability
  cdps: {
    code: string
    uptime: Availability
    reachability: {
      reachable: number
      sampled: number
      pct: number | null
      probe_coverage_pct: number | null
      legacy_minutes: number
    }
  }[]
  sites: {
    code: string
    slug: string
    availability: Availability
    components: { type: string; is_dcp: boolean; availability: Availability }[]
  }[]
  ola: { pct: number | null }
  pooled: Availability
}

export type ComponentStatus =
  'valid' | 'field_missing' | 'no_data' | 'stale' | 'not_in_service' | 'unknown' | 'flagged'

export interface StatusResponse {
  generated_at: string
  grace_minutes: number
  ingestion_stale: boolean
  ingestion: {
    cdp: string | null
    available: boolean
    stale: boolean
    lag_min: number | null
    last_record_time: string | null
  }[]
  cdps: {
    code: string
    data_flow: 'producing' | 'not_producing' | 'unknown'
    last_data_minute: string | null
    reachability: 'reachable' | 'unreachable' | 'degraded' | 'unknown'
    rtt_ms: number | null
    /** fetched CDPs only (FR-ING-017): "lost" after 15 min without a successful fetch, since the last one */
    contact?: {
      state: 'ok' | 'lost'
      since: string | null
      last_fetch: string | null
      /** AWS Digi: the server answers but refuses SIMOLA's sign-in, so no file can be read (E24 [D:DIGI-P7]) */
      reason?: 'sign_in_refused' | null
    }
  }[]
  sites: {
    code: string
    slug: string
    last_data_minute: string | null
    no_data: boolean
    components_online: number
    components_total: number
    components: {
      type: string
      is_dcp: boolean
      status: ComponentStatus
      last_valid_minute: string | null
      /** status flagged: why, from the mark that is still running */
      reason?: FlagReason
    }[]
  }[]
  last_data_minute: string | null
}

export type Severity = 'critical' | 'major' | 'minor' | 'info'

export interface Problem {
  code: string
  severity: Severity
  link: string
  params: Record<string, string | number | null>
}

export interface ProblemsResponse {
  generated_at: string
  problems: Problem[]
}

export interface HistoryResponse {
  bucket: string
  rows: {
    start: string
    sla: Availability
    ola: { pct: number | null }
    cdps: Record<string, Availability>
  }[]
}

export interface CalendarResponse {
  year: number
  metric: string
  days: ({ day: string; pct: number | null } & Partial<Availability>)[]
}

export interface NumericSeries {
  t: number[]
  v: (number | null)[]
  downsampled: boolean
}

export interface TextSeries {
  transitions: [number, string | null][]
  truncated: boolean
  counts: { value: string; minutes: number }[]
  missing_minutes: number
}

export interface SeriesField {
  code: string
  unit: string | null
  type: 'numeric' | 'text'
  mandatory: boolean
  /** How a numeric field is drawn: a line, dots (wind direction, cloud base) or as gust events (WGS, WGD). */
  chart?: 'line' | 'dots' | 'gust'
  series?: NumericSeries
  text?: TextSeries
  sky?: SkySummary
  weather?: WeatherSummary
  lightning?: LightningSummary
  stats: FieldStats
}

export type Cover = 'FEW' | 'SCT' | 'BKN' | 'OVC'
export type CloudBand = 'low' | 'middle' | 'high'

export interface SkySummary {
  bucket_minutes: number
  bands: { low_top_ft: number; middle_top_ft: number }
  /** Minutes in which a band's densest layer had this coverage. */
  band_minutes: Record<CloudBand, Record<Cover, number>>
  clear_minutes: number
  obscured_minutes: number
  reported_minutes: number
  lowest_ceiling: { height_ft: number; cover: Cover | 'VV'; time: string } | null
  /** Each time bucket's most frequent sky: layers as [cover, height_ft, CB/TCU or null]. */
  timeline: {
    t: number
    layers: [Cover, number, string | null][]
    vv: number | null
    obscured: boolean
    clear: boolean
  }[]
}

/** [start_ms, end_ms (exclusive), level 1 light / in the vicinity, 2 moderate, 3 heavy, most frequent code] */
export type Segment = [number, number, number, string]

export type WeatherRow = 'thunderstorm' | 'rain' | 'drizzle' | 'mist_fog' | 'haze' | 'other'
export interface WeatherSummary {
  rows: { key: WeatherRow; minutes: number; segments: Segment[] }[]
  weather_minutes: number
  reported_minutes: number
}

export type LightningRow = 'airport' | 'vicinity' | 'distant'
export interface LightningSummary {
  rows: { key: LightningRow; minutes: number; segments: Segment[] }[]
  /** Minutes with distant lightning seen in each direction (ALQDS: all around). */
  directions: Record<string, number>
  episodes: number
  first: string | null
  last: string | null
  reported_minutes: number
}

export interface GustEvent {
  start: string
  minutes: number
  max_kt: number
  direction_deg: number | null
}

export interface FieldStats {
  last: { time: string; value: number | string } | null
  count: number
  min?: number | null
  max?: number | null
  mean?: number | null
  /** Cloud base: minutes reading 0 (no cloud detected), left out of count/min/max/mean. */
  zero_minutes?: number
  /** Wind direction: the vector mean (null when the directions cancel out) and the 16-point sector with the most
   * minutes (0 = N, 1 = NNE, …); min/max/mean of the degrees mean nothing for a direction. */
  direction?: { mean: number | null; prevailing: { sector: number; share: number } | null }
}

export interface GustSummary {
  count: number
  max_speed_kt: number | null
  direction_deg: number | null
  event_count?: number
  minutes?: number
  strongest?: GustEvent | null
  events?: GustEvent[]
  events_truncated?: boolean
}

export interface WindSummary {
  /** the speed and the direction field the rose is made of: it stands next to their charts */
  fields: string[]
  /** where each speed class after the calm one starts, in this unit (AWOS in kt, AWS Digi in m/s) */
  unit: string
  steps: number[]
  rose: ({ sector: number } & Record<string, number>)[]
  /** AWOS only: AWS Digi has no gust fields */
  max_speed_kt?: number | null
  min_speed_kt?: number | null
  gust?: GustSummary
}

export interface SeriesResponse {
  component: string
  from: string
  to: string
  fields: SeriesField[]
  availability: Availability
  wind?: WindSummary
}

export interface DisplaySettings {
  color_thresholds: { good: number; warning: number }
  grace_minutes: number
}

/** An AWS's daily values (FR-DSH-014 [D:DIGI-D8]); null where the day has no value for it. */
export interface DailyNumbers {
  /** mm */
  rain: number | null
  /** mm */
  evaporation: number | null
  /** hours */
  sunshine: number | null
  /** J/cm² */
  radiation: number | null
  /** °C */
  tmax: number | null
  /** °C */
  tmin: number | null
}

export interface DailyValuesDay {
  day: string
  /** worked out from the minutes SIMOLA holds [D:DIGI-D12] */
  values: DailyNumbers
  /** the server's own daily columns at the day's last row, which a restart sets back to zero */
  server: DailyNumbers
  /** the server's stops that day (no rows for more than 5 minutes), UTC hh:mm */
  stops: { from: string; to: string; minutes: number }[]
  /** when the server's own daily values started again after a restart, with or without a stop, UTC hh:mm */
  restarts: string[]
  /** minutes with a row, and the minutes the day has had so far */
  minutes: number
  expected: number
  /** the day has ended; false: the values so far */
  over: boolean
  /** the day's close row (the next day's 00:00) is in: the values are the whole day's */
  closed?: boolean
  /** minutes confirmed as bad left out of the temperatures, and of sunshine and radiation [D:DIGI-D11] */
  left_out?: { temperature?: number; solar?: number }
  /** values the day doesn't have, and why [D:DIGI-P9] [D:DIGI-D12] */
  not_available?: Partial<Record<keyof DailyNumbers, DailyReason>>
}

/** Minutes confirmed as bad in a reading that can't lose one, or (evaporation) the pan nearly empty, full, or without
 * a level at 00:00. */
export type DailyReason =
  { reason: 'bad_minutes'; minutes: number } | { reason: 'pan_low' | 'pan_full' | 'no_reading' }

export interface DailyValuesResponse {
  system: string
  from: string
  to: string
  days: DailyValuesDay[]
}

export type MatrixBucket = 'day' | 'week' | 'month'

export interface MatrixCell {
  valid?: number
  expected?: number
  missing?: number
  pct: number | null
}

export interface MatrixRow {
  key: string
  kind: 'sla' | 'cdp' | 'ola' | 'site' | 'component'
  cdp?: string
  site?: string
  type?: string
  is_dcp?: boolean
  cells: MatrixCell[]
  total: MatrixCell
}

export interface MatrixResponse {
  system: string
  period: {
    from: string
    to: string
    evaluated_to: string
    as_of: string
    open: boolean
    /** days in this period still being recalculated after a flag or rule change (R2.3) */
    recalculating?: { from: string; to: string }[]
  }
  bucket: MatrixBucket
  buckets: { start: string; end: string }[]
  rows: MatrixRow[]
}

export interface MinuteInterval {
  start: string
  end: string
  minutes: number
  cause: 'field_missing' | 'no_data' | 'flagged' | 'detection'
  /** flagged only: the flags that cover the interval */
  flags?: FlagRef[]
  /** detection only: the confirmed detection behind the interval */
  detections?: DetectionRef[]
}

export interface MinutesResponse {
  scope: string
  day: string
  /**
   * One letter per minute: v valid, f mandatory field missing, n no data, g flagged, d confirmed detection,
   * s valid but a suspect detection covers it (signed-in users only), u not counted, w waiting for data (no
   * connection with a fetched CDP yet, FR-KPI-003).
   */
  codes: string
  valid: number
  expected: number
  intervals: MinuteInterval[]
}

/**
 * Why minutes were lost (FR-KPI-009). `flagged` and `detection` arrive with data quality in R2. A fetched CDP
 * (WIDB, FR-ING-017) has `power_down` (no connection and no data: a power cut or the CDP stopped) and `dcp_down`
 * (connection, but no data: the DCP or its connection to the CDP) instead of `cdp_no_data`, and lists `link_down` (no connection, the data arrived
 * later: Starlink) with no minutes lost. An AWS (AWS Digi, FR-ING-017 [D:DIGI-D6]) has the same three, said in its own
 * words (the server for the CDP, the logger for the DCP), and `logger_down`: a row whose values are all empty, which
 * keeps data availability but costs the logger and its sensors the minute.
 */
export type OutageCause =
  | 'cdp_no_data'
  | 'no_record'
  | 'field_missing'
  | 'flagged'
  | 'detection'
  | 'power_down'
  | 'dcp_down'
  | 'link_down'
  | 'logger_down'

export interface OutageComponent {
  site: string
  component: string
  /** field_missing only: the mandatory fields missing during the interval (empty for a DCP: every field). */
  fields?: string[]
}

export interface Outage {
  start: string
  end: string
  minutes: number
  cause: OutageCause
  /** minutes × components hit: this interval's share of the scope's lost minutes */
  lost_minutes: number
  /** the interval reaches the end of the evaluated part of an open period */
  ongoing: boolean
  /** component scopes (component, site, ola) only; identical intervals of several components are listed once */
  components?: OutageComponent[]
  /** flagged only: the flags that cover the interval */
  flags?: FlagRef[]
  /** detection only: the confirmed detection behind the interval */
  detections?: DetectionRef[]
}

export interface OutagesResponse {
  system: string
  scope: string
  period: {
    from: string
    to: string
    evaluated_from: string
    evaluated_to: string
    as_of: string
    open: boolean
  }
  availability: Availability
  /** over every interval, also past the list's limit: adds up to availability.missing */
  by_cause: Record<OutageCause, number>
  intervals_total: number
  truncated: boolean
  intervals: Outage[]
}

// ---------------------------------------------------------------- accounts and audit (R2.1, FR-AUTH, FR-AUD)

export type Role = 'viewer' | 'admin'

/** The signed-in user (GET /auth/me). */
export interface Me {
  id: number
  username: string
  display_name: string
  role: Role
  must_change_password: boolean
}

export interface UserRow {
  id: number
  username: string
  display_name: string
  email: string | null
  role: Role
  active: boolean
  /** set while the account is locked after failed sign-ins (FR-AUTH-004) */
  locked_until: string | null
  /** a temporary password from an Admin is still waiting to be changed at the first sign-in */
  password_temporary: boolean
  last_login_at: string | null
  created_at: string
}

export interface NewUser {
  username: string
  display_name: string
  email: string | null
  role: Role
}

/** A new account or a reset: the temporary password is shown once and must be changed at first sign-in. */
export interface TemporaryPassword {
  user: UserRow
  temporary_password: string
}

/** What a key is for (FR-INT-001); it has one of them, chosen when it is made. `awos-network` is for the computer that
 *  checks the AWOS's network (FR-NET-005). */
export const KEY_SCOPES = ['components', 'reports', 'awos-network'] as const
export type KeyScope = (typeof KEY_SCOPES)[number]
export interface ApplicationKey {
  id: number
  name: string
  scope: KeyScope
  created_at: string
  /** display name */
  created_by: string
  /** at most a minute old while the key is in use */
  last_used_at: string | null
  revoked_at: string | null
  revoked_by: string | null
}
export interface KeyList {
  keys: ApplicationKey[]
  /** some address may still read the latest reports without a key */
  open_access: boolean
  environment: 'development' | 'staging' | 'production'
}
/** A new key: its secret is in this answer only. */
export interface IssuedKey {
  key: ApplicationKey
  secret: string
}

export interface AuditEvent {
  id: number
  time: string
  actor: string | null
  action: string
  entity_type: string | null
  entity_id: string | null
  before: Record<string, unknown> | null
  after: Record<string, unknown> | null
  source_ip: string | null
}

export interface AuditPage {
  events: AuditEvent[]
  /** id to pass as `before` for the next (older) page, or null at the end */
  next_before: number | null
  actors: string[]
  actions: string[]
}

export interface AuditFilter {
  from?: string
  to?: string
  actor?: string
  action?: string
  entity_type?: string
}

// ---------------------------------------------------------------- admin operations (R2.2, FR-ADM-002/003, FR-REG-003/006)

export type JobType = 'reprocess' | 'recompute' | 'import_legacy' | 'detect' | 'fetch' | 'count_rules'
export type JobStatus = 'queued' | 'running' | 'done' | 'failed' | 'cancelled' | 'interrupted'

export interface JobRow {
  id: number
  type: JobType
  params: {
    system?: string
    from?: string
    to?: string
    sources?: JobSource[]
    /** detect only: the rules it checks */
    rule_id?: number
    rule_ids?: number[]
  }
  status: JobStatus
  progress: number
  message: string | null
  created_by: string
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export interface JobDetail extends JobRow {
  log: string
}

export const JOB_SOURCES = ['minutes', 'alarms', 'reports', 'aftn'] as const
export type JobSource = (typeof JOB_SOURCES)[number]

export interface NewJob {
  type: 'reprocess' | 'recompute'
  system: string
  from: string
  to: string
  /** reprocess only: which CDP files to read again (FR-ING-010); all when absent */
  sources?: JobSource[]
}

export interface ProblemThresholds {
  cdp_no_data_min: number
  cdp_unreachable_min: number
  site_no_data_min: number
  field_missing_min: number
  ingest_lag_min: number
  fetch_no_data_min: number
  fetch_lag_min: number
}

export interface AdminSettings {
  color_thresholds: { good: number; warning: number }
  grace_minutes: number
  problem_thresholds: ProblemThresholds
  /** days before a calibration falls due that it shows as "due soon" (R2.5) */
  calibration_due_soon_days: number
  /** who last changed each setting, and when */
  changed: Record<string, { at: string; by: string }>
}

export type SettingKey =
  'color_thresholds' | 'grace_minutes' | 'problem_thresholds' | 'calibration_due_soon_days'

export interface MandatoryField {
  code: string
  name: Names
  mandatory: boolean
}

export interface MandatoryType {
  type: string
  name: Names
  is_dcp: boolean
  fields: MandatoryField[]
}

/** This month's availability per site for a component type, now and with the proposed mandatory fields. */
export interface MandatoryPreview {
  type: string
  from: string
  to: string
  sites: { slug: string; name: Names; current: Availability; proposed: Availability }[]
}

export interface ComponentRow {
  id: number
  site: string
  site_name: Names
  type: string
  name: Names
  is_dcp: boolean
  in_service_from: string | null
  in_service_to: string | null
  /** R2.5: the sensor's record and its calibration status */
  meta: ComponentMeta
  calibration: CalibrationSummary
  /** R3.7: the parts installed now (a probe, a transmitter, a blower …) */
  parts: Part[]
}

// ---------------------------------------------------------------- records and calibration (R2.5, FR-REG-004/005)

export interface StationMeta {
  name: Names
  icao: string | null
  wmo_number: string | null
  airport_name: string | null
  lat: number | null
  lon: number | null
  elevation_m: number | null
  procurement_year: number | null
  notes: string | null
}

export interface SiteMeta {
  lat: number | null
  lon: number | null
  elevation_m: number | null
  threshold_elevation_m: number | null
  description: string | null
}

/** The sensor as a whole (FR-REG-004). Its physical parts, with their models and numbers, are ``Part`` rows. */
export interface ComponentMeta {
  sensor_type: string | null
  /** UTC date */
  installed_on: string | null
  notes: string | null
}

/**
 * One physical part of a sensor (R3.7): the probe, a transmitter, the blower … A sensor has several, each with its
 * own numbers; replacing one closes it (``removed_on``) and adds the new one, so the history stays.
 */
export interface Part {
  id: number
  /** the sensor, or the piece of supporting equipment, it belongs to */
  component_id?: number
  equipment_id?: number
  /** what the part is, e.g. "Thermohygrometer", "Receiver 2" (an English name in both languages) */
  role: string
  manufacturer: string | null
  model: string | null
  /** signed-in users only: left out for the public */
  part_number?: string | null
  serial_number?: string | null
  firmware: string | null
  /** UTC dates; ``removed_on`` is null while the part is installed */
  installed_on: string | null
  removed_on: string | null
  /** why it came out (signed-in users only) */
  removed_reason?: string | null
  /** the part this one replaced, and the part that replaced it */
  replaces: number | null
  replaced_by: number | null
  /** signed-in users only */
  notes?: string | null
  created_by?: string
  created_at?: string
  updated_by?: string | null
  updated_at?: string | null
}

export interface PartDraft {
  role: string
  manufacturer: string | null
  model: string | null
  part_number: string | null
  serial_number: string | null
  firmware: string | null
  installed_on: string | null
  notes: string | null
}

/** One sensor's own page (signed-in users, FR-REG-008): every part it ever had and its calibrations. */
export interface ComponentRecord {
  component: ComponentRow
  parts: Part[]
  calibrations: Calibration[]
}

/** The place of supporting equipment that stands at no site. */
export const SERVER_PLACE = 'server'

/** Supporting equipment (FR-REG-008): servers, computers, links and power. In no count; signed-in users only. */
export interface Equipment {
  /** short, for its address; an earlier code still opens it */
  code: string
  name: string
  /** a site's slug, or SERVER_PLACE */
  place: string
  place_name: string
  /** the CDP, when SIMOLA reads its data from this computer: it can't be ended or deleted */
  cdp: string | null
  in_service: boolean
  in_service_from: string | null
  in_service_to: string | null
  notes: string | null
  /** in the list the parts installed now; on its own page every part it ever had */
  parts: Part[]
}

export type EquipmentDraft = Pick<
  Equipment,
  'code' | 'name' | 'place' | 'in_service_from' | 'in_service_to' | 'notes'
>

/** The drawing of a system's topology (FR-REG-010). The public's answer has names, areas and lines only; a Viewer's
 * says what each thing is; an Admin's has the addresses as well. */
export const TOPO_ICONS = [
  'server',
  'pc',
  'hub',
  'radio',
  'ap',
  'camera',
  'cloud',
  'ups',
  'solar',
  'site',
  'sensor',
  'aftn',
  'box',
] as const
export type TopoIcon = (typeof TOPO_ICONS)[number]
/** `cable` is a LAN cable, `wireless` a wireless LAN, `radio` a data radio */
export const TOPO_LINES = ['cable', 'wireless', 'serial', 'radio', 'power', 'cloud'] as const
export type TopoLine = (typeof TOPO_LINES)[number]
/** equipment and sites are SIMOLA's own, `aftn` and `intranet` come from the page Jaringan, `free` is only drawn */
export type TopoKind = 'equipment' | 'site' | 'aftn' | 'intranet' | 'free'
export interface TopoArea {
  id: string
  kind: 'area' | 'runway'
  label: string | null
  /** a runway's two ends */
  left: string | null
  right: string | null
  x: number
  y: number
  w: number
  h: number
}
export interface TopoEquipment {
  id: number
  code: string
  name: string
  place: string
  place_name: string
  cdp: string | null
  in_service: boolean
  /** how many parts are installed */
  parts: number
}
/** Of equipment: the computer that checks the AWOS's network, or a device it checks, with or without a problem raised
 *  when it doesn't answer (FR-NET-005) */
export type TopoCheck = 'from' | 'alert' | 'quiet'
export interface TopoNode {
  id: string
  name: string
  icon: TopoIcon
  /** its middle */
  x: number
  y: number
  kind?: TopoKind
  /** what SIMOLA calls it; null for a thing that is only drawn */
  own_name?: string | null
  site?: string | null
  equipment?: TopoEquipment | null
  /** one, or several with commas between them; for an Admin only */
  address?: string | null
  check?: TopoCheck | null
}
export interface TopoLink {
  id: string
  a: string
  b: string
  type: TopoLine
}
/** What could stand in the drawing and doesn't */
export interface TopoWaiting {
  kind: Exclude<TopoKind, 'free'>
  name: string
  icon: TopoIcon
  site: string | null
  equipment: TopoEquipment | null
}
export interface Topology {
  system: string
  /** false: nobody has saved a drawing: it is empty, and for signed-in users everything is in `tray` */
  saved: boolean
  areas: TopoArea[]
  nodes: TopoNode[]
  links: TopoLink[]
  tray?: TopoWaiting[]
  saved_at?: string | null
  saved_by?: string | null
  version?: number
}
export interface TopologyDraft {
  version: number
  areas: TopoArea[]
  nodes: {
    id: string
    kind: TopoKind
    equipment: number | null
    site: string | null
    name: string | null
    icon: TopoIcon
    x: number
    y: number
    address: string | null
    check: TopoCheck | null
  }[]
  links: TopoLink[]
}

/** Replace a part: the old one is removed on ``removed_on`` and ``part`` is installed in its place. */
export interface PartReplacement {
  removed_on: string
  notes: string | null
  part: PartDraft
}

export const CALIBRATION_STATUSES = ['overdue', 'due_soon', 'ok', 'unknown'] as const
export type CalibrationStatus = (typeof CALIBRATION_STATUSES)[number]

/** What the calibration certificate says about the component (D:LAIK) */
export type CalibrationResult = 'laik' | 'tidak_laik'
/** Whether a component is laik operasi today, and why; `laik` and `process` count. `replaced`: its calibrations are of
 * a sensor that came out (D:SWAP) */
export const LAIK_STATES = ['laik', 'process', 'tidak_laik', 'overdue', 'replaced', 'none'] as const
export type LaikState = (typeof LAIK_STATES)[number]
/** What decides a component's laik operasi on a day */
export interface CalibrationCert {
  next_due: string | null
  validated_on: string | null
  result: CalibrationResult | null
}

/** Derived on read from the latest record (FR-REG-005): never stored. Signed-in users only (D:LAIK). */
export interface CalibrationSummary extends CalibrationCert {
  /** the latest calibration; null without a record */
  id: number | null
  status: CalibrationStatus
  /** date of the latest calibration */
  last: string | null
  next_due: string | null
  /** days until it falls due; negative when overdue */
  days_left: number | null
  /** when the latest calibration's certificate was validated; null while pending */
  validated_on: string | null
  /** the latest calibration was done but its certificate is not validated yet */
  pending: boolean
  state: LaikState
  /** counts as laik operasi today */
  laik: boolean
  /** in service today; a component out of service is listed but not counted (v2.18) */
  in_service: boolean
}

export interface Calibration {
  id: number
  component_id: number
  /** UTC date */
  date: string
  performed_by: string
  certificate: string | null
  next_due: string
  /** when the next due date came from an interval */
  interval_months: number | null
  /** UTC date the certificate was validated; null while it is pending */
  validated_on: string | null
  /** what the certificate says; null while it is pending, or when it was entered before results were kept */
  result: CalibrationResult | null
  notes: string | null
  /** R3.7: the part this calibration covered, when recorded (serial number for signed-in users only) */
  part: { id: number; role: string; serial_number?: string | null } | null
  /** in a history: the day the sensor it was done on came out; from then on it doesn't count (D:SWAP) */
  sensor_removed_on?: string | null
  created_by: string
  created_at: string
  updated_by: string | null
  updated_at: string | null
}

export interface CalibrationDraft {
  component_id: number
  date: string
  performed_by: string
  certificate: string | null
  /** give a next due date, or an interval in months from the calibration date */
  next_due: string | null
  interval_months: number | null
  /** empty while the certificate is pending */
  validated_on: string | null
  /** needs the validation date */
  result: CalibrationResult | null
  notes: string | null
  /** R3.7: the part calibrated, one of the sensor's installed parts; null for the sensor as a whole */
  part_id: number | null
}

/** The same calibration for several components (D:LAIK): all are recorded, or none */
export type CalibrationsDraft = Omit<CalibrationDraft, 'component_id' | 'part_id'> & {
  component_ids: number[]
}

/** The results of certificates validated on the same day: all are saved, or none */
export interface ResultsDraft {
  validated_on: string
  /** one number for all of them; null keeps each one's own */
  certificate: string | null
  results: { id: number; result: CalibrationResult }[]
}

/** What the public site pages show about the station, its sites and its sensors (FR-REG-004/005). */
export interface Assets {
  station: StationMeta
  sites: { slug: string; meta: SiteMeta }[]
  components: {
    site: string
    type: string
    meta: ComponentMeta
    /** for everyone: calibrated or not, by the rule of laik operasi; null without a record (D:LAIK) */
    calibrated: boolean | null
    /** signed-in users only (D:LAIK) */
    calibration?: CalibrationSummary
    /** R3.7: installed parts (serial and part numbers for signed-in users only) */
    parts: Part[]
  }[]
  /** signed-in users only (D:LAIK) */
  due_soon_days?: number
}

/** One change that moved a component's figures in a period (FR-AUD-003), from the audit log. */
export interface TraceEvent {
  id: number
  time: string
  actor: string | null
  action: string
  entity_type: string | null
  entity_id: string | null
  /** what changed, ready to show: dates, reasons, fields */
  detail: Record<string, unknown>
}

// ---------------------------------------------------------------- manual flags (R2.3, FR-DQ-006/007)

export const FLAG_REASONS = ['sensor_fault', 'maintenance', 'calibration', 'environmental', 'other'] as const
export type FlagReason = (typeof FLAG_REASONS)[number]

/** What everyone may see about a flag: its time range and reason. */
export interface FlagRef {
  id: number
  reason: FlagReason
}

/** A flag as charts and the minute view show it. Note and author are for signed-in users only. */
export interface Flag extends FlagRef {
  start: string
  /** exclusive; null while the mark is still running */
  end: string | null
  components: { site: string; type: string }[]
  note?: string
  created_by?: string
  created_at?: string
}

/** A flag in the Admin list, with its components' ids and its history. */
export interface FlagRow extends Flag {
  component_ids: number[]
  note: string
  created_by: string
  created_at: string
  updated_by: string | null
  updated_at: string | null
  removed_by: string | null
  removed_at: string | null
}

export interface FlagDraft {
  system: string
  component_ids: number[]
  start: string
  end: string | null
  reason: FlagReason
  note: string
}

/** What a flag would change, per component: minutes in the range that are valid now and would count as lost. */
export interface FlagPreview {
  start: string
  end: string
  components: {
    id: number
    site: string
    type: string
    /** expected minutes inside the range */
    minutes: number
    /** valid now and lost once flagged: the drop in the component's valid minutes */
    lost: number
    /** already lost for another reason (no data, field missing, another flag) */
    already: number
  }[]
  /** UTC days whose figures will be recalculated */
  days: { from: string; to: string } | null
}

export interface FlagChange {
  flag: FlagRow
  job: JobRow | null
}

// ---------------------------------------------------------------- rules and detections (R2.4, FR-DQ-001..005)

export const RULE_TYPES = ['range', 'step', 'stuck', 'spike', 'spatial'] as const
export type RuleType = (typeof RULE_TYPES)[number]

/**
 * range: min/max · step: max_change (+ window in minutes) · stuck: minutes (+ values to ignore, + a second field) ·
 * spike: max_change, back · spatial: max_diff, minutes (+ drift)
 */
export interface RuleParams {
  min?: number | null
  max?: number | null
  minutes?: number
  ignore?: number[]
  max_change?: number
  window?: number
  /** stuck: a second field that must be unchanged in the same minutes */
  with?: string
  /** spike: back within this many minutes */
  back?: number
  /** spatial: the largest normal difference from the middle value of the sites */
  max_diff?: number
  /** spatial: a daily average beyond this, three days running, warns of drift (FR-DQ-009) */
  drift?: number
}

export interface Rule {
  id: number
  component_type: string
  field: string
  /** null: every site with this component type; a slug: only there, replacing the type-wide rule of this type */
  site: string | null
  type: RuleType
  params: RuleParams
  enabled: boolean
  /** proposed from history and never approved: stays off until an Admin turns it on (OPEN-08) */
  proposed: boolean
  version: number
  changed_by: string
  changed_at: string
  /** the field decides availability: a confirmed detection invalidates the component (FR-DQ-005) */
  mandatory: boolean
  suspects: number
  /** detections of any status this rule ever raised: a rule with none may be deleted */
  detections: number
}

export interface RuleVersion {
  version: number
  params: RuleParams
  enabled: boolean
  site: string | null
  created_by: string
  created_at: string
}

export interface RuleDraft {
  system: string
  component_type: string
  field: string
  site: string | null
  type: RuleType
  params: RuleParams
  enabled: boolean
}

/** One rule of a station's agreed list beside the stored one (FR-DQ-010). */
export interface AgreedRule {
  component_type: string
  field: string
  site: string | null
  type: RuleType
  params: RuleParams
  /** on: to turn on; limit: on already, gets the agreed value; none: on with it; kept: an Admin's later decision */
  action: 'on' | 'limit' | 'none' | 'kept'
  /** the values it has now, when they differ */
  old: RuleParams | null
}

/** What the waiting rules would raise over the history, sensor by sensor. */
export interface AgreedCount {
  from: string
  to: string
  sensors: {
    component_type: string
    rules: { field: string; type: RuleType; site: string | null; suspects: number; withdrawn: number }[]
    /** suspects by the UTC day they start on */
    days: [string, number][]
    /** unavailable if every suspect were confirmed */
    minutes: number
  }[]
}

export interface AgreedRules {
  system: string
  agreed_on: string
  from: string
  to: string
  /** names the state of the rules; a count holds for one */
  key: string
  rules: AgreedRule[]
  count: JobRow | null
  result: AgreedCount | null
  /** the detection run after turning them on, while it goes */
  run: JobRow | null
}

/** What the history says about a field (OPEN-08), and the starting values proposed from it. */
export interface FieldHistory {
  component_type: string
  field: string
  unit: string | null
  from: string | null
  to: string | null
  /** when the statistics were worked out (stored; refreshed weekly) */
  computed_at?: string
  minutes: number
  /** 0.1 % and 99.9 % of the values, and the extremes */
  p001: number
  p999: number
  min: number
  max: number
  /** longest run of one unchanged value, and the 99th percentile of runs */
  longest_run_minutes: number
  run_p99_minutes: number
  /** largest change between consecutive minutes, and its 99.9th percentile */
  largest_step: number
  step_p999: number
  /** how far each site was from the middle value of the sites; null when fewer than three report the field */
  spatial?: {
    /** the difference the longest stretches are beyond */
    limit: number
    sites: {
      site: string
      p99: number
      largest_day: number | null
      longest_minutes: number
      longest_start: string | null
    }[]
  } | null
  /** no step or spike proposal for fields that jump by nature (direction, rain, light) */
  proposed: Partial<Record<RuleType, RuleParams>>
}

/** What a rule would have raised over a recent period, before saving it. */
export interface RuleDryRun {
  from: string
  to: string
  intervals: number
  minutes: number
  sites: number
  examples: { site: string; start: string; end: string; minutes: number; evidence: Evidence }[]
  /** stretches other rules of the field already raised, and their kinds */
  overlapping?: number
  overlapping_types?: RuleType[]
}

export type DetectionStatus = 'suspect' | 'confirmed' | 'rejected'

/** Why a rule fired, in numbers: the value (range, stuck), the jump (step, spike) or the difference (spatial). */
export interface Evidence {
  value?: number
  low?: number
  high?: number
  change?: number
  /** stuck with a second field: that field's value */
  with_value?: number
  diff?: number
}

/** An AWOS alarm raised on a suspect's sensor, beside it as evidence (FR-DQ-004). */
export interface AlarmNear {
  time: string
  type: AlarmType
  name: string
  message: string
}

export interface DetectionRef {
  id: number
  /** "WS + WD" where a detection marks two fields */
  field: string
  type: RuleType
}

export interface Detection extends DetectionRef {
  site: string
  component: string
  rule_id: number
  rule_version: number
  /** the rule's parameters when it fired (FR-DQ-003): later edits do not change them */
  params: RuleParams
  start: string
  /** exclusive */
  end: string
  minutes: number
  status: DetectionStatus
  mandatory: boolean
  evidence: Evidence
  decided_by?: string | null
  decided_at?: string | null
  note?: string | null
  /** signed-in users: the sensor's alarms from an hour before the stretch until its end; the first ten */
  alarms?: AlarmNear[]
  alarm_count?: number
}

/** Each sensor's daily offset from the other sites over a year (FR-DQ-009). */
export interface SiteDrift {
  system: string
  /** the first and last day of `offsets`; null while there are none */
  from: string | null
  to: string | null
  fields: {
    field: string
    component: string
    unit: string | null
    limit: number
    sites: {
      site: string
      site_code: string
      /** one per day; null: too few compared minutes */
      offsets: (number | null)[]
      latest: { day: string; offset: number } | null
      /** oldest first; the running one has no end */
      drifts: { start: string; end: string | null }[]
      drifting_since: string | null
      calibrations: string[]
    }[]
  }[]
}

export interface DetectionFilter {
  status: DetectionStatus
  site?: string
  component?: string
  field?: string
  type?: RuleType | ''
  from?: string
  to?: string
}

export interface DetectionPage {
  total: number
  counts: Record<DetectionStatus, number>
  detections: Detection[]
}

export interface Decision {
  ids: number[]
  decision: 'confirm' | 'reject'
  note?: string
}

export interface RuleChange {
  rule: Rule
  /** the detection run over the history that the change queued, if any */
  job: JobRow | null
  /** open suspects of the replaced versions that were withdrawn */
  withdrawn: number
}

export interface DecisionResult {
  decided: Detection[]
  job: JobRow | null
}

// ---------------------------------------------------------------- AWOS alarms (R3.1, FR-ING-008, FR-ALM)

export const ALARM_TYPES = ['error', 'warning'] as const
export type AlarmType = (typeof ALARM_TYPES)[number]

/** Where an alarm belongs: one sensor, a site, the whole station, or not assigned yet (E12). */
export type AlarmPlaceKind = 'component' | 'site' | 'station' | 'unmapped'
export interface AlarmPlace {
  kind: AlarmPlaceKind
  /** site slug for "component" and "site" */
  site: string | null
  /** component type for "component" */
  component: string | null
}

/** One change in the AWOS alarm file: raised (active) or cleared, with the AWOS state as reported. */
export interface AlarmEvent {
  id: number
  time: string
  name: string
  type: AlarmType
  /** as reported by the AWOS: "pending" or "acknowledged" */
  state: string
  active: boolean
  /** this change raised the alarm (an active change that is not an acknowledgement) */
  raised: boolean
  message: string
  /** the CDPs whose files had this row */
  cdps: string[]
  place: AlarmPlace
}

/** An alarm whose latest change says it is active (FR-ALM-001). */
export interface ActiveAlarm {
  name: string
  type: AlarmType
  state: string
  message: string
  /** when it was raised (the change that made it active) */
  since: string
  /** its latest change */
  changed: string
  cdps: string[]
  place: AlarmPlace
}

/**
 * The AWOS logs a raise far more reliably than a clear, so an alarm counts as active only while its latest change
 * says active and is at most window_hours old. Older ones are "not_cleared": no clear was logged, but they are
 * probably over, and they are not counted in the Problems panel.
 */
export interface ActiveAlarms {
  window_hours: number
  active: ActiveAlarm[]
  not_cleared: ActiveAlarm[]
}

export interface AlarmFilter {
  /** UTC instants; "to" is exclusive */
  from: string
  to: string
  type?: AlarmType
  /** "site:04", "component:04:RVR", "station" or "unmapped" */
  scope?: string
  name?: string
  /** raised (true) or cleared (false) changes only */
  active?: boolean
  order?: 'asc' | 'desc'
}

export interface AlarmPage {
  total: number
  events: AlarmEvent[]
  /** alarms raised per UTC day in the filtered period, by type */
  per_day: { day: string; error: number; warning: number }[]
}

/** One alarm name and where it is shown (Admin → Alarm mapping). */
export interface AlarmName {
  name: string
  type: AlarmType
  /** latest message text */
  message: string
  place: AlarmPlace
  /** "seed": set from the name's prefix; "admin": changed by an Admin */
  source: 'seed' | 'admin'
  events: number
  last_seen: string
  updated_by: string | null
  updated_at: string | null
}

// ---------------------------------------------------------------- AWOS reports (R3.2, FR-ING-009, FR-RPT)

export const REPORT_TYPES = ['metar', 'metreport', 'taf'] as const
/** metar: METAR and SPECI; metreport: MET REPORT and SPECIAL; taf: TAF and its amendments */
export type ReportType = (typeof REPORT_TYPES)[number]

/** One report as the AWOS issued it (never decoded, FR-RPT-004). */
export interface ReportEntry {
  id: number
  type: ReportType
  /** the report's first word(s): METAR, SPECI, MET REPORT, SPECIAL, TAF, TAF AMD, TAF COR */
  kind: string
  /** when the AWOS logged it (UTC) */
  logged_at: string
  /** the report as issued, up to its "="; a TAF spans several lines */
  text: string
  /** the AWOS's own notes after the report, e.g. why a SPECI was issued */
  notes: string[]
  /** runway in use, from the AWOS's note "(04)" */
  runway: string | null
  /** TAF: the bulletin heading it was sent under, e.g. "FTID32 WIDN 071100" */
  bulletin: string | null
  /** the CDPs whose log has it (CDP2 logs only some reports) */
  cdps: string[]
  /** whether the AWOS handed it to AFTN (R3.12, FR-RPT-005): Viewers and Admins only, absent for the public */
  aftn?: AftnStatus | null
}

/**
 * sent: a CDP filed a message with the same text between 5 min before and 30 min after the report was issued;
 * waiting: no message yet and the report is less than 10 min old; not_sent: none after 10 min; unknown: no CDP shows
 * it sent and the default CDP's AFTN log for that time couldn't be read; not_checked: only another CDP logged the
 * report (AFTN goes out from the default CDP only, D9), and "cdp" names the default CDP.
 */
export type AftnState = 'sent' | 'waiting' | 'not_sent' | 'unknown' | 'not_checked'

export interface AftnStatus {
  state: AftnState
  /** sent: the first message's filing time (UTC, to the minute), CDP and channel ID, e.g. "MCA012" */
  filed_at: string | null
  cdp: string | null
  channel: string | null
  /** messages with this text in the window: 2 when it was sent twice */
  copies: number
  /** sent under the heading of another kind of report, e.g. "SPID32" for a METAR [D:AFTN-D10]; else null */
  wrong_heading?: string | null
}

export type AftnCounts = Record<AftnState, number>

/** The newest reports of each type, newest first. */
export type LatestReports = Record<ReportType, ReportEntry[]>

export interface ReportDay {
  day: string
  type: ReportType
  /** reports of each type that day */
  counts: Record<ReportType, number>
  /** in the order they were logged */
  reports: ReportEntry[]
  /** each type's reports by AFTN state (Viewers and Admins only) */
  aftn?: Record<ReportType, AftnCounts> | null
}

/** One message as a CDP's AFTN log has it (R3.12, FR-ING-015, FR-RPT-006). */
export interface AftnMessage {
  id: number
  cdp: string
  /** e.g. "MCA012": the AWOS's channel ID and number, which usually restart at 001 each day */
  channel: string
  priority: string
  addressees: string[]
  /** filing time as logged, DDHHMM */
  filing: string
  /** the same on the calendar (UTC, to the minute); null when it fits no day near the log's */
  filed_at: string | null
  originator: string
  /** bulletin heading, e.g. "SAID32 WIDNYMYX 280030" */
  heading: string
  /** the heading is another kind of report's, e.g. a METAR under SPID32 [D:AFTN-D10] */
  wrong_heading: boolean
  text: string
  /** the issued report it matches, or null when the AWOS logged no such report */
  report: { id: number; type: ReportType; kind: string; logged_at: string } | null
}

/** A UTC day's AFTN messages, per CDP (Viewers and Admins only). */
export interface AftnDay {
  day: string
  /** the CDP that sends over AFTN (the default CDP); a message from another CDP is a fault [D:AFTN-D9] */
  sender: string
  /** found: false when the CDP has no AFTN log for this day; checked_at: null when its folder was not read for it */
  files: { cdp: string; found: boolean; messages: number; checked_at: string | null }[]
  /** in the order filed */
  messages: AftnMessage[]
}

export interface ReportSearch {
  total: number
  /** newest first */
  reports: ReportEntry[]
}

// ---------------------------------------------------------------- data quality and definitions (R3.3)

/** Minutes lost to one reason: a flag reason, or a detection rule type. */
export interface DqReason {
  kind: 'flag' | 'detection'
  /** FlagReason for a flag, RuleType for a detection */
  reason: string
  minutes: number
  /** flags or confirmed detections behind those minutes */
  count: number
}

export interface DqComponent {
  site: string
  component: string
  flagged_minutes: number
  flags: number
  detection_minutes: number
  detections: number
  /** the component's expected minutes in the period */
  expected: number
  reasons: DqReason[]
}

/** FR-DQ-008: what manual flags and confirmed detections cost a period, as the outage list counts it. */
export interface DataQualitySummary {
  system: string
  period: OutagesResponse['period']
  definitions_version: string
  flagged_minutes: number
  flags: number
  detection_minutes: number
  detections: number
  /** suspect detections waiting for review: signed-in users only, null for the public (D7) */
  pending_suspects: number | null
  /** components with any flagged or detection minute, most first */
  components: DqComponent[]
  reasons: DqReason[]
}

/** FR-KPI-010: the version of the KPI definitions in force (exports and the monthly report carry it). */
export interface Definitions {
  version: string
  /** the first day it applies to */
  effective_from: string
  /** where the definitions are written down */
  source: string
}

// ---- the station's networks (FR-NET) ----------------------------------------------------------------
export type NetPeriod = '24h' | '7d' | '30d'
export type NetLineCode = 'lan' | 'wlan' | 'intranet'
export type NetCause = 'link' | 'router' | 'provider' | 'server'
/** none: never measured (intranet: no server chosen yet); unknown: no check in the last minutes */
export type NetState = 'up' | 'down' | 'unknown' | 'none'

export interface NetRun {
  kind: 'down' | 'off'
  from: string
  to: string
  cause: NetCause | null
}

export interface NetSpeed {
  slot_minutes: number
  slots: ({ down: number | null; up: number | null; tests: number; failed: number } | null)[]
  median: { down: number | null; up: number | null } | null
  last: { time: string; down: number | null; up: number | null; failed: string | null } | null
}

export interface NetLine {
  line: NetLineCode
  state: NetState
  since: string | null
  /** false: no change was ever seen, so `since` is only when measuring began */
  since_exact: boolean
  cause: NetCause | null
  delay_ms: number | null
  /** from the 10th to the 90th percentile of the last 7 days */
  usual_ms: [number, number] | null
  names_ok: boolean | null
  measured: number
  up: number
  runs: NetRun[]
  delays: (number | null)[]
  days?: { day: string; measured: number; up: number }[]
  /** which line it leaves the station through (FR-NET-003); no address, ever */
  exit: {
    now: 'usual' | 'other_line' | 'other'
    since: string | null
    other_line: number
    other: number
    shared: boolean
  } | null
  speed: NetSpeed | null
}

export interface NetEvent {
  kind: 'down' | 'off' | 'exit' | 'aftn'
  line: NetLineCode | null
  from: string
  to: string | null
  minutes: number
  cause?: NetCause | null
  through?: 'other_line' | 'other'
  reports?: number
}

export interface NetAftn {
  system: string
  sender: string
  state: 'sending' | 'stopped' | 'unknown'
  since: string | null
  last: string | null
  next: string | null
  sent: number
  not_sent: number
  unknown: number
  slot_minutes: number
  slots: { sent: number; not_sent: number; unknown: number }[]
  missed: { at: string; type: string }[]
  runs: { from: string; to: string | null; reports: number }[]
  alarm_since: string | null
}

export interface NetworkResponse {
  as_of: string
  period: NetPeriod
  from: string
  to: string
  measuring_since: string | null
  lines: NetLine[]
  aftn: NetAftn | null
  events: NetEvent[]
  events_total: number
}

// ---- the AWOS's own network, seen from inside it (FR-NET-006) ---------------------------------------
/** self: it didn't answer; before: cut off with a device on the way to it; all: nothing answered, so the computer that
 *  checks lost its own connection */
export type AwosCause = 'self' | 'before' | 'all'
export interface AwosRun {
  kind: AwosCause | 'off'
  from: string
  to: string
  /** the device that took it along */
  before: number | null
}
export interface AwosDevice {
  /** the equipment's */
  id: number
  name: string
  icon: TopoIcon
  cdp: string | null
  /** pinged by the computer inside, or known from SIMOLA's own Tailscale */
  via: 'computer' | 'tailscale'
  /** false: it may be switched off, and raises no problem */
  alert: boolean
  /** where the drawing puts it */
  area: string | null
  /** the device that receives the last radio link on the way to it */
  group: number | null
  /** how the last piece of the way goes */
  over: 'cable' | 'wireless'
  /** checked devices on every way to it, the nearest to the computer first */
  before: number[]
  /** unknown: no check in the last minutes; none: never measured */
  state: 'up' | AwosCause | 'unknown' | 'none'
  since: string | null
  cut_by: number | null
  delay_ms: number | null
  usual_ms: [number, number] | null
  measured: number
  up: number
  runs: AwosRun[]
  days?: { day: string; measured: number; up: number }[]
}
export interface AwosNet {
  system: string
  from: string
  to: string
  measuring_since: string | null
  /** null: nothing here is checked from inside */
  computer: { id: number; name: string; state: 'none' | 'reporting' | 'silent'; since: string | null } | null
  devices: AwosDevice[]
  /** how SIMOLA itself sees the CDPs that are checked from inside as well */
  cdps: { id: number; code: string; simola: 'data' | 'answers' | 'lost' | 'unknown' | null }[]
}
export interface AwosNetResponse {
  as_of: string
  period: NetPeriod
  systems: AwosNet[]
}

/** Pictures of a system's own web page (FR-PIC), for signed-in users. */
export type PictureState = 'ok' | 'late' | 'old' | 'no_answer'
export interface PictureLatest {
  state: PictureState
  tried_at: string
  /** null: there has never been a picture */
  taken_at: string | null
  /** the time the page itself showed */
  shown_at: string | null
  cdp: string | null
}
export interface PictureDay {
  day: string
  taken_at: string
  cdp: string | null
}
export interface Pictures {
  generated_at: string
  every_min: number
  latest: PictureLatest | null
  days: PictureDay[]
  /** sensors marked as broken with no end in sight: what the page shows of them can't be used */
  broken: { component: string; site: string; since: string }[]
}
