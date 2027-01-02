<script setup lang="ts">
import { ref } from 'vue'

/** A stretch of time as one bar with marks on it, or as a row of boxes, with its times below. Pointing at it (or
 *  tapping) reads out what is there (UX-013). */
const props = defineProps<{
  label: string
  axis: { at: number; label: string }[]
  /** marks on a green bar, in per cent of its width */
  marks?: { left: number; width: number; class: string }[]
  /** one class per box, instead of a bar */
  boxes?: string[]
  /** what to read out at a place, from 0 to 1 */
  read: (at: number) => string
  /** the bar has nothing to show: never measured */
  empty?: boolean
  /** a lower bar, for one of many; an empty axis leaves its times to the page */
  thin?: boolean
}>()
const tip = ref<{ at: number; text: string } | null>(null)

function point(e: PointerEvent) {
  const box = (e.currentTarget as HTMLElement).getBoundingClientRect()
  const at = Math.min(0.9999, Math.max(0, (e.clientX - box.left) / box.width))
  tip.value = { at, text: props.read(at) }
}
function leave(e: PointerEvent) {
  // a finger lifted leaves its read-out standing; the next tap elsewhere moves it
  if (e.pointerType === 'mouse') tip.value = null
}
</script>

<template>
  <div class="relative" :class="{ thin }">
    <div
      class="bar"
      :class="boxes ? 'boxes' : empty ? 'off' : 'full'"
      role="img"
      :aria-label="label"
      @pointermove="point"
      @pointerdown="point"
      @pointerleave="leave"
    >
      <template v-if="boxes"><i v-for="(c, i) in boxes" :key="i" :class="c" /></template>
      <template v-else>
        <i
          v-for="(m, i) in marks"
          :key="i"
          class="mark"
          :class="m.class"
          :style="{ left: `${m.left}%`, width: `${m.width}%` }"
        />
      </template>
    </div>
    <p v-if="tip" class="tip num" data-testid="net-tip" :style="{ '--at': tip.at }">{{ tip.text }}</p>
    <div v-if="axis.length" class="axis num" aria-hidden="true">
      <span v-for="(a, i) in axis" :key="i" :style="{ left: `${a.at}%` }">{{ a.label }}</span>
    </div>
  </div>
</template>

<style scoped>
.relative {
  --h: 1.75rem;
}
.thin {
  --h: 1.1rem;
}
.bar {
  position: relative;
  height: var(--h);
  overflow: hidden;
  border-radius: 0.25rem;
  touch-action: pan-y;
}
.full {
  background: var(--s-full);
}
.boxes {
  display: flex;
  gap: 2px;
}
.boxes i {
  flex: 1 1 0;
  border-radius: 2px;
}
.mark {
  position: absolute;
  top: 0;
  bottom: 0;
  min-width: 4px;
  box-shadow: 0 0 0 1px var(--s-surface);
}
.down {
  background: var(--s-bad);
}
/* cut off with something else, and switched off by somebody (FR-NET-006) */
.behind {
  background: color-mix(in srgb, var(--s-bad) 38%, var(--s-surface));
}
.quiet {
  background: var(--s-line-strong);
}
.off {
  background: repeating-linear-gradient(-45deg, var(--s-line-strong) 0 2px, var(--s-surface) 2px 4px);
}
.axis {
  position: relative;
  height: 1.1rem;
  margin-top: 0.25rem;
  font-size: 0.6875rem;
  color: var(--s-ink-3);
}
.axis span {
  position: absolute;
  transform: translateX(-50%);
  white-space: nowrap;
}
.axis span:first-child {
  transform: none;
}
.axis span:last-child {
  transform: translateX(-100%);
}
/* Over the times below the bar, always inside it: at the left edge it starts there, at the right edge it ends there. */
.tip {
  position: absolute;
  z-index: 2;
  top: calc(var(--h) + 2px);
  left: calc(var(--at) * 100%);
  max-width: 100%;
  overflow: hidden;
  transform: translateX(calc(var(--at) * -100%));
  border: 1px solid var(--s-line-strong);
  border-radius: 0.25rem;
  background: var(--s-surface);
  padding: 0.1rem 0.45rem;
  font-size: 0.75rem;
  text-overflow: ellipsis;
  white-space: nowrap;
  pointer-events: none;
}
</style>
