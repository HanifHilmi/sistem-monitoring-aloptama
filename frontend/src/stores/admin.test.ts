import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import type { SystemInfo } from '@/api/types'
import { useAdminStore } from './admin'
import { useDisplayStore } from './display'

const KEY = 'simola.admin.system'
const SYSTEMS = [{ code: 'WIDN-CAT3' }, { code: 'WIDB-CAT1' }] as SystemInfo[]
/** A page load: new stores, the same browser. */
const load = () => {
  setActivePinia(createPinia())
  return useAdminStore()
}

describe('the system the Admin area changes', () => {
  beforeEach(() => localStorage.clear())

  it('is AWOS CAT.III until another one is chosen, and then stays chosen', () => {
    const admin = load()
    expect(admin.system).toBe('WIDN-CAT3')
    admin.choose('WIDB-CAT1')
    expect(load().system).toBe('WIDB-CAT1')
  })

  it('goes back to the default when the remembered system is not in SIMOLA', async () => {
    localStorage.setItem(KEY, 'OLD-ONE')
    const admin = load()
    useDisplayStore().registry = SYSTEMS
    await nextTick()
    expect(admin.system).toBe('WIDN-CAT3')
    expect(load().system).toBe('WIDN-CAT3')
  })

  it('keeps a remembered system that is in SIMOLA once the systems are known', async () => {
    localStorage.setItem(KEY, 'WIDB-CAT1')
    const admin = load()
    useDisplayStore().registry = SYSTEMS
    await nextTick()
    expect(admin.system).toBe('WIDB-CAT1')
  })

  it('does not take a system that is not in SIMOLA, or something that is no code, from a link', () => {
    const admin = load()
    admin.choose('../users')
    expect(admin.system).toBe('WIDN-CAT3')
    useDisplayStore().registry = SYSTEMS
    admin.choose('OTHER')
    expect(admin.system).toBe('WIDN-CAT3')
  })

  it('works without storage', () => {
    const get = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    const set = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    const admin = load()
    admin.choose('WIDB-CAT1')
    expect(admin.system).toBe('WIDB-CAT1')
    get.mockRestore()
    set.mockRestore()
  })
})
