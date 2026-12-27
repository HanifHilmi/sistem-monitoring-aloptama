// The daily values (FR-DSH-014, D:DIGI-D11, D:DIGI-D12, D:DIGI-P9): strips on the availability grid's columns, and a
// card for the day pointed at or selected, with its values, the server's own figures where a restart made them
// differ, its gaps, and what was left out or isn't available. The sample has no minutes confirmed as bad, so the API's
// answers are given here: 1 November 2026 with the thermohygrometer's fault (01:07–02:07 UTC) and two flags, and days
// as the backend gives them.
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import type { DailyValuesDay, MatrixBucket } from '@/api/types'
import { i18n } from '@/i18n'
import AwsDailyValues from './AwsDailyValues.vue'

const plain: DailyValuesDay = {
  day: '2025-07-10',
  values: { rain: 0, evaporation: 4.4, sunshine: 9.77, radiation: 1849.48, tmax: 32, tmin: 25.1 },
  server: { rain: 0, evaporation: 0, sunshine: 9.78, radiation: 1849.04, tmax: 32, tmin: 25.1 },
  stops: [],
  restarts: [],
  minutes: 1440,
  expected: 1440,
  over: true,
  closed: true,
  left_out: {},
  not_available: {},
}
const flagged: DailyValuesDay = {
  ...plain,
  day: '2026-11-01',
  values: { rain: null, evaporation: null, sunshine: 9.4, radiation: 1644.87, tmax: 31.7, tmin: 24.1 },
  left_out: { temperature: 61, solar: 1 },
  not_available: {
    rain: { reason: 'bad_minutes', minutes: 30 },
    evaporation: { reason: 'bad_minutes', minutes: 30 },
  },
}

const DAY = 86_400_000
const next = (day: string) =>
  new Date(new Date(`${day}T00:00:00Z`).getTime() + DAY).toISOString().slice(0, 10)

/** The days' own period (first day to last), unless one is given, as the grid's columns would be. */
async function render(
  locale: 'en' | 'id',
  days: DailyValuesDay[],
  grid?: { from: string; to: string; bucket: MatrixBucket; buckets: { start: string; end: string }[] },
) {
  i18n.global.locale.value = locale
  const sorted = days.map((d) => d.day).sort()
  const from = grid?.from ?? sorted[0]!
  const to = grid?.to ?? next(sorted[sorted.length - 1]!)
  const period = { from: `${from}T00:00:00Z`, to: `${to}T00:00:00Z` }
  vi.spyOn(api, 'daily').mockResolvedValue({ system: 'DIGI-AWS', ...period, days })
  const w = mount(AwsDailyValues, {
    props: {
      code: 'DIGI-AWS',
      from: new Date(period.from),
      to: new Date(period.to),
      bucket: grid?.bucket,
      buckets: grid?.buckets,
    },
    global: { plugins: [i18n] },
  })
  await flushPromises()
  return w
}
type W = Awaited<ReturnType<typeof render>>
/** a value and its unit, as read out (two spans) */
const value = (w: W, key: string) =>
  w
    .get(`[data-testid="daily-stat-${key}"] dd`)
    .findAll('span')
    .map((s) => s.text())
    .join(' ')
const note = (w: W, key: string) => {
  const dd = w.findAll(`[data-testid="daily-stat-${key}"] dd`)
  return dd.length > 1 ? dd[1]!.text() : ''
}
const notes = (w: W) => w.findAll('[data-testid="daily-card"] li').map((l) => l.text())
const title = (w: W) => w.get('[data-testid="daily-card"] p').text().replace(/\s+/g, ' ')

afterEach(() => vi.restoreAllMocks())

describe('AWS daily values: the strips', () => {
  it('has one column per day of the period, on the grid shared with the availability grid', async () => {
    const w = await render('en', [plain, { ...plain, day: '2025-07-12' }])
    const grid = w.get('.day-grid')
    expect(grid.attributes('style')).toContain('--n: 3')
    expect(w.findAll('[data-testid="daily-col"]').map((c) => c.text())).toEqual(['10', '11', '12'])
    expect(w.find('table').exists()).toBe(false)
  })

  it("shows the period's figures: rain in total, the extremes of temperature, the rest per day", async () => {
    const w = await render('en', [
      plain,
      { ...plain, day: '2025-07-11', values: { ...plain.values, rain: 12.4, tmax: 33.5, sunshine: 5.23 } },
    ])
    expect(w.get('[data-testid="daily-period-rain"]').text()).toBe('12.4')
    const temps = w.get('[data-testid="daily-period-temperature"]').findAll('span')
    expect(temps.map((s) => s.text())).toEqual(['33.5', '25.1'])
    expect(w.get('[data-testid="daily-period-sunshine"]').text()).toBe('7.5')
  })
})

describe('AWS daily values: the card', () => {
  it('reads out the latest day, with its values and minutes, and no note on an ordinary day', async () => {
    const w = await render('en', [plain])
    expect(title(w)).toBe('Thursday, 10 July 2025')
    expect(value(w, 'rain')).toBe('0.0 mm')
    expect(value(w, 'radiation')).toBe('1,849 J/cm²')
    expect(w.get('[data-testid="daily-card"]').text()).toContain('1,440 / 1,440 minutes')
    expect(notes(w)).toEqual([])
    for (const id of ['daily-restart', 'daily-gap', 'daily-pan'])
      expect(w.find(`[data-testid="${id}"]`).exists()).toBe(false)
  })

  it('keeps a selected day, and shows the one pointed at while it is pointed at', async () => {
    const w = await render('en', [
      plain,
      { ...plain, day: '2025-07-12', values: { ...plain.values, rain: 3 } },
    ])
    expect(value(w, 'rain')).toBe('3.0 mm') // the latest
    const cols = w.findAll('[data-testid="daily-col"]')
    await cols[0]!.trigger('click')
    expect(cols[0]!.attributes('aria-pressed')).toBe('true')
    expect(title(w)).toContain('10 July 2025')
    await cols[2]!.trigger('mouseenter')
    expect(value(w, 'rain')).toBe('3.0 mm')
    await w.get('.day-grid').element.parentElement!.dispatchEvent(new MouseEvent('mouseleave'))
    await flushPromises()
    expect(title(w)).toContain('10 July 2025')
  })

  it('says "so far" only for a day that has not ended', async () => {
    const first = await render('en', [{ ...plain, day: '2024-08-08', expected: 1297, minutes: 1283 }])
    expect(title(first)).not.toContain('so far')
    const today = await render('en', [{ ...plain, expected: 600, minutes: 600, over: false }])
    expect(title(today)).toContain('so far')
  })
})

describe('AWS daily values: minutes confirmed as bad', () => {
  it('shows n/a for rain and evaporation, and how many minutes were left out of the others', async () => {
    const w = await render('en', [flagged])
    expect(value(w, 'rain')).toBe('n/a')
    expect(note(w, 'rain')).toBe('Not available: 30 minutes confirmed as bad')
    expect(value(w, 'tmin')).toBe('24.1 °C') // without the fault
    expect(notes(w)).toEqual([
      '61 minutes confirmed as bad left out of the temperatures.',
      '1 minute confirmed as bad left out of Sunshine and Radiation.',
    ])
    const band = w.get('[data-testid="daily-all-na-rain"]')
    expect(band.text()).toBe('Not available: 30 minutes confirmed as bad')
    expect(band.classes()).toContain('hatch-warn')
    expect(w.find('[data-testid="daily-pan"]').exists()).toBe(false) // flagged, not the pan
  })

  it('says it in Indonesian, with the value names in English', async () => {
    const w = await render('id', [flagged])
    expect(w.get('[data-testid="daily-stat-rain"] dt').text()).toBe('Rain')
    expect(note(w, 'rain')).toBe('Tidak tersedia: 30 menit dikonfirmasi buruk')
    expect(notes(w)[0]).toBe('61 menit yang dikonfirmasi buruk tidak dihitung pada suhu.')
  })
})

describe('AWS daily values: the server and the pan', () => {
  it('says where the rows stop, without claiming a restart', async () => {
    const stops = [
      { from: '04:43', to: '04:49', minutes: 6 },
      { from: '06:39', to: '06:47', minutes: 8 },
    ]
    const w = await render('en', [{ ...plain, stops, minutes: 1426 }])
    expect(notes(w)).toEqual(['No data 04:43–04:49, 06:39–06:47 UTC.'])
    expect(w.find('[data-testid="daily-gap"]').exists()).toBe(true)
    expect(w.find('[data-testid="daily-restart"]').exists()).toBe(false)
  })

  it("shows the server's own figures under the values a restart made them differ from", async () => {
    // 20 September 2024: no gap, the server's rain is right and its other figures aren't
    const server = { rain: 0, evaporation: 0, sunshine: 0, radiation: 8.28, tmax: 27.7, tmin: 25.1 }
    const w = await render('en', [{ ...plain, server, restarts: ['14:21'] }])
    expect(note(w, 'tmax')).toBe('server: 27.7 °C')
    expect(note(w, 'sunshine')).toBe('server: 0.0 h')
    expect(note(w, 'radiation')).toBe('server: 8 J/cm²')
    expect(note(w, 'rain')).toBe('')
    expect(notes(w)).toEqual([
      "The server's own daily values started again at 14:21 UTC; its own figures are shown under the values they differ from.",
    ])
    expect(w.find('[data-testid="daily-restart"]').exists()).toBe(true)
    const many = await render('id', [{ ...plain, server, restarts: ['10:53', '15:42', '21:52'] }])
    expect(notes(many)[0]).toContain('mulai lagi 3 kali, terakhir pada 21:52 UTC')
    expect(note(many, 'tmax')).toBe('server: 27,7 °C')
  })

  it('says nothing about a restart that changed no figure', async () => {
    const w = await render('en', [{ ...plain, restarts: ['00:45'] }])
    expect(w.find('[data-testid="daily-restart"]').exists()).toBe(false)
    expect(notes(w)).toEqual([])
  })

  it('says once why evaporation is missing: across the strip when no day has one, else under the strips', async () => {
    const no = (day: string, reason: 'pan_low' | 'pan_full'): DailyValuesDay => ({
      ...plain,
      day,
      values: { ...plain.values, evaporation: null },
      not_available: { evaporation: { reason } },
    })
    const days = [no('2026-12-10', 'pan_low'), no('2026-12-09', 'pan_low'), no('2026-12-04', 'pan_full')]
    const said = 'Evaporation is not available (n/a) on 3 days: pan nearly empty (2), pan full (1).'
    const w = await render('en', days)
    expect(w.get('[data-testid="daily-all-na-evaporation"]').text()).toBe(said)
    expect(w.find('[data-testid="daily-pan"]').exists()).toBe(false)
    expect(note(w, 'evaporation')).toBe('pan nearly empty') // 10 December

    const some = await render('en', [...days, { ...plain, day: '2026-12-05' }])
    expect(some.find('[data-testid="daily-all-na-evaporation"]').exists()).toBe(false)
    expect(some.findAll('.hatch').length).toBeGreaterThanOrEqual(3)
    expect(some.get('[data-testid="daily-pan"]').text()).toBe(said)
  })
})

describe("AWS daily values: the grid's weeks and months", () => {
  it('adds up the minutes confirmed as bad when a whole month has no value', async () => {
    const bad = (day: string, minutes: number): DailyValuesDay => ({
      ...plain,
      day,
      values: { ...plain.values, evaporation: null },
      not_available: { evaporation: { reason: 'bad_minutes', minutes } },
    })
    const w = await render('en', [bad('2026-12-01', 1440), bad('2026-12-02', 900)], {
      from: '2026-11-01',
      to: '2027-01-01',
      bucket: 'month',
      buckets: [
        { start: '2026-11-01', end: '2026-12-01' },
        { start: '2026-12-01', end: '2027-01-01' },
      ],
    })
    await w.findAll('[data-testid="daily-col"]')[1]!.trigger('click')
    expect(note(w, 'evaporation')).toBe('Not available: 2,340 minutes confirmed as bad')
  })

  it('sums the rain, keeps the extremes, averages the rest, and lists the days with gaps or restarts', async () => {
    const server = { ...plain.server, sunshine: 0 }
    const days: DailyValuesDay[] = [
      { ...plain, day: '2025-03-02', values: { ...plain.values, rain: 5, tmax: 33, sunshine: 9 } },
      {
        ...plain,
        day: '2025-03-13',
        values: { ...plain.values, rain: 1.6, tmin: 22.4, sunshine: 8 },
        stops: [{ from: '20:40', to: '20:45', minutes: 5 }],
        restarts: ['20:45'],
        server,
        minutes: 1435,
      },
      { ...plain, day: '2025-04-01', values: { ...plain.values, rain: 2 } },
    ]
    const w = await render('en', days, {
      from: '2025-01-01',
      to: '2026-01-01',
      bucket: 'month',
      buckets: ['01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12'].map((m, i, all) => ({
        start: `2025-${m}-01`,
        end: i === 11 ? '2026-01-01' : `2025-${all[i + 1]}-01`,
      })),
    })
    expect(w.findAll('[data-testid="daily-col"]').map((c) => c.text())).toEqual([
      'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
    ]) // prettier-ignore
    await w.findAll('[data-testid="daily-col"]')[2]!.trigger('click')
    expect(title(w)).toContain('March 2025')
    expect(value(w, 'rain')).toBe('6.6 mm')
    expect(w.get('[data-testid="daily-stat-rain"] dt').text()).toBe('Rain · total')
    expect(value(w, 'tmax')).toBe('33.0 °C')
    expect(value(w, 'tmin')).toBe('22.4 °C')
    expect(value(w, 'sunshine')).toBe('8.5 h')
    expect(w.get('[data-testid="daily-card"]').text()).toContain('2,875 / 2,880 minutes')
    expect(notes(w)).toEqual([
      'Data gaps on 13 Mar.',
      'Server restarts that changed its own figures on 13 Mar.',
    ])
  })

  it("draws days until the grid has this period's columns", async () => {
    const w = await render('en', [plain], {
      from: '2025-07-10',
      to: '2025-07-11',
      bucket: 'month',
      buckets: [{ start: '2025-06-01', end: '2025-07-01' }], // the last period's, still loading
    })
    expect(w.findAll('[data-testid="daily-col"]').map((c) => c.text())).toEqual(['10'])
  })
})
