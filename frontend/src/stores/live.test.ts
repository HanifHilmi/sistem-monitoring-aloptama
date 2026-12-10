import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ProblemsResponse, StatusResponse } from '@/api/types'

// Each answer waits until the test lets it through, so answers can arrive in any order.
const pending: { url: string; resolve: () => void }[] = []
const statusOf = (code: string) =>
  ({ last_data_minute: code, cdps: [], sites: [] }) as unknown as StatusResponse
const problemsOf = (code: string) => ({ problems: [{ title: code }] }) as unknown as ProblemsResponse
function answer<T>(url: string, value: T): Promise<T> {
  return new Promise((resolve) => pending.push({ url, resolve: () => resolve(value) }))
}
vi.mock('@/api/client', () => ({
  api: {
    status: (code: string) => answer(`status ${code}`, statusOf(code)),
    problems: (code: string) => answer(`problems ${code}`, problemsOf(code)),
  },
}))
const { useLiveStore } = await import('./live')

async function release(prefix: string) {
  for (const p of pending.filter((x) => x.url.endsWith(prefix))) {
    pending.splice(pending.indexOf(p), 1)
    p.resolve()
  }
  await new Promise((r) => setTimeout(r, 0))
}

describe('the live state when moving between systems', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    pending.length = 0
  })

  it('drops a late answer for the system you just left', async () => {
    const live = useLiveStore()
    live.setSystems(['WIDN-CAT3', 'WIDB-CAT1'])
    void live.refresh() // WIDN, slow to answer
    live.show('WIDB-CAT1')
    await release('WIDB-CAT1') // WIDB answers first
    expect(live.status?.last_data_minute).toBe('WIDB-CAT1')
    await release('WIDN-CAT3') // then WIDN's late answer: ignored
    expect(live.systemCode).toBe('WIDB-CAT1')
    expect(live.status?.last_data_minute).toBe('WIDB-CAT1')
    expect((live.problems[0] as unknown as { title: string }).title).toBe('WIDB-CAT1')
  })

  it('never shows the previous system’s problems under the new one', async () => {
    const live = useLiveStore()
    live.setSystems(['WIDN-CAT3', 'WIDB-CAT1'])
    void live.refresh()
    await release('WIDN-CAT3')
    expect(live.problemsReady).toBe(true)
    live.show('WIDB-CAT1')
    expect(live.problemsReady).toBe(false) // until WIDB's list arrives
    expect(live.problems).toEqual([])
    expect(live.status?.last_data_minute).not.toBe('WIDN-CAT3')
    await release('WIDB-CAT1')
    expect(live.problemsReady).toBe(true)
    live.show('WIDN-CAT3') // back: WIDN's state already read shows at once
    expect(live.status?.last_data_minute).toBe('WIDN-CAT3')
    expect(live.problemsReady).toBe(true)
  })
})
