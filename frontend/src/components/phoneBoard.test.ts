// The board on phones (UX-006): which rows fold away, and what a row's calendar says.
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import type { MatrixCell, MatrixResponse, MatrixRow, SystemInfo } from '@/api/types'
import { i18n } from '@/i18n'
import MatrixPhone from './MatrixPhone.vue'
import RowCalendar from './RowCalendar.vue'

const cell = (missing: number | null, expected = 1440): MatrixCell =>
  missing === null
    ? { pct: null, valid: 0, expected: 0, missing: 0 }
    : { pct: (100 * (expected - missing)) / expected, valid: expected - missing, expected, missing }
const part = (type: string, missing: (number | null)[]): MatrixRow => {
  const known = missing.filter((m): m is number => m !== null)
  return {
    key: `component:04:${type}`,
    kind: 'component',
    site: '04',
    type,
    cells: missing.map((m) => cell(m)),
    total: known.length
      ? cell(
          known.reduce((a, b) => a + b, 0),
          1440 * known.length,
        )
      : cell(null),
  } as MatrixRow
}
const matrix = (rows: MatrixRow[], first = '2026-11-01'): MatrixResponse => {
  const day = (i: number) =>
    new Date(Date.parse(`${first}T00:00:00Z`) + i * 86_400_000).toISOString().slice(0, 10)
  return {
    bucket: 'day',
    buckets: rows[0]!.cells.map((_, i) => ({ start: day(i), end: day(i + 1) })),
    rows,
  } as unknown as MatrixResponse
}
const names = {
  ATRH: 'Air Temperature & Humidity',
  BARO: 'Barometer',
  ANEM: 'Anemometer',
  RAIN: 'Rain Gauge',
}
const info = {
  code: 'WIDN-CAT3',
  sites: [
    {
      slug: '04',
      name: { id: 'Runway 04', en: 'Runway 04' },
      components: Object.entries(names).map(([type, n]) => ({ type, name: { id: n, en: n } })),
    },
  ],
} as unknown as SystemInfo

beforeEach(() => {
  setActivePinia(createPinia())
  i18n.global.locale.value = 'en'
})

describe('MatrixPhone', () => {
  const render = (rows: MatrixRow[]) =>
    mount(MatrixPhone, { props: { matrix: matrix(rows), info }, global: { plugins: [i18n] } })
  const labels = (w: ReturnType<typeof render>) =>
    w.findAll('[data-testid="phone-row"]').map((b) => b.attributes('aria-label'))

  it('folds the components at 99 % or better into one line, and shows the others by their full name', async () => {
    const w = render([part('ATRH', [0, 5]), part('BARO', [300, 0]), part('ANEM', [0, 0])])
    expect(labels(w)).toEqual(['Barometer: 89.58 %, 300 min lost'])
    const quiet = w.get('[data-testid="phone-quiet"]')
    expect(quiet.text()).toContain('≥ 99 %')
    await quiet.trigger('click')
    expect(labels(w)).toHaveLength(3)
  })

  it('never folds away a component without a figure as if it did well', () => {
    const w = render([part('ATRH', [0, 0]), part('RAIN', [null, null])])
    expect(labels(w)).toEqual(['Rain Gauge: no data'])
    expect(w.get('[data-testid="phone-quiet"]').text()).toContain('1 other component, without a lost minute')
  })
})

describe('RowCalendar', () => {
  const render = (m: MatrixResponse) =>
    mount(RowCalendar, {
      props: { matrix: m, row: m.rows[0]!, colLabel: (i: number) => m.buckets[i]!.start },
      global: { plugins: [i18n] },
    })
  const texts = (w: ReturnType<typeof render>) => w.findAll('button').map((b) => b.text())

  it('starts on the right weekday and gives the minutes lost', () => {
    const w = render(matrix([part('BARO', [0, 1076, null])])) // 1 November 2026 is a Sunday
    expect(w.findAll('span[data-blank]')).toHaveLength(6)
    expect(texts(w)).toEqual(['1', '21,076', '3'])
    expect(w.findAll('button')[1]!.attributes('aria-label')).toBe('2026-11-02 · 1,076 min lost')
    expect(w.findAll('button')[2]!.attributes('disabled')).toBeDefined()
  })

  it('names the month where it changes', () => {
    expect(texts(render(matrix([part('BARO', [0, 0, 0])], '2026-11-30')))).toEqual(['30 Nov', '1 Dec', '2'])
  })
})
