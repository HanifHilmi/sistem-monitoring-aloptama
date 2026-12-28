<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { NetPeriod, NetSpeed } from '@/api/types'
import type { Locale } from '@/i18n'
import { num } from '@/utils/format'
import { dayLabel, when } from '@/utils/network'

// The speed tests of a line (FR-NET-002): down above the middle, up below it, on the same scale for both lines.
const props = defineProps<{ speed: NetSpeed; period: NetPeriod; from: string; now: number; top: number }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const at = ref<number | null>(null)

const time = (i: number) => {
  const start = Date.parse(props.from) + i * props.speed.slot_minutes * 60_000
  return props.period === '30d' ? dayLabel(start, props.now, lc.value) : when(start, props.now, lc.value)
}
/** The bar pointed at; otherwise the last test, or the middle value of the period. */
const shown = computed(() => {
  const s = at.value === null ? null : props.speed.slots[at.value]
  if (s && at.value !== null)
    return { down: s.down, up: s.up, failed: s.down === null, label: time(at.value) }
  if (props.period !== '24h' && props.speed.median)
    return { ...props.speed.median, failed: false, label: t(`network.period.${props.period}`) }
  const last = props.speed.last
  return last && { ...last, failed: last.failed !== null, label: when(last.time, props.now, lc.value) }
})
const height = (v: number | null) => `${((v ?? 0) / props.top) * 50}%`
const about = computed(() =>
  shown.value
    ? t('network.speed.about', {
        down: num(shown.value.down, lc.value, 1, true),
        up: num(shown.value.up, lc.value, 1, true),
        time: shown.value.label,
      })
    : t('network.speed.none'),
)
</script>

<template>
  <div class="border-t border-line pt-3">
    <div class="flex flex-wrap items-baseline justify-between gap-x-4">
      <h4 class="text-xs font-medium text-ink-2">
        {{ t('network.speed.title') }}
        <span class="font-normal text-ink-3">{{ t(`network.speed.each.${period}`) }}</span>
      </h4>
      <p v-if="shown" class="num text-xs text-ink-2" data-testid="net-speed-read">
        <span v-if="shown.failed" class="text-bad">✕ {{ t('network.speed.failed') }}</span>
        <template v-else>
          ↓ <b class="text-sm text-ink">{{ num(shown.down, lc, 1, true) }}</b> ↑
          <b class="text-sm text-ink">{{ num(shown.up, lc, 1, true) }}</b> Mbps
        </template>
        <span class="text-ink-3">{{ ' ' + shown.label }}</span>
      </p>
    </div>
    <p v-if="!speed.last" class="mt-2 text-xs text-ink-3">{{ t('network.speed.none') }}</p>
    <div v-else class="mt-2 grid grid-cols-[2.6rem_minmax(0,1fr)] gap-x-2 gap-y-1">
      <span class="col-start-2 text-[0.6875rem] text-ink-2">{{ t('network.speed.down') }}</span>
      <div class="num relative h-32 text-right text-[0.6875rem] text-ink-3" aria-hidden="true">
        <span class="absolute top-0 right-0 -translate-y-1/2">{{ top }}</span>
        <span class="absolute top-1/2 right-0 -translate-y-1/2">0</span>
        <span class="absolute right-0 bottom-0 translate-y-1/2">{{ top }}</span>
      </div>
      <div class="speed relative h-32" role="img" :aria-label="about" @pointerleave="at = null">
        <div
          v-for="(s, i) in speed.slots"
          :key="i"
          class="bar"
          :class="{ on: at === i && s }"
          @pointerenter="at = i"
          @pointerdown="at = i"
        >
          <template v-if="s && s.down !== null">
            <i class="d" :style="{ height: height(s.down) }" /><i
              class="u"
              :style="{ height: height(s.up) }"
            />
          </template>
          <span v-else-if="s" class="x">✕</span>
        </div>
      </div>
      <span class="col-start-2 text-[0.6875rem] text-ink-2">{{ t('network.speed.up') }}</span>
    </div>
  </div>
</template>

<style scoped>
.speed {
  display: flex;
  border-top: 1px dashed var(--s-line);
  border-bottom: 1px dashed var(--s-line);
  background: linear-gradient(var(--s-line-strong), var(--s-line-strong)) 0 50% / 100% 1px no-repeat;
}
/* The gap between bars belongs to them, so pointing never falls between two. */
.bar {
  position: relative;
  min-width: 0;
  flex: 1 1 0;
}
.bar i {
  position: absolute;
  right: 1px;
  left: 1px;
}
.d {
  bottom: calc(50% + 1px);
  border-radius: 2px 2px 0 0;
  background: var(--s-accent);
}
.u {
  top: calc(50% + 1px);
  border-radius: 0 0 2px 2px;
  background: color-mix(in srgb, var(--s-accent) 65%, var(--s-surface));
}
.on {
  background: color-mix(in srgb, var(--s-accent) 18%, transparent);
}
.x {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  background: var(--s-surface);
  font-size: 0.6875rem;
  color: var(--s-bad-text);
}
</style>
