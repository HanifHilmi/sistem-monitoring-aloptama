<script setup lang="ts">
import { RouterLink } from 'vue-router'

// The page of one sensor or one piece of supporting equipment (FR-REG-008): its parts and their history, with what
// else is on record beside them.
defineProps<{ title: string; subtitle: string; back: { to: string; label: string } }>()
</script>

<template>
  <div class="flex flex-col gap-4">
    <header>
      <RouterLink :to="back.to" class="eyebrow tap hover:text-ink" data-testid="record-back"
        >← {{ back.label }}</RouterLink
      >
      <div class="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
        <h1 class="text-xl font-semibold tracking-tight">{{ title }}</h1>
        <slot name="status" />
      </div>
      <p class="num mt-0.5 text-xs text-ink-3">{{ subtitle }}</p>
    </header>
    <div class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_19rem]">
      <div class="flex min-w-0 flex-col gap-5"><slot /></div>
      <aside class="flex min-w-0 flex-col gap-3.5"><slot name="aside" /></aside>
    </div>
  </div>
</template>
