import { onMounted, onUnmounted, readonly, ref } from 'vue'

/** Whether the screen is phone-sized: narrower than Tailwind's `sm` (40rem), as the styles in main.css. */
export function usePhone() {
  const mq = typeof window.matchMedia === 'function' ? window.matchMedia('(width < 40rem)') : null
  const phone = ref(!!mq?.matches)
  const on = () => (phone.value = !!mq?.matches)
  onMounted(() => mq?.addEventListener('change', on))
  onUnmounted(() => mq?.removeEventListener('change', on))
  return readonly(phone)
}
