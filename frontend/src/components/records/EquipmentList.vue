<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRouter } from 'vue-router'
import { SERVER_PLACE, type Equipment } from '@/api/types'
import { useServiceText } from '@/composables/useServiceText'
import SidePanel from '@/components/SidePanel.vue'
import { equipmentParts, partsSummary, sortParts } from '@/utils/parts'
import { equipmentPath } from '@/utils/paths'
import EquipmentForm from './EquipmentForm.vue'

// A system's supporting equipment by place (FR-REG-008). In no count; each piece opens its own page.
const props = defineProps<{ system: string; systemName: string; items: Equipment[] | null }>()
const { t } = useI18n()
const router = useRouter()
const serviceText = useServiceText()
const groups = computed(() => {
  const by = new Map<string, { place: string; name: string; items: Equipment[] }>()
  for (const e of props.items ?? []) {
    const name = e.place === SERVER_PLACE ? t('equipment.server') : e.place_name
    const g = by.get(e.place) ?? { place: e.place, name, items: [] }
    g.items.push(e)
    by.set(e.place, g)
  }
  return [...by.values()]
})
const summary = (e: Equipment) => partsSummary(sortParts(e.parts, equipmentParts(e.code)))
const adding = ref(false)
function added(e: Equipment) {
  adding.value = false
  void router.push(equipmentPath(props.system, e.code)) // its parts come next
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-wrap items-start gap-3">
      <p class="max-w-2xl min-w-0 flex-[1_1_16rem] text-sm text-ink-2">{{ t('equipment.intro') }}</p>
      <button type="button" class="btn-primary ml-auto py-1 text-xs" @click="adding = true">
        {{ t('equipment.add') }}
      </button>
    </div>
    <div v-if="!items" class="h-60 animate-pulse rounded-lg bg-sunken" aria-busy="true" />
    <p
      v-else-if="!items.length"
      class="rounded-lg border border-dashed border-line px-4 py-8 text-center text-sm text-ink-3"
    >
      {{ t('equipment.none') }}
    </p>
    <section
      v-for="g in groups"
      :key="g.place"
      class="overflow-hidden rounded-lg border border-line bg-surface"
      :aria-label="g.name"
    >
      <header class="border-b border-line bg-sunken/60 px-4 py-2">
        <h3 class="text-sm font-semibold">{{ g.name }}</h3>
      </header>
      <ul>
        <li
          v-for="e in g.items"
          :key="e.code"
          class="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-line px-4 py-2.5 last:border-0"
          data-testid="equipment-row"
        >
          <span class="min-w-0 flex-1 text-sm">
            {{ e.name }} <span class="num text-xs text-ink-3">· {{ e.code }}</span>
            <span v-if="e.parts.length" class="num block text-xs text-ink-2">
              {{ summary(e).model || '—' }}
              <template v-if="summary(e).serial">
                · {{ t('records.sn', { sn: summary(e).serial }) }}</template
              >
              <template v-if="summary(e).more">
                · {{ t('parts.more', { n: summary(e).more }, summary(e).more) }}</template
              >
            </span>
            <span v-else class="block text-xs text-ink-3">{{ t('parts.none') }}</span>
            <span v-if="serviceText(e).text" class="block text-xs" :class="serviceText(e).tone">{{
              serviceText(e).text
            }}</span>
          </span>
          <RouterLink :to="equipmentPath(system, e.code)" class="btn py-1 text-xs">{{
            t('records.open')
          }}</RouterLink>
        </li>
      </ul>
    </section>
    <SidePanel :open="adding" :title="t('equipment.add')" :subtitle="systemName" @close="adding = false">
      <EquipmentForm :system="system" @done="added" @cancel="adding = false" />
    </SidePanel>
  </div>
</template>
