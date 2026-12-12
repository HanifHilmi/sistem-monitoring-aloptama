// The daily table's notes for minutes confirmed as bad (FR-DSH-014, D:DIGI-D11, D:DIGI-P9): the sample has none, so
// the API's answer is given here: 1 November 2026 with the thermohygrometer's fault (01:07–02:07 UTC) confirmed, and a
// rain gauge flag that makes the day's rain not available.
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import type { DailyValuesResponse } from '@/api/types'
import { i18n } from '@/i18n'
import AwsDailyValues from './AwsDailyValues.vue'

const answer: DailyValuesResponse = {
  system: 'DIGI-AWS',
  from: '2026-11-01T00:00:00Z',
  to: '2026-11-02T00:00:00Z',
  days: [
    {
      day: '2026-11-01',
      values: { rain: null, evaporation: 0.02, sunshine: 9.4, radiation: 1645.1, tmax: 31.7, tmin: 24.1 },
      server: { rain: 0, evaporation: 0.02, sunshine: 9.4, radiation: 1645.1, tmax: 31.7, tmin: -39.9 },
      stops: [],
      minutes: 1440,
      expected: 1440,
      closed: true,
      left_out: 61,
      not_available: { rain: { minutes: 30 } },
    },
  ],
}

async function render(locale: 'en' | 'id') {
  i18n.global.locale.value = locale
  vi.spyOn(api, 'daily').mockResolvedValue(answer)
  const w = mount(AwsDailyValues, {
    props: { code: 'DIGI-AWS', from: new Date(answer.from), to: new Date(answer.to) },
    global: { plugins: [i18n] },
  })
  await flushPromises()
  return w
}

afterEach(() => vi.restoreAllMocks())

describe('AWS daily values: minutes confirmed as bad', () => {
  it('shows n/a for a running total, and how many minutes were left out', async () => {
    const w = await render('en')
    const row = w.get('[data-testid="daily-row"]')
    const cells = row.findAll('td').map((c) => c.text())
    expect(cells[0]).toBe('n/a') // rain
    expect(cells[2]).toBe('24.1') // min temp without the fault
    const note = w.get('[data-testid="daily-left-out"]').text()
    expect(note).toContain('61 minutes confirmed as bad left out of the temperatures.')
    expect(note).toContain('Rain (30 min)')
  })

  it('says it in Indonesian, with the value names in English', async () => {
    const w = await render('id')
    const note = w.get('[data-testid="daily-left-out"]').text()
    expect(note).toContain('61 menit yang dikonfirmasi buruk tidak dihitung pada suhu.')
    expect(note).toContain('Rain (30 mnt)')
  })

  it('has no note on an ordinary day', async () => {
    vi.spyOn(api, 'daily').mockResolvedValue({
      ...answer,
      days: [{ ...answer.days[0]!, left_out: 0, not_available: {} }],
    })
    i18n.global.locale.value = 'en'
    const w = mount(AwsDailyValues, {
      props: { code: 'DIGI-AWS', from: new Date(answer.from), to: new Date(answer.to) },
      global: { plugins: [i18n] },
    })
    await flushPromises()
    expect(w.find('[data-testid="daily-left-out"]').exists()).toBe(false)
  })
})
