import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ProblemsResponse, StatusResponse } from '@/api/types'

// Each answer waits until the test lets it through, so answers can arrive in any order.
const pending: { url: string; resolve: () => void }[] = []
const failing = new Set<string>() // systems whose status can't be read
const statusOf = (code: string) =>
  ({ last_data_minute: code, cdps: [], sites: [] }) as unknown as StatusResponse
const problemsOf = (code: string) =>
  ({ problems: [{ title: code, severity: 'minor' }] }) as unknown as ProblemsResponse
function answer<T>(url: string, value: T): Promise<T> {
  return new Promise((resolve) => pending.push({ url, resolve: () => resolve(value) }))
}
vi.mock('@/api/client', () => ({
  api: {
    status: (code: string) =>
      answer(`status ${code}`, statusOf(code)).then((s) => {
        if (failing.has(code)) throw new Error('offline')
        return s
      }),
    problems: (code: string) =>
      answer(`problems ${code}`, problemsOf(code)).then((p) => {
        if (failing.has(code)) throw new Error('offline')
        return p
      }),
    networkProblems: () => networkProblems(),
    me: () => Promise.resolve({ username: 'siti', role: 'viewer' }),
  },
}))
const networkProblems = vi.fn(() => Promise.resolve({ problems: [] as unknown[] }))
const { useLiveStore } = await import('./live')
const { useAuthStore } = await import('./auth')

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
    expect(live.problems).toHaveLength(1)
    live.show('WIDB-CAT1')
    expect(live.problemsFor('WIDB-CAT1')).toBeNull() // until WIDB's list arrives
    expect(live.problems).toEqual([])
    expect(live.status?.last_data_minute).not.toBe('WIDN-CAT3')
    await release('WIDB-CAT1')
    expect(live.problemsReady).toBe(true)
    live.show('WIDN-CAT3') // back: WIDN's state already read shows at once
    expect(live.status?.last_data_minute).toBe('WIDN-CAT3')
    expect(live.problems).toHaveLength(1)
  })
})

describe('the problems of every system (FR-DSH-010)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    pending.length = 0
    failing.clear()
  })
  const listed = (live: ReturnType<typeof useLiveStore>) => live.allProblems.map((p) => p.system)

  it('are all counted, whichever system is on screen, and only once all have been read', async () => {
    const live = useLiveStore()
    live.setSystems(['WIDN-CAT3', 'WIDB-CAT1', 'DIGI-AWS'])
    void live.refresh()
    await release('WIDN-CAT3')
    expect(live.problemsReady).toBe(false) // a total without the others would be wrong
    await release('WIDB-CAT1')
    await release('DIGI-AWS')
    expect(live.problemsReady).toBe(true)
    expect(listed(live)).toEqual(['WIDN-CAT3', 'WIDB-CAT1', 'DIGI-AWS'])
    live.show('WIDB-CAT1')
    expect(listed(live)).toEqual(['WIDN-CAT3', 'WIDB-CAT1', 'DIGI-AWS']) // the same list, nothing flickers
    expect(live.problems).toHaveLength(1) // and WIDB's own on its own pages
  })

  it('a system that can’t be read is named, and what was known of it stays', async () => {
    const live = useLiveStore()
    live.setSystems(['WIDN-CAT3', 'WIDB-CAT1'])
    void live.refresh()
    await release('WIDN-CAT3')
    await release('WIDB-CAT1')
    failing.add('WIDB-CAT1')
    void live.refresh()
    await release('WIDN-CAT3')
    await release('WIDB-CAT1')
    expect(live.problemsReady).toBe(true)
    expect(live.problemsUnread).toEqual(['WIDB-CAT1'])
    expect(listed(live)).toEqual(['WIDN-CAT3', 'WIDB-CAT1'])
  })

  it('leave nothing behind on signing out', async () => {
    const live = useLiveStore()
    live.setSystems(['WIDN-CAT3', 'WIDB-CAT1'])
    void live.refresh()
    await release('WIDN-CAT3')
    await release('WIDB-CAT1')
    live.forget()
    expect(live.allProblems).toEqual([])
    expect(live.problemsReady).toBe(false)
  })
})

describe('the brief in every system’s menu (FR-DSH-003)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    pending.length = 0
    failing.clear()
  })

  it('is each system’s own, whichever is on screen', async () => {
    const live = useLiveStore()
    live.setSystems(['WIDN-CAT3', 'WIDB-CAT1'])
    void live.refresh()
    expect(live.statusFor('WIDB-CAT1')).toBeNull() // nothing read yet: no brief, and no fault either
    expect(live.failedFor('WIDB-CAT1')).toBe(false)
    await release('WIDN-CAT3')
    await release('WIDB-CAT1')
    expect(live.statusFor('WIDN-CAT3')?.last_data_minute).toBe('WIDN-CAT3')
    expect(live.statusFor('WIDB-CAT1')?.last_data_minute).toBe('WIDB-CAT1')
  })

  it('says so when a system’s status can’t be read, for that system only', async () => {
    failing.add('WIDB-CAT1')
    const live = useLiveStore()
    live.setSystems(['WIDN-CAT3', 'WIDB-CAT1'])
    void live.refresh()
    await release('WIDN-CAT3')
    await release('WIDB-CAT1')
    expect(live.failedFor('WIDB-CAT1')).toBe(true)
    expect(live.failedFor('WIDN-CAT3')).toBe(false)
    failing.clear()
    void live.refresh()
    await release('WIDN-CAT3')
    await release('WIDB-CAT1')
    expect(live.failedFor('WIDB-CAT1')).toBe(false)
    expect(live.statusFor('WIDB-CAT1')?.last_data_minute).toBe('WIDB-CAT1')
  })
})

describe('the network lines among the problems (FR-DSH-010)', () => {
  const lanDown = { code: 'net_lan_down', severity: 'critical', link: '/network', params: {} }
  beforeEach(() => {
    setActivePinia(createPinia())
    pending.length = 0
    networkProblems.mockReset()
    networkProblems.mockResolvedValue({ problems: [lanDown] })
  })

  it('are never asked for without signing in', async () => {
    const live = useLiveStore()
    void live.refresh()
    await release('WIDN-CAT3')
    expect(networkProblems).not.toHaveBeenCalled()
    expect(live.allProblems).toEqual(live.problems.map((p) => ({ ...p, system: 'WIDN-CAT3' })))
  })

  it('come first when they are the most severe, and are not counted as the system’s own', async () => {
    await useAuthStore().load()
    const live = useLiveStore()
    void live.refresh()
    await release('WIDN-CAT3')
    expect(live.allProblems[0]!.code).toBe('net_lan_down')
    expect(live.worst).toBe('critical')
    expect(live.problems).toHaveLength(1)
    // a read that fails keeps what was known
    networkProblems.mockRejectedValue(new Error('offline'))
    void live.refresh()
    await release('WIDN-CAT3')
    expect(live.allProblems).toHaveLength(2)
  })
})
