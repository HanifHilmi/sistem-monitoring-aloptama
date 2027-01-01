import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { Problem, StatusResponse } from '@/api/types'
import { SEVERITY_ORDER } from '@/utils/problems'
import { componentCount, systemTone, type SystemTone } from '@/utils/systemTone'
import { useAuthStore } from './auth'

export const DEFAULT_SYSTEM = 'WIDN-CAT3'

/** A problem and the system it belongs to; the station's network lines belong to none (null). */
export type ListedProblem = Problem & { system: string | null }

/** Live status and problems of every system for the app shell (FR-DSH-003/010), refreshed every 30 s. */
export const useLiveStore = defineStore('live', () => {
  const systemCode = ref(DEFAULT_SYSTEM)
  const status = ref<StatusResponse | null>(null)
  const error = ref(false)
  const updatedAt = ref<Date | null>(null)
  // Every other system's status too, so each system's menu shows its own state wherever you are.
  const codes = ref<string[]>([])
  const others = ref<Record<string, StatusResponse>>({})
  const unread = ref<string[]>([]) // the others whose last read failed
  // Every system's problems: a fault at one system shows wherever you are, not only on its own pages.
  const problemsOf = ref<Record<string, Problem[]>>({})
  const problemsUnread = ref<string[]>([]) // the systems whose last read failed: what was known stays
  /** The systems read here, in the menu's order; before the registry is known, the one on screen. */
  const systems = computed(() =>
    codes.value.includes(systemCode.value) ? codes.value : [systemCode.value, ...codes.value],
  )
  const problems = computed(() => problemsFor(systemCode.value) ?? [])
  /** Whether every system's list has been read, or could not be: only then can the total be shown. */
  const problemsReady = computed(() =>
    systems.value.every((c) => c in problemsOf.value || problemsUnread.value.includes(c)),
  )
  // The station's network lines (FR-DSH-010, FR-NET): signed-in users only, and the same whichever system is on screen.
  const network = ref<Problem[]>([])
  let runs = 0

  function setSystems(list: string[]) {
    codes.value = list
  }

  /**
   * Move the live state to another system (the one on screen). The previous system's status and problems never
   * stay on screen under the new one: what was already read for its menu and the Problems button shows at once.
   */
  function show(code: string) {
    if (code === systemCode.value) return
    if (status.value) others.value = { ...others.value, [systemCode.value]: status.value }
    systemCode.value = code
    status.value = others.value[code] ?? null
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
    const elsewhere = Promise.all(
      rest.map((c) => Promise.all([api.status(c).catch(() => null), api.problems(c).catch(() => null)])),
    )
    try {
      const [s, p] = await Promise.all([api.status(code), api.problems(code)])
      if (run !== runs) return
      status.value = s
      keepProblems(code, p.problems)
      error.value = false
      updatedAt.value = new Date()
    } catch {
      if (run !== runs) return
      error.value = true
      keepProblems(code, null)
    }
    const got = await elsewhere
    if (run !== runs) return
    others.value = Object.fromEntries(rest.flatMap((c, i) => (got[i]![0] ? [[c, got[i]![0]]] : [])))
    unread.value = rest.filter((_c, i) => !got[i]![0])
    rest.forEach((c, i) => keepProblems(c, got[i]![1]?.problems ?? null))
  }

  /** What was read of a system's problems; null when it could not be read, which keeps what was known. */
  function keepProblems(code: string, list: Problem[] | null) {
    if (list) problemsOf.value = { ...problemsOf.value, [code]: list }
    problemsUnread.value = [...problemsUnread.value.filter((c) => c !== code), ...(list ? [] : [code])]
  }

  /** On signing out: nothing that only signed-in users may see stays, not even while the next read is on its way. */
  function forget() {
    problemsOf.value = {}
    problemsUnread.value = []
    network.value = []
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

  /** What the Problems panel lists: the network's and every system's, the most severe first. */
  const allProblems = computed<ListedProblem[]>(() =>
    [
      ...network.value.map((p) => ({ ...p, system: null })),
      ...systems.value.flatMap((c) => (problemsOf.value[c] ?? []).map((p) => ({ ...p, system: c }))),
    ].sort((a, b) => SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity)),
  )
  /** One system's problems, or null before they have been read. */
  function problemsFor(code: string): Problem[] | null {
    return problemsOf.value[code] ?? null
  }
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
    problemsUnread,
    problemsFor,
    forget,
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
