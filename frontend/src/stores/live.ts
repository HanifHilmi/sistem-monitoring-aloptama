import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { Problem, StatusResponse } from '@/api/types'
import { systemTone, type SystemTone } from '@/utils/systemTone'

export const DEFAULT_SYSTEM = 'WIDN-CAT3'

/** Live status and problems for the app shell (FR-DSH-003/010), refreshed every 30 s. */
export const useLiveStore = defineStore('live', () => {
  const systemCode = ref(DEFAULT_SYSTEM)
  const status = ref<StatusResponse | null>(null)
  const problems = ref<Problem[]>([])
  const error = ref(false)
  const updatedAt = ref<Date | null>(null)
  // Every other system's status too, so each system's menu shows its own state wherever you are.
  const codes = ref<string[]>([])
  const others = ref<Record<string, StatusResponse>>({})

  function setSystems(list: string[]) {
    codes.value = list
  }

  async function refresh() {
    const rest = codes.value.filter((c) => c !== systemCode.value)
    const elsewhere = Promise.all(rest.map((c) => api.status(c).catch(() => null)))
    try {
      const [s, p] = await Promise.all([api.status(systemCode.value), api.problems(systemCode.value)])
      status.value = s
      problems.value = p.problems
      error.value = false
      updatedAt.value = new Date()
    } catch {
      error.value = true
    }
    const got = await elsewhere
    others.value = Object.fromEntries(rest.flatMap((c, i) => (got[i] ? [[c, got[i] as StatusResponse]] : [])))
  }

  const componentsValid = computed(() =>
    (status.value?.sites ?? []).reduce(
      (n, s) => n + s.components.filter((c) => c.status === 'valid').length,
      0,
    ),
  )
  const componentsTotal = computed(() =>
    (status.value?.sites ?? []).reduce((n, s) => n + s.components.length, 0),
  )
  const worst = computed(() => problems.value[0]?.severity ?? null)
  /** One colour for the system's menu button: a CDP not producing data, some components not valid, or all well. */
  const tone = computed<SystemTone | null>(() => {
    if (error.value) return 'bad'
    return status.value ? systemTone(status.value) : null
  })
  /** Any system's colour: the one on screen from its live status, the others from theirs. */
  function toneFor(code: string): SystemTone | null {
    if (code === systemCode.value) return tone.value
    const st = others.value[code]
    return st ? systemTone(st) : null
  }

  function componentStatus(site: string, type: string): string {
    return (
      status.value?.sites.find((s) => s.slug === site)?.components.find((c) => c.type === type)?.status ??
      'unknown'
    )
  }

  return {
    systemCode,
    status,
    problems,
    error,
    updatedAt,
    refresh,
    componentsValid,
    componentsTotal,
    worst,
    tone,
    toneFor,
    setSystems,
    componentStatus,
  }
})
