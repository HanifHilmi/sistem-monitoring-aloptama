<script setup lang="ts">
import { useI18n } from 'vue-i18n'

// A small box of facts beside a record, with Edit for an Admin.
defineProps<{ title: string; facts: { label: string; value: string }[]; editable?: boolean }>()
const emit = defineEmits<{ edit: [] }>()
const { t } = useI18n()
</script>

<template>
  <section class="rounded-lg border border-line bg-surface px-3.5 py-3" :aria-label="title">
    <header class="flex items-center justify-between gap-3">
      <h2 class="eyebrow">{{ title }}</h2>
      <button
        v-if="editable"
        type="button"
        class="tap text-xs text-accent hover:underline"
        @click="emit('edit')"
      >
        {{ t('flags.edit') }}
      </button>
    </header>
    <dl class="mt-2 grid grid-cols-[auto_minmax(0,1fr)] gap-x-3.5 gap-y-1 text-xs">
      <template v-for="f in facts" :key="f.label">
        <dt class="text-ink-3">{{ f.label }}</dt>
        <dd class="break-words" :class="{ num: /^\d/.test(f.value) }">{{ f.value }}</dd>
      </template>
    </dl>
    <slot />
  </section>
</template>
