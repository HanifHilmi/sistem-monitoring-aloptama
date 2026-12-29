import { nextTick, watch, type Ref } from 'vue'

/** A form that opens in the page, away from the button that opened it: move the focus to it, and scroll when its top is
 * out of sight. The form needs `tabindex="-1"` and a scroll margin for the header. */
export function useReveal(el: Readonly<Ref<HTMLElement | null>>, open: () => unknown): void {
  watch(open, async (now) => {
    if (!now) return
    await nextTick()
    if (!el.value) return
    const { top } = el.value.getBoundingClientRect()
    el.value.focus({ preventScroll: true })
    if (top < 64 || top > window.innerHeight * 0.6) el.value.scrollIntoView?.({ block: 'start' })
  })
}
