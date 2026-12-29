<script setup lang="ts">
// The system's own web page as it looks now (FR-PIC-003): the newest picture, its time and where it comes from. Opens
// large, with the saved picture of each day. For signed-in users only.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { Pictures, SystemInfo } from '@/api/types'
import { useLoader } from '@/composables/useLoader'
import { usePolling } from '@/composables/usePolling'
import { isAws } from '@/composables/useTerms'
import type { Locale } from '@/i18n'
import { dataUrl, monthOf } from '@/utils/pictures'
import type { Period } from '@/utils/time'
import PictureDialog from './PictureDialog.vue'
import { pictureTime, sourceKey, stateKey } from './words'

const props = defineProps<{ code: string; info: SystemInfo; period: Period }>()
const { t, te, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

const month = computed(() => monthOf(props.period))
const list = useLoader<Pictures>(() => api.pictures(props.code, month.value.from, month.value.to))
watch(month, (a, b) => {
  if (a.from !== b.from) void list.load({ silent: true })
})
usePolling(() => list.load({ silent: true }), 60_000)

const latest = computed(() => list.data.value?.latest ?? null)
const blob = ref<Blob | null>(null)
const url = ref('')
const failed = ref(false)
watch(
  () => latest.value?.taken_at,
  async (taken) => {
    if (!taken) return
    try {
      const got = await api.picture(props.code, 'latest')
      url.value = await dataUrl(got)
      blob.value = got
      failed.value = false
    } catch {
      failed.value = !url.value // a picture that is there already stays
    }
  },
)

const aws = computed(() => isAws(props.info))
const source = computed(() => t(sourceKey(aws.value), { cdp: latest.value?.cdp ?? '' }))
const every = computed(() => {
  const n = list.data.value?.every_min ?? 5
  return n >= 60 ? t('pictures.everyHours') : t('pictures.every', { n })
})
const warning = computed(() => (latest.value ? stateKey(latest.value) : null))
/** What the page shows of a sensor that is marked as broken can't be used (D:MARK). */
const broken = computed(() =>
  (list.data.value?.broken ?? []).map((b) => {
    const site = props.info.sites.find((s) => s.slug === b.site)
    const name = site?.components.find((c) => c.type === b.component)?.name[lc.value] ?? b.component
    const sensor = props.info.sites.length > 1 && site ? `${name} ${site.name[lc.value]}` : name
    const time = new Intl.DateTimeFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', {
      dateStyle: 'long',
      timeZone: 'UTC',
    }).format(new Date(b.since))
    // some pages show such a sensor's value under another name: AWS Digi's level sensor as the evaporation
    const own = `pictures.brokenAs.${b.component}`
    const text = te(own) ? t(own, { time }) : t('pictures.broken', { sensor, time })
    return { text, since: b.since }
  }),
)
const taken = computed(() => (latest.value?.taken_at ? pictureTime(latest.value.taken_at, lc.value) : ''))

/** the large view: closed, or open on the newest picture or a saved day */
const open = ref<'latest' | string | null>(null)
const newestSaved = computed(() => list.data.value?.days.at(-1)?.day)
</script>

<template>
  <section
    class="rounded-lg border border-line bg-surface p-3"
    :aria-label="t('pictures.title')"
    data-testid="picture-card"
  >
    <header class="flex items-baseline justify-between gap-2">
      <h2 class="eyebrow">{{ t('pictures.title') }}</h2>
      <span v-if="latest && !warning" class="flex items-center gap-1.5 text-[0.6875rem] text-ink-2">
        <span class="h-2 w-2 rounded-full bg-good" aria-hidden="true" />{{ t('pictures.latest') }}
      </span>
    </header>
    <p v-if="warning" class="mt-1.5 text-[0.6875rem] text-warn" role="status" data-testid="picture-warning">
      <span aria-hidden="true">! </span>{{ t(warning) }}
    </p>

    <p v-if="list.error.value && !list.data.value" class="mt-2 text-xs text-warn">{{ t('common.error') }}</p>
    <div
      v-else-if="!list.data.value || (latest?.taken_at && !url && !failed)"
      class="mt-2 aspect-[3/2] animate-pulse rounded-md bg-sunken"
      aria-busy="true"
    />
    <p v-else-if="!latest?.taken_at" class="mt-2 text-xs text-ink-3">{{ t('pictures.notYet') }}</p>
    <template v-else>
      <p v-if="failed" class="mt-2 text-xs text-warn">{{ t('pictures.failed') }}</p>
      <button
        v-else
        type="button"
        class="mt-2 block w-full cursor-zoom-in overflow-hidden rounded-md border border-line hover:border-line-strong"
        :aria-label="t('pictures.open')"
        @click="open = 'latest'"
      >
        <img
          :src="url"
          :alt="t('pictures.alt', { system: info.name[lc], time: taken })"
          class="block w-full"
          :class="warning ? 'opacity-55' : ''"
        />
      </button>
      <p class="num mt-2 text-[0.6875rem] text-ink-2">{{ t('pictures.taken', { time: taken }) }}</p>
      <p class="text-[0.6875rem] text-ink-3">{{ source }} · {{ every }}</p>
    </template>
    <p
      v-for="b in broken"
      :key="b.text"
      class="mt-1.5 text-[0.6875rem] text-warn"
      data-testid="picture-broken"
    >
      {{ b.text }}
    </p>
    <footer v-if="list.data.value" class="mt-2 flex justify-between gap-3 border-t border-line pt-2 text-xs">
      <button
        type="button"
        class="text-accent hover:underline disabled:text-ink-3 disabled:no-underline"
        :disabled="!url"
        @click="open = 'latest'"
      >
        {{ t('pictures.enlarge') }}
      </button>
      <button
        type="button"
        class="text-accent hover:underline disabled:text-ink-3 disabled:no-underline"
        :disabled="!newestSaved"
        @click="open = newestSaved ?? null"
      >
        {{ t('pictures.saved') }}
      </button>
    </footer>

    <PictureDialog
      v-if="open && list.data.value"
      v-model="open"
      :code="code"
      :name="info.name[lc]"
      :aws="aws"
      :month="month"
      :pictures="list.data.value"
      :newest="blob ? { blob, url } : null"
      :notes="broken"
      @close="open = null"
    />
  </section>
</template>
