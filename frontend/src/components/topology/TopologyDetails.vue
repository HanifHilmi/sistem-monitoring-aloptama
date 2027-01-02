<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'
import { SERVER_PLACE, type AwosNet } from '@/api/types'
import type { TopologyBoard } from '@/composables/useTopologyBoard'
import type { Locale } from '@/i18n'
import { whole } from '@/utils/awosNet'
import { pct } from '@/utils/format'
import { share, usual } from '@/utils/network'
import { equipmentPath, sitePath } from '@/utils/paths'
import { addressesOf, namesOf, neighbours } from '@/utils/topology'
import type { TopoStatus } from '@/utils/topologyStatus'
import { formatUtc } from '@/utils/time'

// One thing of the drawing, as a signed-in user reads it (FR-REG-010). An address is there for an Admin only: the server
// sends none to anybody else.
const props = defineProps<{
  system: string
  board: TopologyBoard
  status: TopoStatus | null
  awos: AwosNet | null
}>()
const emit = defineEmits<{ close: [] }>()
const { t, locale } = useI18n()
const node = computed(() => props.board.node.value)
const TEXT = { ok: 'text-ok', warn: 'text-warn', bad: 'text-bad', off: 'text-ink-2' } as const
const near = computed(() => (node.value ? neighbours(props.board.state.value, node.value.id) : []))
const e = computed(() => node.value?.equipment ?? null)
const place = computed(() =>
  e.value ? (e.value.place === SERVER_PLACE ? t('equipment.server') : e.value.place_name) : null,
)
const open = computed(() => {
  const n = node.value
  if (!n) return null
  if (e.value) return { to: equipmentPath(props.system, e.value.code), label: t('topology.open.equipment') }
  if (n.kind === 'site' && n.site)
    return { to: sitePath(props.system, n.site), label: t('topology.open.site') }
  if (n.kind === 'aftn' || n.kind === 'intranet') return { to: '/network', label: t('topology.open.network') }
  return null
})
/** What is known of it from inside the AWOS's own network (FR-NET-006). */
const inside = computed(() => {
  const d = props.awos?.devices.find((x) => x.id === e.value?.id)
  if (!d || !props.awos) return null
  const lc = locale.value as Locale
  const part = share(d.up, d.measured)
  return {
    how:
      d.via === 'tailscale'
        ? t('topology.inside.tailscale')
        : t('topology.inside.from', { pc: props.awos.computer?.name ?? '' }),
    // a CDP's status above says whether its data comes; here whether its computer answers
    now: d.cdp
      ? d.state === 'up'
        ? t('topology.status.answers', { ms: whole(d.delay_ms ?? 1) })
        : t(d.state === 'self' ? 'topology.status.silent' : 'topology.status.unknown')
      : null,
    online: d.via === 'tailscale',
    share: part === null ? null : `${pct(part, lc)}%`,
    usual: d.usual_ms && t('network.usually', { range: usual(d.usual_ms, lc) }),
    behind: props.awos.devices.filter((x) => x.before.includes(d.id)),
  }
})
const heading = ref<HTMLElement | null>(null)
watch(heading, (h) => h?.focus({ preventScroll: true }))
</script>

<template>
  <div v-if="node" class="text-sm">
    <button
      type="button"
      class="icon-btn absolute top-2.5 right-2.5"
      :aria-label="t('common.close')"
      @click="emit('close')"
    >
      ✕
    </button>
    <h2 ref="heading" tabindex="-1" class="pr-9 text-[0.9375rem] font-semibold outline-none">
      {{ node.name }}
    </h2>
    <p v-if="status" class="mt-0.5" :class="TEXT[status.tone]" data-testid="topology-status">
      <span aria-hidden="true">{{ status.tone === 'bad' ? '■' : status.tone === 'off' ? '○' : '●' }}</span>
      {{ status.text
      }}<template v-if="status.since"
        >, {{ t('topology.since', { time: formatUtc(status.since) }) }}</template
      >
    </p>
    <p v-else class="mt-0.5 text-ink-2" data-testid="topology-status">{{ t('topology.notMonitored') }}</p>
    <p v-if="node.kind === 'site' && status?.tone === 'bad'" class="mt-1.5 text-xs text-ink-2">
      {{ t('topology.siteSilent') }}
    </p>
    <dl class="mt-2.5 grid grid-cols-[6rem_1fr] gap-x-2 gap-y-1 text-[0.8125rem]">
      <template v-if="node.address">
        <dt class="text-ink-3">{{ t('topology.address') }}</dt>
        <dd class="num break-all" data-testid="topology-address">
          <span v-for="a in addressesOf(node.address)" :key="a" class="block">{{ a }}</span>
        </dd>
      </template>
      <template v-if="inside">
        <dt class="text-ink-3">{{ t('topology.inside.title') }}</dt>
        <dd data-testid="topology-inside">
          {{ inside.how }}<template v-if="inside.now">: {{ inside.now }}</template>
        </dd>
        <template v-if="inside.share">
          <dt class="text-ink-3">{{ t('network.period.24h') }}</dt>
          <dd>
            {{
              t(inside.online ? 'topology.inside.online' : 'topology.inside.share', {
                share: inside.share,
              })
            }}<template v-if="inside.usual">, {{ inside.usual }}</template>
          </dd>
        </template>
        <template v-if="inside.behind.length">
          <dt class="text-ink-3">{{ t('topology.inside.behind') }}</dt>
          <dd>{{ namesOf(inside.behind) }}</dd>
        </template>
      </template>
      <template v-if="e">
        <dt class="text-ink-3">{{ t('equipment.place') }}</dt>
        <dd>{{ place }}</dd>
        <dt class="text-ink-3">{{ t('topology.parts') }}</dt>
        <dd>{{ e.parts ? t('topology.partCount', { n: e.parts }, e.parts) : t('topology.noParts') }}</dd>
      </template>
      <template v-if="near.length">
        <dt class="text-ink-3">{{ t('topology.connected') }}</dt>
        <dd>{{ namesOf(near) }}</dd>
      </template>
    </dl>
    <p v-if="e && !e.in_service" class="mt-2 text-xs text-warn">{{ t('topology.ended') }}</p>
    <p v-if="node.kind === 'free'" class="mt-2.5 text-xs text-ink-3">{{ t('topology.onlyDrawn') }}</p>
    <RouterLink v-if="open" :to="open.to" class="btn-primary mt-3">{{ open.label }}</RouterLink>
  </div>
</template>
