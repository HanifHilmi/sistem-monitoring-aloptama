<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import type { TopoNode, TopoWaiting } from '@/api/types'
import { equipmentPath, sitePath } from '@/utils/paths'
import { addressesOf, byArea, namesOf, neighbours, type Drawing } from '@/utils/topology'
import type { TopoStatus } from '@/utils/topologyStatus'
import TopoIcon from './TopoIcon.vue'

// The same drawing as text (FR-REG-010): what stands where and what it is connected to. For phones, for a screen
// reader, and for whoever looks for a name.
const props = defineProps<{
  system: string
  drawing: Drawing
  waiting: TopoWaiting[]
  statuses: Record<string, TopoStatus>
  addresses: boolean
  details: boolean
}>()
const { t } = useI18n()
const TEXT = { ok: 'text-ok', warn: 'text-warn', bad: 'text-bad', off: 'text-ink-2' } as const
const groups = computed(() =>
  byArea(props.drawing).map((g) => ({
    key: g.area?.id ?? '',
    title: g.area ? g.area.label || t('topology.unnamedArea') : t('topology.noArea'),
    items: g.nodes.map((n) => ({
      n,
      to: props.details ? opens(n) : null,
      near: namesOf(neighbours(props.drawing, n.id)),
    })),
  })),
)
const equipment = computed(() => props.waiting.filter((w) => w.kind === 'equipment'))
function opens(n: TopoNode): string | null {
  if (n.equipment) return equipmentPath(props.system, n.equipment.code)
  if (n.kind === 'site' && n.site) return sitePath(props.system, n.site)
  return n.kind === 'aftn' || n.kind === 'intranet' ? '/network' : null
}
</script>

<template>
  <div
    class="gap-7 rounded-lg border border-line bg-surface px-4 pt-4 sm:columns-2 lg:columns-3"
    data-testid="topology-list"
  >
    <section v-for="g in groups" :key="g.key" :aria-label="g.title" class="break-inside-avoid pb-5">
      <h2 class="eyebrow mb-1">{{ g.title }} · {{ g.items.length }}</h2>
      <ul>
        <li v-for="i in g.items" :key="i.n.id" class="border-b border-line">
          <component
            :is="i.to ? RouterLink : 'div'"
            v-bind="i.to ? { to: i.to } : {}"
            class="flex min-h-11 items-center gap-2.5 py-2 text-sm"
            :class="i.to && 'hover:text-accent'"
          >
            <TopoIcon :icon="i.n.icon" class="h-5 w-5 shrink-0 text-ink-2" />
            <span class="min-w-0 flex-1">
              {{ i.n.name }}
              <template v-if="addresses">
                <span v-for="a in addressesOf(i.n.address)" :key="a" class="num block text-xs text-ink-2">{{
                  a
                }}</span>
              </template>
              <span v-if="i.near" class="block text-xs text-ink-3">{{
                t('topology.to', { names: i.near })
              }}</span>
            </span>
            <span
              v-if="statuses[i.n.id]"
              class="shrink-0 text-right text-xs"
              :class="TEXT[statuses[i.n.id]!.tone]"
              >{{ statuses[i.n.id]!.text }}</span
            >
          </component>
        </li>
      </ul>
    </section>
    <section v-if="equipment.length" :aria-label="t('topology.tray.title')" class="break-inside-avoid pb-5">
      <h2 class="eyebrow mb-1">{{ t('topology.tray.waiting', { n: equipment.length }) }}</h2>
      <ul>
        <li v-for="w in equipment" :key="w.equipment!.id" class="border-b border-line">
          <RouterLink
            :to="equipmentPath(system, w.equipment!.code)"
            class="flex min-h-11 items-center gap-2.5 py-2 text-sm hover:text-accent"
          >
            <TopoIcon :icon="w.icon" class="h-5 w-5 shrink-0 text-ink-2" />{{ w.name }}
          </RouterLink>
        </li>
      </ul>
    </section>
  </div>
</template>
