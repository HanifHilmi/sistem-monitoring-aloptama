import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SystemInfo } from '@/api/types'

const LIST = [{ code: 'WIDN-CAT3' }, { code: 'WIDB-CAT1' }] as SystemInfo[]
const registry = vi.fn<() => Promise<SystemInfo[]>>()
const system = vi.fn<(code: string) => Promise<SystemInfo>>()
vi.mock('@/api/client', () => ({
  api: { registry: () => registry(), system: (code: string) => system(code) },
}))
const { useDisplayStore } = await import('./display')

describe('the list of systems the menus use', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    setActivePinia(createPinia())
    registry.mockReset()
    system.mockReset()
  })
  afterEach(() => vi.useRealTimers())

  it('is unknown, not empty, until the answer arrives', async () => {
    let answer!: (list: SystemInfo[]) => void
    registry.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    const display = useDisplayStore()
    const read = display.loadRegistry()
    await vi.advanceTimersByTimeAsync(60_000) // however long it takes
    expect(display.registry).toBeNull()
    expect(registry).toHaveBeenCalledTimes(1) // a slow answer is waited for, not asked again
    answer(LIST)
    await read
    expect(display.registry?.map((s) => s.code)).toEqual(['WIDN-CAT3', 'WIDB-CAT1'])
  })

  it('is asked for again after failed requests, at growing intervals', async () => {
    registry.mockRejectedValueOnce(new Error('offline')).mockRejectedValueOnce(new Error('offline'))
    registry.mockResolvedValue(LIST)
    const display = useDisplayStore()
    void display.loadRegistry()
    await vi.advanceTimersByTimeAsync(0)
    expect(display.registry).toBeNull()
    await vi.advanceTimersByTimeAsync(2_000)
    expect(registry).toHaveBeenCalledTimes(2)
    await vi.advanceTimersByTimeAsync(3_999)
    expect(registry).toHaveBeenCalledTimes(2)
    await vi.advanceTimersByTimeAsync(1)
    expect(display.registry).toHaveLength(2)
    await vi.advanceTimersByTimeAsync(120_000)
    expect(registry).toHaveBeenCalledTimes(3) // and no more once it is there
  })

  it('never waits longer than 30 s to ask again', async () => {
    registry.mockRejectedValue(new Error('offline'))
    void useDisplayStore().loadRegistry()
    await vi.advanceTimersByTimeAsync(30_000) // asked at 0, 2, 6, 14 and 30 s
    expect(registry).toHaveBeenCalledTimes(5)
    await vi.advanceTimersByTimeAsync(60_000) // then every 30 s
    expect(registry).toHaveBeenCalledTimes(7)
  })

  it('is read once for the whole app, and gives the pages their system too', async () => {
    registry.mockResolvedValue(LIST)
    const display = useDisplayStore()
    await Promise.all([display.loadRegistry(), display.loadRegistry()])
    expect(registry).toHaveBeenCalledTimes(1)
    expect((await display.system('WIDB-CAT1')).code).toBe('WIDB-CAT1')
    expect(system).not.toHaveBeenCalled()
  })
})
