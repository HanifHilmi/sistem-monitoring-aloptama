<script setup lang="ts">
import { useI18n } from 'vue-i18n'

// A UTC day with previous and next buttons, shared by the daily archive and the AFTN messages.
const props = defineProps<{ day: string; today: string }>()
const emit = defineEmits<{ change: [day: string] }>()
const { t } = useI18n()
const DAY = 86_400_000
const shift = (n: number) =>
  new Date(Date.parse(`${props.day}T00:00:00Z`) + n * DAY).toISOString().slice(0, 10)
</script>

<template>
  <div class="flex flex-col gap-1">
    <span class="label">{{ t('reports.day') }}</span>
    <div class="flex items-center gap-1.5">
      <button
        type="button"
        class="btn px-2 py-1 text-xs"
        :aria-label="t('reports.prev')"
        @click="emit('change', shift(-1))"
      >
        ‹
      </button>
      <input
        :value="day"
        type="date"
        :max="today"
        class="input num w-36 py-1 text-xs"
        :aria-label="t('reports.day')"
        data-testid="report-day"
        @change="emit('change', ($event.target as HTMLInputElement).value || today)"
      />
      <button
        type="button"
        class="btn px-2 py-1 text-xs"
        :aria-label="t('reports.next')"
        :disabled="day >= today"
        @click="emit('change', shift(1))"
      >
        ›
      </button>
    </div>
  </div>
</template>
