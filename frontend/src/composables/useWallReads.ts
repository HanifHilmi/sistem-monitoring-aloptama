import { shallowRef, watch, type Ref } from 'vue'
import type { StatusResponse } from '@/api/types'
import { useLiveStore } from '@/stores/live'
import { OLD_MS } from '@/utils/wall'

/**
 * What a wall screen last read of each system (FR-DSH-015). The app shell reads every system's status and problems each
 * 30 s; a failed read leaves no status there. A wall screen keeps the last one and says since when it's old.
 */
export function useWallReads(
  codes: () => string[],
  now: Ref<number>,
  lost: Ref<{ since: number | null } | null>,
) {
  const live = useLiveStore()
  const seen = shallowRef<Record<string, StatusResponse>>({})
  watch(
    () => codes().map((c) => live.statusFor(c)),
    (got) => {
      const fresh = got.flatMap((st, i) => (st ? [[codes()[i]!, st] as const] : []))
      if (fresh.length) seen.value = { ...seen.value, ...Object.fromEntries(fresh) }
    },
    { immediate: true },
  )
  // When each system's problems were last read (SIMOLA's time): every read hands over a new list.
  const problemsRead = shallowRef<Record<string, number>>({})
  watch(
    () => codes().map((c) => live.problemsFor(c)),
    (got, was) => {
      const fresh = got.flatMap((l, i) => (l && l !== was?.[i] ? [[codes()[i]!, now.value] as const] : []))
      if (fresh.length) problemsRead.value = { ...problemsRead.value, ...Object.fromEntries(fresh) }
    },
    { immediate: true },
  )
  /** Since when this system hasn't been read, while SIMOLA itself does answer. */
  function silentSince(code: string): number | null {
    const st = seen.value[code]
    if (lost.value || !st) return null // the screen says it for everything on it
    const at = Math.min(Date.parse(st.generated_at), problemsRead.value[code] ?? Infinity)
    return now.value - at > OLD_MS ? at : null
  }
  return { seen, silentSince }
}
