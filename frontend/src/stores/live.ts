import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { Problem, StatusResponse } from '@/api/types'
import { SEVERITY_ORDER } from '@/utils/problems'
import { componentCount, systemTone, type SystemTone } from '@/utils/systemTone'
import { useAuthStore } from './auth'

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
  const unread = ref<string[]>([]) // the others whose last read failed
  // Whether `problems` already holds the system on screen's list (not yet, just after moving to another system).
  const problemsReady = ref(false)
  const problemsOf: Record<string, Problem[]> = {}
  // The station's network lines (FR-DSH-010, FR-NET): signed-in users only, and the same whichever system is on screen.
  const network = ref<Problem[]>([])
  let runs = 0

  function setSystems(list: string[]) {
    codes.value = list
  }

  /**
   * Move the live state to another system (the one on screen). The previous system's status and problems never
   * stay on screen under the new one: its status already read for its menu shows at once, its problems once read.
   */
  function show(code: string) {
    if (code === systemCode.value) return
    if (status.value) others.value = { ...others.value, [systemCode.value]: status.value }
    if (problemsReady.value) problemsOf[systemCode.value] = problems.value
    systemCode.value = code
    status.value = others.value[code] ?? null
    problems.value = problemsOf[code] ?? []
    problemsReady.value = code in problemsOf
    error.value = false
    void refresh()
  }

  async function refresh() {
    // Only the latest refresh counts: an answer arriving late, after moving to another system or after a newer
    // refresh started, is dropped (it would show the previous system's state under the new one).
    const run = ++runs
    const code = systemCode.value
    const rest = codes.value.filter((c) => c !== code)
    void refreshNetwork()
    const elsewhere = Promise.all(rest.map((c) => api.status(c).catch(() => null)))
    try {
      const [s, p] = await Promise.all([api.status(code), api.problems(code)])
      if (run !== runs) return
      status.value = s
      problems.value = p.problems
      problemsReady.value = true
      error.value = false
      updatedAt.value = new Date()
    } catch {
      if (run !== runs) return
      error.value = true
    }
    const got = await elsewhere
    if (run !== runs) return
    others.value = Object.fromEntries(rest.flatMap((c, i) => (got[i] ? [[c, got[i] as StatusResponse]] : [])))
    unread.value = rest.filter((_c, i) => !got[i])
  }

  async function refreshNetwork() {
    if (!useAuthStore().canView) {
      network.value = []
      return
    }
    // a failed read keeps what was known; the API's own fault shows as "live data unavailable" already
    const got = await api.networkProblems().catch(() => null)
    if (got) network.value = useAuthStore().canView ? got.problems : []
  }

  /** What the Problems panel lists: the network's and the system's own, the most severe first. */
  const allProblems = computed(() =>
    [...network.value, ...problems.value].sort(
      (a, b) => SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity),
    ),
  )
  const componentsValid = computed(() => componentCount(status.value).valid)
  const componentsTotal = computed(() => componentCount(status.value).total)
  const worst = computed(() => allProblems.value[0]?.severity ?? null)
  /** One colour for the system's menu button: a CDP not producing data, some components not valid, or all well. */
  const tone = computed<SystemTone | null>(() => {
    if (error.value) return 'bad'
    return status.value ? systemTone(status.value) : null
  })
  /** Any system's own status, for the brief in its menu: the one on screen's, or the one read for its menu. */
  function statusFor(code: string): StatusResponse | null {
    return code === systemCode.value ? status.value : (others.value[code] ?? null)
  }
  /** Whether the last read of a system's status failed. */
  function failedFor(code: string): boolean {
    return code === systemCode.value ? error.value : unread.value.includes(code)
  }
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
    allProblems,
    problemsReady,
    error,
    updatedAt,
    refresh,
    show,
    componentsValid,
    componentsTotal,
    worst,
    tone,
    toneFor,
    statusFor,
    failedFor,
    setSystems,
    componentStatus,
  }
})
