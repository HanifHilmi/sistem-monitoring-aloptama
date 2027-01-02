// U9 (PRD §15.7): every text exists in both languages. A key missing in one language, an empty text, a different
// set of placeholders, or an Indonesian text left in English fails here, before a screen shows it.
import { describe, expect, it } from 'vitest'
import en from './en.json'
import id from './id.json'

type Tree = { [k: string]: string | string[] | Tree }

function flat(tree: Tree, prefix = ''): Record<string, string> {
  const out: Record<string, string> = {}
  for (const [k, v] of Object.entries(tree)) {
    const key = prefix ? `${prefix}.${k}` : k
    if (typeof v === 'string') out[key] = v
    else if (Array.isArray(v)) v.forEach((x, i) => (out[`${key}[${i}]`] = x))
    else Object.assign(out, flat(v, key))
  }
  return out
}
const EN = flat(en as Tree)
const ID = flat(id as Tree)
const placeholders = (s: string) => [...new Set(s.match(/\{\w+\}/g) ?? [])].sort()

/**
 * Texts that read the same in both languages: names, units, abbreviations and words Indonesian uses as they are.
 * A new entry here is a decision that the English word is also the Indonesian one.
 */
const SAME_IN_BOTH = new Set([
  'nav.menu',
  'keys.environment.staging',
  'daily.notAvailable', // "n/a" in a number column, both languages
  'nav.upcoming.awsDigi',
  'nav.upcoming.awsArg',
  'kpi.sla',
  'kpi.ola',
  'kpi.slaShort',
  'kpi.olaShort',
  'aws.kpi.slaShort',
  'day.code.v',
  'live.components',
  'problems.severity.minor',
  'problems.severity.info',
  'status.valid',
  'topology.status.online', // as Tailscale says it, in both languages
  'topology.status.offline',
  'topology.inside.online',
  'awosNet.simola.data',
  'sensor.min',
  'health.database',
  'overview.normal',
  'overview.reportCard.pdf',
  'sky.ofTime',
  'role.admin',
  'admin.title',
  'users.status',
  'day.lanes.total', // UX-013: the lane's total, as "Total" in both languages
  'users.email',
  'audit.entity.alarm',
  'audit.fieldName.email',
  'audit.fieldName.filter',
  'audit.fieldName.status',
  'audit.fieldName.model',
  'jobs.statusLabel',
  'jobs.log',
  'rules.form.min',
  'review.statusLabel',
  'calibration.status.label',
  'records.meta.model',
  'records.sn',
  'records.place.elevationShort',
  'alarms.type.error',
  'alarms.filter.sensor',
  'reports.type.metar',
  'reports.type.metreport',
  'reports.type.taf',
  'reports.runway',
  'definitions.kpi.ola.name',
  'exports.col.missing_min',
  // Names and aviation terms the Indonesian screens keep in English (Product Owner, 2026-11-13). Sensor, parameter,
  // site and system names come from the registry, where they also read the same in both languages.
  'nav.upcoming.cat1',
  'sensor.windRose',
  'sky.obscured',
  'sky.obscuredShare',
  'wx.title',
  'wx.light',
  'wx.heavy',
  'wx.tpl',
  'wx.nearby',
  'wx.with',
  'wx.and',
  'ltg.title',
  // R3.7 sensor parts: "Part" is the technicians' word in both languages
  'records.pn',
  'parts.role',
  // supporting equipment (FR-REG-008): the place that is no site
  'equipment.server',
  'audit.fieldName.part',
  'audit.fieldName.firmware',
  // R3.12 AFTN check: AFTN and "Channel ID" are the AWOS's own terms
  'reports.tab.aftn',
  'reports.aftn.sent',
  'reports.aftn.channel',
  // AWS Digi: parameter names stay in English (FR-L10N-001); "Server" reads the same in both languages
  'daily.rain',
  'daily.tmax',
  'daily.tmin',
  'daily.evaporation',
  'daily.sunshine',
  'daily.radiation',
  'aws.server',
  'daily.temperature',
  'daily.server',
  'daily.serverFigure', // "server: 25,0 °C"
  'daily.caption.total',
  'daily.short.rain',
  'daily.short.temperature',
  'daily.short.evaporation',
  'daily.short.sunshine',
  'daily.short.radiation',
  // The topology (FR-REG-010): the technicians' own words for the equipment
  'topology.asDiagram',
  'topology.status.valid',
  'topology.line.wireless',
  'topology.line.serial',
  'topology.line.radio',
  'topology.area',
  'topology.runway',
  'topology.palette.hub',
  'topology.palette.radio',
  'topology.palette.pc',
  'topology.palette.cloud',
  'topology.palette.area',
  'topology.new.cloud',
  'topology.icon.server',
  'topology.icon.pc',
  'topology.icon.hub',
  'topology.icon.radio',
  'topology.icon.ap',
  'topology.icon.cloud',
  'topology.icon.ups',
  'topology.icon.sensor',
  'topology.icon.aftn',
  // The station's networks (FR-NET): the lines' names, "Router" and a range of per cent
  'network.map.router',
  'network.event.lan',
  'network.event.wlan',
  'network.event.off',
  'network.legend.warn',
  // The wall screen (FR-DSH-015)
  'wall.normal',
  'wall.lan',
  'wall.wlan',
  'wall.intranet',
  'wall.aftn',
])

/** METAR weather words and cloud amounts: kept in English as a group, like the codes they decode. */
const AVIATION_TERMS = /^(wx\.d\.|wx\.p\.|wx\.row\.(?!other$)|sky\.cover\.)/
const keptInEnglish = (k: string) => SAME_IN_BOTH.has(k) || AVIATION_TERMS.test(k)

describe('texts in both languages (U9)', () => {
  it('has the same keys in English and Indonesian', () => {
    expect(Object.keys(ID).filter((k) => !(k in EN))).toEqual([])
    expect(Object.keys(EN).filter((k) => !(k in ID))).toEqual([])
  })

  it('has no empty text', () => {
    expect(Object.entries({ ...EN, ...ID }).filter(([, v]) => !v.trim())).toEqual([])
  })

  it('uses the same placeholders in both languages', () => {
    const differ = Object.keys(EN).filter(
      (k) => JSON.stringify(placeholders(EN[k]!)) !== JSON.stringify(placeholders(ID[k] ?? '')),
    )
    expect(differ).toEqual([])
  })

  it('has no Indonesian text left in English, except the listed ones', () => {
    const same = Object.keys(EN).filter((k) => EN[k] === ID[k])
    expect(same.filter((k) => !keptInEnglish(k))).toEqual([])
    // and the list holds no key that has since been translated
    expect([...SAME_IN_BOTH].filter((k) => EN[k] !== ID[k])).toEqual([])
    expect(Object.keys(EN).filter((k) => AVIATION_TERMS.test(k) && EN[k] !== ID[k])).toEqual([])
  })
})
