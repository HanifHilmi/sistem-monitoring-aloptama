<script setup lang="ts">
// A field's trend over the chart window, stretched to its tile: gaps break the line, the mean is a dashed line, and
// the lowest and highest readings are marked where they happened (hollow and filled dot), the latest at the end.
import { computed } from 'vue'

const props = defineProps<{ values: (number | null)[]; mean?: number | null; height?: number }>()
const H = computed(() => props.height ?? 34)
const W = 200

const nums = computed(() => props.values.filter((v): v is number => v !== null && Number.isFinite(v)))
const lo = computed(() => Math.min(...nums.value))
const hi = computed(() => Math.max(...nums.value))
const span = computed(() => hi.value - lo.value || 1)
const x = (i: number) => (props.values.length > 1 ? (i / (props.values.length - 1)) * W : 0)
const y = (v: number) => 3 + (H.value - 6) * (1 - (v - lo.value) / span.value)
const paths = computed(() => {
  if (nums.value.length < 2) return []
  const segs: string[] = []
  let cur = ''
  props.values.forEach((v, i) => {
    if (v === null || !Number.isFinite(v)) {
      if (cur) segs.push(cur)
      cur = ''
      return
    }
    cur += `${cur ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`
  })
  if (cur) segs.push(cur)
  return segs
})
const mark = (v: number) => {
  const i = props.values.indexOf(v)
  return { left: `${(x(i) / W) * 100}%`, top: `${y(v)}px` }
}
const last = computed(() => {
  for (let i = props.values.length - 1; i >= 0; i--) {
    const v = props.values[i]
    if (v !== null && v !== undefined && Number.isFinite(v))
      return { left: `${(x(i) / W) * 100}%`, top: `${y(v)}px` }
  }
  return null
})
</script>

<template>
  <div class="relative w-full" :style="{ height: `${H}px` }" aria-hidden="true">
    <svg
      :viewBox="`0 0 ${W} ${H}`"
      preserveAspectRatio="none"
      class="absolute inset-0 h-full w-full overflow-visible"
    >
      <line
        v-if="mean !== null && mean !== undefined && nums.length > 1"
        x1="0"
        :x2="W"
        :y1="y(mean)"
        :y2="y(mean)"
        stroke="var(--s-ink-3)"
        stroke-width="1"
        stroke-dasharray="3 3"
        vector-effect="non-scaling-stroke"
      />
      <path
        v-for="(d, i) in paths"
        :key="i"
        :d="d"
        fill="none"
        stroke="currentColor"
        stroke-width="1.5"
        stroke-linejoin="round"
        vector-effect="non-scaling-stroke"
      />
    </svg>
    <template v-if="nums.length > 1">
      <span class="dot border-[1.5px] border-current bg-surface" :style="mark(lo)" />
      <span class="dot bg-current" :style="mark(hi)" />
      <span v-if="last" class="dot h-[7px] w-[7px] bg-accent ring-2 ring-surface" :style="last" />
    </template>
  </div>
</template>

<style scoped>
.dot {
  position: absolute;
  width: 6px;
  height: 6px;
  border-radius: 9999px;
  transform: translate(-50%, -50%);
}
</style>
