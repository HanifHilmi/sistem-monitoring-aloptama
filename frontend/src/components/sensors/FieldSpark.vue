<script setup lang="ts">
// A field's trend over the chart window, stretched to its tile: gaps break the line, the mean is a dashed line, and
// the lowest and highest readings are marked where they happened (hollow and filled dot), the latest at the end.
// Dots instead of a line for fields charted as dots (wind direction, cloud base). A direction (`center` given) is
// drawn on a circle cut open opposite its mean: the mean is the middle, ±180° the edges, so winds either side of
// north stay together instead of jumping between the top and the bottom; it has no lowest or highest reading.
import { computed } from 'vue'

const props = defineProps<{
  values: (number | null)[]
  mean?: number | null
  height?: number
  dots?: boolean
  /** a direction's mean (degrees): the middle of the scale */
  center?: number | null
}>()
const H = computed(() => props.height ?? 34)
const W = 200

const circular = computed(() => props.center !== null && props.center !== undefined)
// a direction as its signed difference from the centre, in [-180, 180)
const pos = (v: number) => (circular.value ? ((((v - props.center! + 540) % 360) + 360) % 360) - 180 : v)
const nums = computed(() => props.values.filter((v): v is number => v !== null && Number.isFinite(v)))
const lo = computed(() => (circular.value ? -180 : Math.min(...nums.value.map(pos))))
const hi = computed(() => (circular.value ? 180 : Math.max(...nums.value.map(pos))))
const span = computed(() => hi.value - lo.value || 1)
const x = (i: number) => (props.values.length > 1 ? (i / (props.values.length - 1)) * W : 0)
const y = (v: number) => 3 + (H.value - 6) * (1 - (pos(v) - lo.value) / span.value)
const paths = computed(() => {
  if (nums.value.length < 2) return []
  // dots: a zero-length segment per reading, drawn as a dot by the round cap
  if (props.dots)
    return [
      props.values
        .map((v, i) => (v === null || !Number.isFinite(v) ? '' : `M${x(i).toFixed(1)} ${y(v).toFixed(1)}h0`))
        .join(''),
    ]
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
const extreme = (pick: (a: number, b: number) => boolean) =>
  nums.value.reduce((best, v) => (pick(pos(v), pos(best)) ? v : best), nums.value[0]!)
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
const meanLine = computed(() => (circular.value ? props.center! : props.mean))
</script>

<template>
  <div class="relative w-full" :style="{ height: `${H}px` }" aria-hidden="true">
    <svg
      :viewBox="`0 0 ${W} ${H}`"
      preserveAspectRatio="none"
      class="absolute inset-0 h-full w-full overflow-visible"
    >
      <line
        v-if="meanLine !== null && meanLine !== undefined && nums.length > 1"
        x1="0"
        :x2="W"
        :y1="y(meanLine)"
        :y2="y(meanLine)"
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
        :stroke-width="dots ? 2.5 : 1.5"
        :stroke-linecap="dots ? 'round' : undefined"
        :stroke-opacity="dots ? 0.6 : undefined"
        stroke-linejoin="round"
        vector-effect="non-scaling-stroke"
      />
    </svg>
    <template v-if="nums.length > 1">
      <template v-if="!circular">
        <span class="dot border-[1.5px] border-current bg-surface" :style="mark(extreme((a, b) => a < b))" />
        <span class="dot bg-current" :style="mark(extreme((a, b) => a > b))" />
      </template>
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
