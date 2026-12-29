import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/client'
import type { SystemInfo } from '@/api/types'

const RETRY_FIRST_MS = 2_000
const RETRY_MAX_MS = 30_000

/** Display settings and the registry, shared by all views. */
export const useDisplayStore = defineStore('display', () => {
  const thresholds = ref({ good: 99, warning: 95 })
  const systems = ref<Record<string, SystemInfo>>({})
  /** Every system in SIMOLA, in menu order; null until read, which is not the same as "not in SIMOLA". */
  const registry = ref<SystemInfo[] | null>(null)
  let reading: Promise<SystemInfo[]> | null = null
  let loaded = false

  async function loadSettings() {
    if (loaded) return
    try {
      const s = await api.displaySettings()
      thresholds.value = s.color_thresholds
      loaded = true
    } catch {
      /* keep defaults; views still work */
    }
  }

  async function system(code: string): Promise<SystemInfo> {
    const cached = systems.value[code]
    if (cached) return cached
    const info = await api.system(code)
    systems.value = { ...systems.value, [code]: info }
    return info
  }

  /** Reads the registry once for the whole app. After a failed request it tries again until one answers. */
  function loadRegistry(): Promise<SystemInfo[]> {
    reading ??= readRegistry()
    return reading
  }

  async function readRegistry(): Promise<SystemInfo[]> {
    for (let wait = RETRY_FIRST_MS; ; wait = Math.min(wait * 2, RETRY_MAX_MS)) {
      try {
        const list = await api.registry()
        registry.value = list
        systems.value = { ...systems.value, ...Object.fromEntries(list.map((s) => [s.code, s])) }
        return list
      } catch {
        await new Promise((resolve) => setTimeout(resolve, wait))
      }
    }
  }

  /** A drawing of a system's topology was saved just now: the menu needn't wait for the next visit. */
  function hasTopology(code: string, topology: boolean) {
    registry.value = registry.value?.map((s) => (s.code === code ? { ...s, topology } : s)) ?? null
  }

  return { thresholds, systems, registry, loadSettings, loadRegistry, system, hasTopology }
})
