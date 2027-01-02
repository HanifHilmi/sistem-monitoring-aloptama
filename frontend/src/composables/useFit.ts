import { nextTick, onMounted, onUnmounted, onUpdated, type Ref } from 'vue'

/** The size of the details, and of the head above them: the head keeps its size as long as it can. */
const STEPS: [body: number, head: number][] = [
  [1, 1],
  [0.95, 1],
  [0.9, 1],
  [0.85, 1],
  [0.8, 1],
  [0.8, 0.9],
  [0.75, 0.85],
  [0.7, 0.8],
]

/**
 * Keeps a box's content inside it: when there's more than fits (several problems at once), its text gets smaller step
 * by step through the CSS variables `--fit` and `--fit-head`. Where the box may grow instead (phones), nothing
 * overflows and both stay at 1.
 */
export function useFit(box: Ref<HTMLElement | null>, inner: Ref<HTMLElement | null>): void {
  let watcher: ResizeObserver | null = null
  const fit = () => {
    const [b, i] = [box.value, inner.value]
    if (!b || !i) return
    for (const [body, head] of STEPS) {
      b.style.setProperty('--fit', String(body))
      b.style.setProperty('--fit-head', String(head))
      if (i.scrollHeight <= i.clientHeight + 1 && i.scrollWidth <= i.clientWidth + 1) return
    }
  }
  onMounted(() => {
    fit()
    if (typeof ResizeObserver === 'undefined' || !box.value) return
    watcher = new ResizeObserver(fit) // the box's own size doesn't depend on them, so this can't loop
    watcher.observe(box.value)
  })
  onUpdated(() => void nextTick(fit))
  onUnmounted(() => watcher?.disconnect())
}
