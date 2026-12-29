<script setup lang="ts">
// A picture in large, with a box for each day of the month: a saved picture, or a dashed box where the day has none
// (FR-PIC-003).
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api/client'
import type { Pictures } from '@/api/types'
import type { Locale } from '@/i18n'
import { saveBlob } from '@/utils/download'
import { dataUrl, dayBoxes, type DayBox } from '@/utils/pictures'
import { pictureTime, sourceKey, stateKey } from './words'

interface Shown {
  blob: Blob
  url: string
}
const props = defineProps<{
  code: string
  name: string
  aws: boolean
  month: { from: string; to: string }
  pictures: Pictures
  newest: Shown | null
  /** sensors marked as broken, and since when: they hold for every picture after that */
  notes: { text: string; since: string }[]
}>()
/** 'latest' or a UTC day */
const which = defineModel<string | null>({ required: true })
const emit = defineEmits<{ close: [] }>()
const { t, locale } = useI18n()
const lc = computed(() => locale.value as Locale)

const boxes = computed(() => dayBoxes(props.month, props.pictures.days))
const saved = ref<(Shown & { day: string }) | null>(null)
const failed = ref(false)
watch(
  which,
  async (day) => {
    failed.value = false
    if (!day || day === 'latest' || saved.value?.day === day) return
    try {
      const blob = await api.picture(props.code, day)
      const url = await dataUrl(blob)
      if (which.value === day) saved.value = { day, blob, url }
    } catch {
      if (which.value === day) failed.value = true
    }
  },
  { immediate: true },
)
const isLatest = computed(() => which.value === 'latest')
const shown = computed<Shown | null>(() =>
  isLatest.value ? props.newest : saved.value?.day === which.value ? saved.value : null,
)
const about = computed(() =>
  isLatest.value ? props.pictures.latest : (props.pictures.days.find((d) => d.day === which.value) ?? null),
)
const taken = computed(() => (about.value?.taken_at ? pictureTime(about.value.taken_at, lc.value) : ''))
const noted = computed(() => props.notes.filter((n) => (about.value?.taken_at ?? '') >= n.since))
const warning = computed(() =>
  isLatest.value && props.pictures.latest ? stateKey(props.pictures.latest) : null,
)
const fmt = (day: string, o: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat(lc.value === 'id' ? 'id-ID' : 'en-GB', { ...o, timeZone: 'UTC' }).format(
    new Date(`${day}T00:00:00Z`),
  )
const monthName = computed(() => fmt(props.month.from, { month: 'long', year: 'numeric' }))
const boxLabel = (b: DayBox) => {
  const day = fmt(b.day, { day: 'numeric', month: 'long', year: 'numeric' })
  return b.picture ? t('pictures.day', { day }) : t('pictures.dayNone', { day })
}

function download() {
  if (!shown.value || !about.value?.taken_at) return
  const at = about.value.taken_at.slice(0, 16).replace('T', '_').replace(':', '')
  const kind = shown.value.blob.type === 'image/svg+xml' ? 'svg' : 'jpg'
  saveBlob(shown.value.blob, `SIMOLA_${props.code}_${at}Z.${kind}`)
}

// ---- like the other dialogs: Escape and the backdrop close it, and the keyboard stays inside
const box = ref<HTMLElement | null>(null)
const closeBtn = ref<HTMLButtonElement | null>(null)
const before = document.activeElement as HTMLElement | null
function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') return emit('close')
  if (e.key !== 'Tab' || !box.value) return
  const all = [...box.value.querySelectorAll<HTMLElement>('button:not([disabled])')]
  const [first, last] = [all[0], all.at(-1)]
  if (e.shiftKey && document.activeElement === first) {
    e.preventDefault()
    last?.focus()
  } else if (!e.shiftKey && document.activeElement === last) {
    e.preventDefault()
    first?.focus()
  }
}
onMounted(async () => {
  document.addEventListener('keydown', onKey)
  await nextTick()
  closeBtn.value?.focus()
})
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  before?.focus()
})
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-40 bg-black/60" aria-hidden="true" @click="emit('close')" />
    <div class="pointer-events-none fixed inset-0 z-50 grid place-items-center p-2 sm:p-4">
      <section
        ref="box"
        class="pointer-events-auto flex max-h-full w-full max-w-[980px] flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-2xl"
        role="dialog"
        aria-modal="true"
        :aria-label="`${t('pictures.title')} · ${name}`"
      >
        <header class="flex items-start gap-3 border-b border-line px-4 py-3">
          <div class="min-w-0 flex-1">
            <h2 class="text-sm font-semibold">{{ t('pictures.title') }} · {{ name }}</h2>
            <p class="text-xs text-ink-3">
              <span class="num">{{ t('pictures.taken', { time: taken }) }}</span> ·
              {{ t(sourceKey(aws), { cdp: about?.cdp ?? '' }) }}
            </p>
            <p v-if="warning" class="text-xs text-warn"><span aria-hidden="true">! </span>{{ t(warning) }}</p>
          </div>
          <button
            type="button"
            class="pt-0.5 text-xs text-accent hover:underline disabled:text-ink-3"
            :disabled="!shown"
            @click="download"
          >
            {{ t('pictures.download') }}
          </button>
          <button
            ref="closeBtn"
            type="button"
            class="icon-btn"
            :aria-label="t('common.close')"
            @click="emit('close')"
          >
            ✕
          </button>
        </header>

        <div class="min-h-0 flex-1 overflow-y-auto px-4 py-3">
          <p v-if="failed" class="text-sm text-warn" role="alert">{{ t('pictures.failed') }}</p>
          <div v-else-if="!shown" class="h-64 animate-pulse rounded-md bg-sunken" aria-busy="true" />
          <img
            v-else
            :src="shown.url"
            :alt="t('pictures.alt', { system: name, time: taken })"
            class="mx-auto block max-h-[calc(100dvh-19rem)] max-w-full rounded-md border border-line max-sm:max-h-none"
            data-testid="picture-large"
          />
          <p v-for="n in noted" :key="n.text" class="mt-2 text-xs text-warn">{{ n.text }}</p>

          <div class="mt-3.5 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 class="text-xs font-medium">{{ t('pictures.saved') }} · {{ monthName }}</h3>
              <p class="text-[0.6875rem] text-ink-3">{{ t('pictures.savedNote') }}</p>
            </div>
            <button
              type="button"
              class="flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs"
              :class="
                isLatest
                  ? 'border-accent bg-accent-soft text-ink'
                  : 'border-line text-ink-2 hover:border-line-strong'
              "
              :aria-pressed="isLatest"
              :disabled="!newest"
              @click="which = 'latest'"
            >
              <span class="h-2 w-2 rounded-full bg-good" aria-hidden="true" />{{ t('pictures.latest') }}
            </button>
          </div>
          <ul class="mt-2 flex flex-wrap gap-[3px]">
            <li v-for="b in boxes" :key="b.day" class="max-w-[34px] min-w-[26px] flex-1">
              <button
                type="button"
                class="num grid h-7 w-full place-items-center rounded text-[0.6875rem]"
                :class="
                  b.future
                    ? 'text-ink-3 opacity-40'
                    : !b.picture
                      ? 'border border-dashed border-ink-3 text-ink-3'
                      : b.day === which
                        ? 'border border-accent bg-accent-soft text-ink'
                        : 'border border-line bg-sunken text-ink hover:border-line-strong'
                "
                :disabled="!b.picture"
                :aria-pressed="b.day === which"
                :aria-label="boxLabel(b)"
                @click="which = b.day"
              >
                {{ b.n }}
              </button>
            </li>
          </ul>
        </div>
      </section>
    </div>
  </Teleport>
</template>
