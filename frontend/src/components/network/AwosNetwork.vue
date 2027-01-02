<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { AwosDevice, AwosNet, NetPeriod } from '@/api/types'
import type { Locale } from '@/i18n'
import { useDisplayStore } from '@/stores/display'
import {
  allSilentSince,
  bothSides,
  faults,
  groupsOf,
  lastAnswering,
  markClass,
  markOf,
  switchedOff,
  takenAlong,
  whereText,
  whole,
} from '@/utils/awosNet'
import { formatDuration } from '@/utils/flags'
import { LEVEL_BG, pct } from '@/utils/format'
import { dayLabel, dayTicks, netLevel, share, span, ticks, usual, when } from '@/utils/network'
import { shortName } from '@/utils/systems'
import TimeStrip from './TimeStrip.vue'

// An AWOS's own network, as a computer inside it sees it (FR-NET-006, D:AWOSNET; approved from drawings on 2027-01-02).
// It stands under the drawing of its system's topology, where the devices are ticked.
const props = defineProps<{ net: AwosNet; period: NetPeriod; asOf: string }>()
const emit = defineEmits<{ period: [NetPeriod] }>()
const PERIODS: NetPeriod[] = ['24h', '7d', '30d']
const { t, locale } = useI18n()
const display = useDisplayStore()
const lc = computed(() => locale.value as Locale)
const now = computed(() => Date.parse(props.asOf))
const from = computed(() => Date.parse(props.net.from))
const length = computed(() => Date.parse(props.net.to) - from.value)
const system = computed(() => {
  const s = display.systems[props.net.system]
  return s ? shortName(s, lc.value) : props.net.system
})

const pc = computed(() => props.net.computer!)
const known = computed(() => pc.value.state === 'reporting')
const answering = computed(() => props.net.devices.filter((d) => d.state === 'up').length)
const groups = computed(() => groupsOf(props.net))
const wrong = computed(() => faults(props.net))
const allSince = computed(() => allSilentSince(props.net))
const at = (time: string) => when(time, now.value, lc.value)
const names = (devices: { name: string }[]) =>
  new Intl.ListFormat(lc.value === 'id' ? 'id-ID' : 'en-GB').format(devices.map((d) => d.name))

const head = computed((): { mark: string; tone: string; text: string; note: string } => {
  const off = (key: string) => ({ mark: '○', tone: 'text-warn', text: t(key, { pc: pc.value.name }) })
  if (pc.value.state === 'none') return { ...off('awosNet.head.none'), note: '' }
  if (pc.value.state === 'silent')
    return { ...off('awosNet.head.silent'), note: t('network.since', { time: at(pc.value.since!) }) }
  const bad = { mark: '✕', tone: 'text-bad' }
  if (allSince.value)
    return { ...bad, text: t('awosNet.head.all'), note: t('network.since', { time: at(allSince.value) }) }
  if (wrong.value.length) {
    const first = wrong.value.map((d) => d.since ?? props.asOf).sort()[0]!
    const n = wrong.value.length
    return { ...bad, text: t('awosNet.head.down', { n }, n), note: t('network.since', { time: at(first) }) }
  }
  const away = switchedOff(props.net)
  const n = props.net.devices.length
  return away.length
    ? {
        mark: '✓',
        tone: 'text-ok',
        text: t('awosNet.head.fine'),
        note: `· ${t('awosNet.head.away', { names: names(away) })}`,
      }
    : { mark: '✓', tone: 'text-ok', text: t('awosNet.head.up'), note: `· ${t('awosNet.devices', { n }, n)}` }
})

/** One fault in words: what, since when, what it took along, and where to look. */
const notes = computed(() => {
  if (!known.value || allSince.value) return []
  return wrong.value.map((d) => {
    const since = d.since ?? props.asOf
    const minutes = Math.max(1, Math.round((now.value - Date.parse(since)) / 60_000))
    const along = takenAlong(props.net, d)
    const near = lastAnswering(props.net, d)
    const side = props.net.cdps.find((c) => c.id === d.id)
    // a CDP is seen from two sides: whether its computer runs is the first thing to know
    const says = side ? bothSides(side.simola, d.state) : null
    const where =
      says === 'inside' || says === 'nobody'
        ? t(`awosNet.where.${says}`, { name: d.name })
        : near
          ? t(`awosNet.where.${whereText(d)}`, { near: near.name, name: d.name })
          : t('awosNet.where.own', { name: d.name })
    return {
      id: d.id,
      title: t(says === 'inside' ? 'awosNet.silentInside' : 'awosNet.silent', {
        name: d.name,
        pc: pc.value.name,
        time: at(since),
        long: formatDuration(minutes, t),
      }),
      text: [along.length ? t('awosNet.along', { names: names(along) }, along.length) : '', where].join(' '),
    }
  })
})

const DOT = {
  up: ['●', 'text-ok'],
  down: ['✕', 'text-bad'],
  quiet: ['○', 'text-ink-2'],
  behind: ['–', 'text-ink-2'],
  off: ['○', 'text-ink-3'],
} as const
function value(d: AwosDevice): string {
  if (d.state === 'up') return d.delay_ms === null ? t('awosNet.present') : `${whole(d.delay_ms)} ms`
  return d.state === 'unknown' || d.state === 'none' ? '—' : t(`awosNet.now.${d.state}`)
}

// ---------------------------------------------------------------------------------------------- the strips
const marks = (d: AwosDevice) =>
  d.runs.map((r) => ({
    left: ((Date.parse(r.from) - from.value) / length.value) * 100,
    width: ((Date.parse(r.to) - Date.parse(r.from)) / length.value) * 100,
    class: markClass(d, r.kind),
  }))
const boxes = (d: AwosDevice) =>
  d.days?.map((x) => {
    if (!x.measured) return 'off'
    const level = netLevel(x.up, x.measured)
    return !d.alert && (level === 'warn' || level === 'bad') ? 'quiet' : LEVEL_BG[level]
  })
const axis = computed(() => {
  const days = props.net.devices[0]?.days
  return days
    ? dayTicks(
        days.map((d) => d.day),
        now.value,
        lc.value,
      )
    : ticks(props.net.from, props.net.to, now.value, lc.value, t('network.now'))
})
function why(r: AwosDevice['runs'][number]): string {
  if (r.kind === 'off') return t('network.legend.off')
  if (r.kind === 'all') return t('awosNet.read.all')
  const other = props.net.devices.find((x) => x.id === r.before)
  if (r.kind === 'before' && other) return t('awosNet.read.before', { name: other.name })
  return t('awosNet.legend.down')
}
function read(d: AwosDevice, where: number): string {
  if (d.days) {
    const x = d.days[Math.floor(where * d.days.length)]!
    const day = dayLabel(`${x.day}T00:00:00Z`, now.value, lc.value)
    if (!x.measured) return `${day} · ${t('network.legend.off')}`
    const lost = x.measured - x.up
    const said = lost ? t('awosNet.read.lost', { time: formatDuration(lost, t) }) : t('awosNet.read.always')
    return `${day} · ${pct(share(x.up, x.measured), lc.value)}% · ${said}`
  }
  const time = from.value + where * length.value
  const near = length.value * 0.004 // a short one is drawn a little wider than it is
  const r = d.runs.find((x) => time >= Date.parse(x.from) - near && time < Date.parse(x.to) + near)
  if (!r) return `${when(time, now.value, lc.value)} · ${t('awosNet.legend.up')}`
  const minutes = Math.round((Date.parse(r.to) - Date.parse(r.from)) / 60_000)
  return `${span(r.from, r.to, now.value, lc.value, '')} (${formatDuration(minutes, t)}) · ${why(r)}`
}

// ---------------------------------------------------------------------------------------------- the CDPs
const LEFT = {
  data: ['yes', '✓'],
  answers: ['yes', '✓'],
  lost: ['no', '✕'],
  unknown: ['na', '○'],
} as const
const cdps = computed(() =>
  props.net.cdps.flatMap((c) => {
    const d = props.net.devices.find((x) => x.id === c.id)
    if (!d) return []
    const simola = c.simola ?? 'unknown'
    const silent = d.state === 'self' || d.state === 'before'
    return [
      {
        id: c.id,
        code: c.code,
        left: { class: LEFT[simola][0], text: `${LEFT[simola][1]} ${t(`awosNet.simola.${simola}`)}` },
        right:
          d.state === 'up'
            ? { class: 'yes', text: `✓ ${value(d)}` }
            : silent
              ? { class: 'no', text: `✕ ${t('awosNet.now.self')}` }
              : { class: 'na', text: `○ ${t('network.legend.off')}` },
        says: bothSides(c.simola, d.state),
      },
    ]
  }),
)
// What the sentences at the top haven't said already
const sides = computed(() =>
  (['way', 'nobody', 'inside'] as const).flatMap((says) => {
    const about = cdps.value
      .filter((c) => c.says === says && !notes.value.some((n) => n.id === c.id))
      .map((c) => ({ name: c.code }))
    return about.length ? [{ says, names: names(about), n: about.length }] : []
  }),
)
</script>

<template>
  <section
    class="rounded-lg border border-line bg-surface"
    :aria-label="`${t('awosNet.title')} ${system}`"
    :data-testid="`awos-net-${net.system}`"
  >
    <header class="flex flex-wrap items-start justify-between gap-3 p-4 sm:p-5">
      <div class="min-w-0">
        <h2 class="text-sm font-semibold">
          {{ t('awosNet.title') }}
          <span class="font-normal text-ink-2">· {{ t('awosNet.from', { system, pc: pc.name }) }}</span>
        </h2>
        <p class="text-xs" :class="head.tone" data-testid="awos-net-head">
          <span aria-hidden="true">{{ head.mark }}</span> {{ head.text }}
          <span class="text-ink-3">{{ head.note }}</span>
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-x-5 gap-y-3">
        <div class="seg" role="group" :aria-label="t('period.label')">
          <button
            v-for="p in PERIODS"
            :key="p"
            type="button"
            :aria-pressed="period === p"
            @click="emit('period', p)"
          >
            {{ t(`network.period.${p}`) }}
          </button>
        </div>
        <p class="text-right max-sm:text-left" data-testid="awos-net-count">
          <span class="num text-2xl font-semibold"
            >{{ known ? answering : '—'
            }}<span class="text-sm text-ink-2">/{{ net.devices.length }}</span></span
          >
          <span class="block text-[0.6875rem] text-ink-3">{{ t('awosNet.answering') }}</span>
        </p>
      </div>
    </header>

    <div v-for="n in notes" :key="n.id" class="note bad" data-testid="awos-net-note">
      <b>{{ n.title }}</b> {{ n.text }}
    </div>
    <div v-if="known && allSince" class="note bad" data-testid="awos-net-note">
      <b>{{ t('awosNet.allSilent', { pc: pc.name, time: at(allSince) }) }}</b>
      {{ t('awosNet.allSilentText') }}
    </div>
    <div v-if="!known" class="note warn" data-testid="awos-net-note">
      <b>{{ t('awosNet.unknown') }}</b>
      {{ t(pc.state === 'none' ? 'awosNet.noneText' : 'awosNet.silentText', { pc: pc.name }) }}
    </div>

    <div class="px-4 pb-4 sm:px-5">
      <template v-for="g in groups" :key="g.radio?.id ?? 0">
        <h3 class="mt-3.5 mb-1.5 text-xs font-medium text-ink-2 first:mt-0">
          {{
            g.radio
              ? g.radio.area
                ? t('awosNet.group.area', { area: g.radio.area, name: g.radio.name })
                : t('awosNet.group.radio', { name: g.radio.name })
              : t('awosNet.group.cable')
          }}
        </h3>
        <div
          v-for="d in g.devices"
          :key="d.id"
          class="lane"
          :data-testid="`awos-device-${d.id}`"
          :data-state="markOf(d)"
        >
          <span class="flex min-w-0 items-baseline gap-2">
            <span class="w-3 shrink-0 text-center text-xs" :class="DOT[markOf(d)][1]" aria-hidden="true">{{
              DOT[markOf(d)][0]
            }}</span>
            <span class="truncate" :title="d.name">{{ d.name }}</span>
          </span>
          <TimeStrip
            class="strip"
            thin
            :label="t('network.stripLabel', { name: d.name, period: t(`network.period.${period}`) })"
            :axis="[]"
            :marks="marks(d)"
            :boxes="boxes(d)"
            :empty="!d.measured"
            :read="(x: number) => read(d, x)"
          />
          <span
            class="num text-right whitespace-nowrap"
            :class="markOf(d) === 'down' ? 'text-bad' : 'text-ink'"
            :title="d.usual_ms ? t('network.usually', { range: usual(d.usual_ms, lc) }) : undefined"
            >{{ value(d) }}</span
          >
          <span class="num text-right text-xs whitespace-nowrap text-ink-2">{{
            d.measured ? `${pct(share(d.up, d.measured), lc)}%` : '—'
          }}</span>
        </div>
      </template>
      <div class="lane" aria-hidden="true">
        <span class="max-sm:hidden" />
        <span class="strip axis num"
          ><span v-for="(a, i) in axis" :key="i" :style="{ left: `${a.at}%` }">{{ a.label }}</span></span
        >
      </div>
    </div>

    <div v-if="cdps.length" class="border-t border-line p-4 sm:p-5" data-testid="awos-net-cdps">
      <h3 class="mb-3 text-xs font-semibold">
        {{ t('awosNet.sides.title') }}
        <span class="font-normal text-ink-2">· {{ t('awosNet.sides.how') }}</span>
      </h3>
      <div class="two">
        <template v-for="c in cdps" :key="c.code">
          <span class="node">SIMOLA</span>
          <span class="wire" :class="c.left.class"
            ><em>{{ c.left.text }}</em></span
          >
          <span class="node font-semibold">{{ c.code }}</span>
          <span class="wire" :class="c.right.class"
            ><em>{{ c.right.text }}</em></span
          >
          <span class="node">{{ pc.name }}</span>
        </template>
      </div>
      <p v-for="s in sides" :key="s.says" class="mt-3 text-sm" data-testid="awos-net-sides">
        <b :class="s.says === 'nobody' ? 'text-bad' : 'text-warn'">{{
          t(`awosNet.sides.${s.says}`, { names: s.names }, s.n)
        }}</b>
        {{ t(`awosNet.sides.${s.says}Text`, { pc: pc.name }) }}
      </p>
    </div>

    <p class="flex flex-wrap gap-x-5 gap-y-1 border-t border-line px-4 py-3 text-xs text-ink-2 sm:px-5">
      <template v-if="period === '30d'">
        <span v-for="l in ['full', 'good', 'warn', 'bad'] as const" :key="l" class="flex items-center gap-1.5"
          ><i class="key" :class="LEVEL_BG[l]" />{{ t(`network.legend.${l}`) }}</span
        >
      </template>
      <template v-else>
        <span class="flex items-center gap-1.5"><i class="key bg-full" />{{ t('awosNet.legend.up') }}</span>
        <span class="flex items-center gap-1.5"><i class="key bg-bad" />{{ t('awosNet.legend.down') }}</span>
        <span class="flex items-center gap-1.5"
          ><i class="key behind" />{{ t('awosNet.legend.behind') }}</span
        >
      </template>
      <span class="flex items-center gap-1.5"><i class="key quiet" />{{ t('awosNet.legend.quiet') }}</span>
      <span class="flex items-center gap-1.5"><i class="key off" />{{ t('network.legend.off') }}</span>
      <span class="text-ink-3">{{ t('awosNet.footnote') }}</span>
    </p>
  </section>
</template>

<style scoped>
.note {
  margin: 0 1.25rem 1rem;
  border-left: 3px solid var(--s-bad);
  border-radius: 0.25rem;
  background: var(--s-sunken);
  padding: 0.6rem 0.9rem;
  font-size: 0.8125rem;
}
.note.warn {
  border-color: var(--s-warn);
}
.lane {
  display: grid;
  grid-template-columns: 11.5rem minmax(0, 1fr) 7.5rem 4.2rem;
  align-items: center;
  column-gap: 0.9rem;
  padding: 0.2rem 0;
  font-size: 0.8125rem;
}
.axis {
  position: relative;
  height: 1.1rem;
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
.key {
  width: 0.75rem;
  height: 0.75rem;
  border-radius: 0.125rem;
}
.behind {
  background: color-mix(in srgb, var(--s-bad) 38%, var(--s-surface));
}
.quiet {
  background: var(--s-line-strong);
}
.off {
  background: repeating-linear-gradient(-45deg, var(--s-line-strong) 0 2px, var(--s-surface) 2px 4px);
}
.two {
  display: grid;
  grid-template-columns: 7rem minmax(4rem, 1fr) 7rem minmax(4rem, 1fr) minmax(7rem, auto);
  align-items: center;
  row-gap: 0.5rem;
}
.node {
  border: 1px solid var(--s-line-strong);
  border-radius: 0.5rem;
  background: var(--s-sunken);
  padding: 0.4rem 0.5rem;
  font-size: 0.8125rem;
  text-align: center;
}
.wire {
  position: relative;
  display: flex;
  justify-content: center;
}
.wire::before {
  content: '';
  position: absolute;
  top: 50%;
  left: 0;
  right: 0;
  border-top: 2px solid var(--c);
}
.wire em {
  position: relative;
  background: var(--s-surface);
  padding: 0 0.5rem;
  font-size: 0.75rem;
  font-style: normal;
  white-space: nowrap;
}
.wire.no em {
  color: var(--s-bad-text);
}
.yes {
  --c: var(--s-full);
}
.no {
  --c: var(--s-bad);
}
.na {
  --c: var(--s-line-strong);
}
.no::before,
.na::before {
  border-top-style: dashed;
}
@media (max-width: 640px) {
  .note {
    margin-inline: 1rem;
  }
  .lane {
    grid-template-columns: minmax(0, 1fr) auto auto;
    row-gap: 0.2rem;
    padding: 0.35rem 0;
  }
  .strip {
    grid-column: 1 / -1;
    order: 4;
  }
  .two {
    grid-template-columns: auto minmax(2.5rem, 1fr) auto minmax(2.5rem, 1fr) minmax(auto, 5.5rem);
  }
  .node {
    padding: 0.3rem;
    font-size: 0.6875rem;
  }
  .wire em {
    padding: 0 0.15rem;
    font-size: 0.6875rem;
    white-space: normal;
    text-align: center;
  }
}
</style>
