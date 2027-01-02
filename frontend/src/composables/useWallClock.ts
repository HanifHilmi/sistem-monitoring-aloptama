import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useLiveStore } from '@/stores/live'
import { clockOffset, OLD_MS, RENEW_MS } from '@/utils/wall'

/**
 * A wall screen's time (FR-DSH-015): SIMOLA's, whatever the TV's own clock says; since when SIMOLA hasn't answered; and
 * a fresh start every 12 hours, so that a screen nobody touches gets new releases too.
 */
export function useWallClock() {
  const live = useLiveStore()
  const own = ref(Date.now())
  const offset = ref(0)
  const now = computed(() => own.value + offset.value)
  watch(
    () => live.updatedAt,
    (at) => {
      if (at && live.status) offset.value = clockOffset(live.status.generated_at, at.getTime())
    },
    { immediate: true },
  )
  /** SIMOLA hasn't answered for more than 2 minutes; `since` is null when it never has. */
  const lost = computed(() => {
    const last = live.updatedAt?.getTime() ?? null
    if (last === null) return live.error ? { since: null } : null
    return own.value - last > OLD_MS ? { since: last + offset.value } : null
  })

  const started = Date.now()
  let timer: ReturnType<typeof setInterval> | undefined
  onMounted(() => (timer = setInterval(tick, 1000)))
  onUnmounted(() => clearInterval(timer))
  function tick() {
    own.value = Date.now()
    if (own.value - started > RENEW_MS) void renew()
  }
  let renewing = false
  /** Starts the page afresh, only once SIMOLA has answered: a screen must never end on the browser's own error page. */
  async function renew() {
    if (renewing || lost.value) return
    renewing = true
    const ok = await fetch(location.pathname, { method: 'HEAD', cache: 'no-store' }).then(
      (r) => r.ok && !r.redirected,
      () => false,
    )
    if (ok) location.reload()
    else setTimeout(() => (renewing = false), 10 * 60_000)
  }
  return { own, offset, now, lost }
}
