// The system's own web page on the System page (FR-PIC-003): the card's words, the month's boxes and the large view.
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import type { Pictures, SystemInfo } from '@/api/types'
import { i18n } from '@/i18n'
import { dayBoxes, monthOf } from '@/utils/pictures'
import { periodContaining } from '@/utils/time'
import PictureCard from './PictureCard.vue'

const NOW = new Date('2027-01-05T05:41:00Z')
const day = (n: string) => ({ day: `2027-01-${n}`, taken_at: `2027-01-${n}T00:01:05Z`, cdp: 'CDP1' })
const base: Pictures = {
  generated_at: NOW.toISOString(),
  every_min: 5,
  latest: {
    state: 'ok',
    tried_at: '2027-01-05T05:40:04Z',
    taken_at: '2027-01-05T05:40:04Z',
    shown_at: '2027-01-05T05:39:00Z',
    cdp: 'CDP1',
  },
  days: [day('01'), day('03')],
  broken: [],
}
const info = (type: string, sites = 1): SystemInfo =>
  ({
    code: 'X',
    type,
    name: { id: 'Sistem X', en: 'System X' },
    sites: Array.from({ length: sites }, (_, i) => ({
      slug: `s${i}`,
      name: { id: `Lokasi ${i}`, en: `Site ${i}` },
      components: [
        { type: 'EVLEVEL', name: { id: 'Pan Level Sensor', en: 'Pan Level Sensor' } },
        { type: 'BARO', name: { id: 'Barometer', en: 'Barometer' } },
      ],
    })),
  }) as unknown as SystemInfo

describe('the days of a month', () => {
  it('takes the month a period ends in, never one that has not come yet', () => {
    const at = (kind: 'week' | 'month' | 'quarter' | 'year', d: string) =>
      monthOf(periodContaining(kind, new Date(d)), NOW)
    expect(at('month', '2026-12-10T00:00:00Z')).toEqual({ from: '2026-12-01', to: '2026-12-31' })
    expect(at('quarter', '2026-11-10T00:00:00Z').from).toBe('2026-12-01')
    expect(at('year', '2027-01-05T00:00:00Z')).toEqual({ from: '2027-01-01', to: '2027-01-31' })
    expect(at('week', '2027-01-01T00:00:00Z').from).toBe('2027-01-01')
    expect(at('month', '2027-02-10T00:00:00Z')).toEqual({ from: '2027-02-01', to: '2027-02-28' })
  })

  it('has a box for every day, with or without a picture', () => {
    const boxes = dayBoxes({ from: '2027-01-01', to: '2027-01-31' }, base.days, NOW)
    expect(boxes).toHaveLength(31)
    expect(boxes.map((b) => !!b.picture).slice(0, 4)).toEqual([true, false, true, false])
    expect(boxes[4]!.future).toBe(false)
    expect(boxes[5]!.future).toBe(true)
  })
})

describe('the card', () => {
  const picture = vi.spyOn(api, 'picture')
  const pictures = vi.spyOn(api, 'pictures')
  let wrapper: ReturnType<typeof mount> | null = null
  const show = async (p: Partial<Pictures>, i = info('AWOS_CAT3')) => {
    pictures.mockResolvedValue({ ...base, ...p })
    wrapper = mount(PictureCard, {
      props: { code: 'X', info: i, period: periodContaining('month', NOW) },
      global: { plugins: [i18n] },
      attachTo: document.body,
    })
    await flushPromises()
    await vi.waitFor(() => expect(wrapper!.find('.animate-pulse').exists()).toBe(false))
    return wrapper
  }
  beforeEach(() => {
    vi.useFakeTimers({ now: NOW, toFake: ['Date'] })
    i18n.global.locale.value = 'id'
    picture.mockReset().mockImplementation(async (_, which) => new Blob([which], { type: 'image/jpeg' }))
  })
  afterEach(() => {
    wrapper?.unmount()
    wrapper = null
    vi.useRealTimers()
  })

  it('shows the newest picture with its time and place', async () => {
    const w = await show({})
    expect(pictures).toHaveBeenLastCalledWith('X', '2027-01-01', '2027-01-31')
    expect(w.text()).toContain('Diambil 5 Jan 05:40 UTC')
    expect(w.text()).toContain('Halaman web AWOS · CDP1 · diperbarui tiap 5 menit')
    expect(w.text()).toContain('Terbaru')
    expect(w.find('img').attributes('src')).toMatch(/^data:image\/jpeg/)
    expect(w.find('[data-testid=picture-warning]').exists()).toBe(false)
  })

  it.each([
    ['no_answer', 'Tidak ada jawaban, gambar terakhir'],
    ['old', 'Waktu di halaman tidak sesuai waktu sekarang'],
    ['late', 'Gambar belum diperbarui'],
  ] as const)('dims a picture that is not up to date (%s)', async (state, words) => {
    const w = await show({ latest: { ...base.latest!, state } })
    expect(w.find('[data-testid=picture-warning]').text()).toContain(words)
    expect(w.find('img').classes()).toContain('opacity-55')
    expect(w.text()).not.toContain('Terbaru')
  })

  it('says so when there has never been a picture', async () => {
    const w = await show({ latest: { ...base.latest!, state: 'no_answer', taken_at: null }, days: [] })
    expect(w.text()).toContain('Belum ada gambar.')
    expect(w.find('[data-testid=picture-warning]').text()).toBe('! Tidak ada jawaban')
    expect(picture).not.toHaveBeenCalled()
    expect(w.findAll('footer button').every((b) => b.attributes('disabled') !== undefined)).toBe(true)
  })

  it('names what can not be used of a broken sensor', async () => {
    const since = '2026-04-09T01:43:00Z'
    const w = await show(
      { broken: [{ component: 'EVLEVEL', site: 's0', since }], latest: { ...base.latest!, cdp: 'SERVER' } },
      info('AWS'),
    )
    expect(w.find('[data-testid=picture-broken]').text()).toBe(
      'Total Evaporation tidak dapat dipakai: sensor level air rusak sejak 9 April 2026.',
    )
    expect(w.text()).toContain('Halaman web AWS Digi · diperbarui')
    expect(w.text()).not.toContain('SERVER')
    // on the card only: the large view shows the picture alone
    await w.findAll('footer button')[0]!.trigger('click')
    await flushPromises()
    const large = document.querySelector('[role=dialog]')!
    expect(large.textContent).toContain('Gambar tersimpan')
    expect(large.textContent).not.toContain('Total Evaporation')
    w.unmount()
    const two = await show({ broken: [{ component: 'BARO', site: 's1', since }] }, info('AWOS_CAT3', 3))
    expect(two.find('[data-testid=picture-broken]').text()).toContain('Barometer Lokasi 1 rusak sejak')
  })

  it('opens large and goes from day to day', async () => {
    const w = await show({})
    await w.findAll('footer button')[1]!.trigger('click') // the newest saved day
    await flushPromises()
    const dialog = () => document.querySelector<HTMLElement>('[role=dialog]')
    const boxes = [...dialog()!.querySelectorAll<HTMLButtonElement>('li button')]
    await vi.waitFor(() => expect(dialog()!.querySelector('img')).not.toBeNull())
    expect(picture).toHaveBeenLastCalledWith('X', '2027-01-03')
    expect(dialog()!.textContent).toContain('Diambil 3 Jan 00:01 UTC')
    expect(boxes[2]!.getAttribute('aria-pressed')).toBe('true')
    expect([boxes[1]!.disabled, boxes[1]!.getAttribute('aria-label')]).toEqual([
      true,
      '2 Januari 2027: tidak ada gambar',
    ])
    boxes[0]!.click()
    await vi.waitFor(() => expect(dialog()!.textContent).toContain('Diambil 1 Jan 00:01 UTC'))
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(dialog()).toBeNull()
  })
})
