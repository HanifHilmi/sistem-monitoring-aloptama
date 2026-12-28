<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { NetAftn, NetLine, NetLineCode } from '@/api/types'
import type { Locale } from '@/i18n'
import { formatDuration } from '@/utils/flags'
import { clock, ms, when, wires, type Wire } from '@/utils/network'

// The way out from the server, so a break shows where it is (FR-NET-004).
const props = defineProps<{ lines: NetLine[]; aftn: NetAftn | null; now: number }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)
const MARK: Record<Wire, string> = { ok: '✓', bad: '✕', off: '○' }
const of = (code: NetLineCode) => props.lines.find((l) => l.line === code)!

function end(code: NetLineCode) {
  const l = of(code)
  const w = wires(l).beyond
  const kind: Wire = l.state === 'down' ? 'bad' : w
  const time = l.since ? when(l.since, props.now, lc.value) : ''
  let note: string
  if (l.state === 'up') note = t(l.since_exact ? 'network.map.up' : 'network.map.upAtLeast', { time })
  else if (l.state === 'down')
    note = t('network.map.down', {
      time,
      long: formatDuration(Math.max(1, Math.floor((props.now - Date.parse(l.since!)) / 60_000)), t),
      where: t(`network.at.${l.cause}`),
    })
  else if (l.state === 'unknown') note = t('network.map.unknown', { time })
  else note = t(`network.map.none_${code}`)
  return {
    kind,
    wire: w,
    tag:
      w === 'ok' && l.delay_ms !== null
        ? `${ms(l.delay_ms, lc.value)} ms`
        : w === 'bad'
          ? t('network.map.broken')
          : '—',
    note,
  }
}
const ends = computed(() => ({ lan: end('lan'), wlan: end('wlan'), intranet: end('intranet') }))
const routers = computed(() => ({
  // the intranet answering proves the LAN's router works, whatever happened to the internet behind it
  lan: of('intranet').state === 'up' ? 'ok' : wires(of('lan')).router,
  wlan: wires(of('wlan')).router,
}))
const aftnEnd = computed(() => {
  const a = props.aftn
  if (!a || a.state === 'unknown')
    return { kind: 'off' as Wire, tag: '—', note: t('network.map.aftnUnknown') }
  if (a.state === 'stopped')
    return {
      kind: 'bad' as Wire,
      tag: t('network.map.aftnNotSent'),
      note: t('network.map.aftnStopped', { time: when(a.since!, props.now, lc.value) }),
    }
  return {
    kind: 'ok' as Wire,
    tag: t('network.map.aftnSent'),
    note: t('network.map.aftnLast', { last: when(a.last!, props.now, lc.value), next: clock(a.next!) }),
  }
})
</script>

<template>
  <div class="map" data-testid="net-map">
    <div class="node" style="grid-area: srv">{{ t('network.map.server') }}</div>
    <div class="wire" :class="routers.lan" style="grid-area: w1">
      <span class="tag">{{ MARK[routers.lan] }} LAN</span>
    </div>
    <div class="node" style="grid-area: r1">{{ t('network.map.router') }} LAN<small>Astinet</small></div>
    <div class="wire" :class="ends.lan.wire" style="grid-area: w2">
      <span class="tag num">{{ MARK[ends.lan.wire] }} {{ ends.lan.tag }}</span>
    </div>
    <div class="end" :class="ends.lan.kind" style="grid-area: e1" data-end="lan">
      <b>{{ t('network.map.internet') }} LAN</b><em class="num">{{ ends.lan.tag }}</em
      ><small>{{ ends.lan.note }}</small>
    </div>
    <div class="wire" :class="ends.intranet.wire" style="grid-area: w5">
      <span class="tag num">{{ MARK[ends.intranet.wire] }} {{ ends.intranet.tag }}</span>
    </div>
    <div class="end" :class="ends.intranet.kind" style="grid-area: e2" data-end="intranet">
      <b>{{ t('network.map.intranet') }}</b
      ><em class="num">{{ ends.intranet.tag }}</em
      ><small>{{ ends.intranet.note }}</small>
    </div>
    <div class="wire" :class="routers.wlan" style="grid-area: w3">
      <span class="tag">{{ MARK[routers.wlan] }} WLAN</span>
    </div>
    <div class="node" style="grid-area: r2">{{ t('network.map.router') }} WLAN<small>Indibiz</small></div>
    <div class="wire" :class="ends.wlan.wire" style="grid-area: w4">
      <span class="tag num">{{ MARK[ends.wlan.wire] }} {{ ends.wlan.tag }}</span>
    </div>
    <div class="end" :class="ends.wlan.kind" style="grid-area: e3" data-end="wlan">
      <b>{{ t('network.map.internet') }} WLAN</b><em class="num">{{ ends.wlan.tag }}</em
      ><small>{{ ends.wlan.note }}</small>
    </div>
    <template v-if="aftn">
      <div class="node" style="grid-area: awos">
        AWOS<small>{{ aftn.sender }}</small>
      </div>
      <div class="wire" :class="aftnEnd.kind" style="grid-area: w6">
        <span class="tag">{{ MARK[aftnEnd.kind] }} {{ aftnEnd.tag }}</span>
      </div>
      <div class="end" :class="aftnEnd.kind" style="grid-area: e4" data-end="aftn">
        <b>AFTN</b><small>{{ aftnEnd.note }}</small>
      </div>
    </template>
  </div>
</template>

<style scoped>
.map {
  display: grid;
  align-items: center;
  grid-template-areas: 'srv w1 r1 w2 e1' 'srv . r1 w5 e2' 'srv w3 r2 w4 e3' 'awos w6 w6 w6 e4';
  grid-template-columns: 10rem minmax(5rem, 1fr) 9rem minmax(5rem, 1fr) minmax(0, 20rem);
  row-gap: 0.6rem;
}
.node,
.end {
  border-radius: 0.5rem;
  padding: 0.55rem 0.8rem;
  font-size: 0.875rem;
  line-height: 1.3;
}
.node {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-self: stretch;
  border: 1px solid var(--s-line-strong);
  background: var(--s-sunken);
  font-weight: 500;
  text-align: center;
}
.node small,
.end small {
  display: block;
  font-size: 0.75rem;
  font-weight: 400;
  color: var(--s-ink-2);
}
.end {
  border: 1px solid var(--s-line);
  border-left: 3px solid var(--s-full);
}
.end.off {
  border-left-color: var(--s-line-strong);
}
.end.bad {
  border-color: color-mix(in srgb, var(--s-bad) 45%, var(--s-line));
  border-left-color: var(--s-bad);
  background: color-mix(in srgb, var(--s-bad) 10%, transparent);
}
.end b {
  font-weight: 600;
}
.end em {
  display: none;
  font-size: 0.75rem;
  font-style: normal;
  color: var(--s-ink-2);
}
.end.bad em {
  color: var(--s-bad-text);
}
.wire {
  position: relative;
  display: flex;
  min-height: 2rem;
  align-items: center;
  justify-content: center;
}
.wire::before {
  position: absolute;
  top: 50%;
  right: 0;
  left: 0;
  border-top: 2px solid var(--s-full);
  content: '';
}
.wire.bad::before {
  border-top: 2px dashed var(--s-bad);
}
.wire.off::before {
  border-top: 2px dotted var(--s-line-strong);
}
.tag {
  position: relative;
  background: var(--s-surface);
  padding: 0 0.5rem;
  font-size: 0.75rem;
  color: var(--s-ink);
}
.wire.bad .tag {
  font-weight: 600;
  color: var(--s-bad-text);
}
.wire.off .tag {
  color: var(--s-ink-2);
}
@media (width < 48rem) {
  .map {
    gap: 0.6rem;
    grid-template-areas: 'srv srv' 'r1 e1' 'r1 e2' 'r2 e3' 'awos e4';
    grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
  }
  .wire {
    display: none;
  }
  .end em {
    display: block;
  }
}
</style>
