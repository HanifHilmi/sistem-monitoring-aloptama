<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { TopoIcon as Icon } from '@/api/types'
import type { NewThing, TopologyBoard } from '@/composables/useTopologyBoard'
import TopoIcon from './TopoIcon.vue'

// What an Admin can put into the drawing (FR-REG-010): what SIMOLA has and isn't in it yet, and things that are only
// drawn. Dragged with the pointer, or added in the middle with Enter.
const props = defineProps<{ board: TopologyBoard }>()
const emit = defineEmits<{ take: [thing: NewThing, event: PointerEvent | null] }>()
const { t } = useI18n()
const waiting = computed(() => props.board.state.value.tray)
const PALETTE: { icon: Icon; key: string }[] = [
  { icon: 'hub', key: 'hub' },
  { icon: 'camera', key: 'camera' },
  { icon: 'radio', key: 'radio' },
  { icon: 'pc', key: 'pc' },
  { icon: 'cloud', key: 'cloud' },
  { icon: 'box', key: 'box' },
]
const drawn = (p: (typeof PALETTE)[number]): NewThing => ({
  from: 'palette',
  icon: p.icon,
  name: t(`topology.new.${p.key}`),
})
/** Enter and the space bar, not the click that follows a drag. */
const byKey = (e: MouseEvent, thing: NewThing) => {
  if (e.detail === 0) emit('take', thing, null)
}
</script>

<template>
  <aside
    class="flex flex-col gap-2 self-start rounded-lg border border-line bg-surface p-3.5"
    :aria-label="t('topology.tray.title')"
    data-testid="topology-tray"
  >
    <h2 class="eyebrow">{{ t('topology.tray.waiting', { n: waiting.length }) }}</h2>
    <button
      v-for="w in waiting"
      :key="`${w.kind}-${w.equipment?.id ?? w.site ?? ''}`"
      type="button"
      class="chip"
      data-testid="topology-chip"
      @pointerdown="emit('take', { from: 'tray', item: w }, $event)"
      @click="byKey($event, { from: 'tray', item: w })"
    >
      <TopoIcon :icon="w.icon" class="h-5 w-5 shrink-0 text-ink-2" />{{ w.name }}
    </button>
    <p class="text-xs text-ink-3">
      {{ waiting.length ? t('topology.tray.drag') : t('topology.tray.empty') }} {{ t('topology.tray.back') }}
    </p>
    <h2 class="eyebrow mt-2">{{ t('topology.tray.drawn') }}</h2>
    <div class="grid grid-cols-2 gap-1.5">
      <button
        v-for="p in PALETTE"
        :key="p.key"
        type="button"
        class="chip small"
        :data-palette="p.key"
        @pointerdown="emit('take', drawn(p), $event)"
        @click="byKey($event, drawn(p))"
      >
        <TopoIcon :icon="p.icon" class="h-5 w-5 shrink-0 text-ink-2" />{{ t(`topology.palette.${p.key}`) }}
      </button>
      <button
        type="button"
        class="chip small"
        data-palette="area"
        @pointerdown="emit('take', { from: 'area', name: t('topology.new.area') }, $event)"
        @click="byKey($event, { from: 'area', name: t('topology.new.area') })"
      >
        <TopoIcon icon="area" class="h-5 w-5 shrink-0 text-ink-2" />{{ t('topology.palette.area') }}
      </button>
      <button
        type="button"
        class="chip small"
        data-palette="runway"
        @pointerdown="emit('take', { from: 'runway' }, $event)"
        @click="byKey($event, { from: 'runway' })"
      >
        <TopoIcon icon="runway" class="h-5 w-5 shrink-0 text-ink-2" />{{ t('topology.runway') }}
      </button>
    </div>
    <p class="text-xs text-ink-3">{{ t('topology.tray.drawnNote') }}</p>
    <h2 class="eyebrow mt-2">{{ t('topology.tray.public') }}</h2>
    <p class="text-xs text-ink-2">{{ t('topology.tray.publicNote') }}</p>
  </aside>
</template>

<style scoped>
.chip {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 0.55rem;
  padding: 0.45rem 0.6rem;
  border: 1px solid var(--s-line-strong);
  border-radius: 0.375rem;
  background: var(--s-sunken);
  font-size: 0.8125rem;
  line-height: 1.3;
  text-align: left;
  cursor: grab;
  touch-action: none;
  user-select: none;
}
.chip:hover {
  border-color: var(--s-accent);
}
.chip.small {
  gap: 0.4rem;
  padding: 0.45rem;
  font-size: 0.75rem;
}
</style>
