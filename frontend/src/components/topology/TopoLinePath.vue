<script setup lang="ts">
import type { TopoLine } from '@/api/types'

// One line of a topology, in the drawing and in its key (FR-REG-010). A serial cable is two thin lines beside each other:
// a wide one with a narrow one of the paper's colour on it.
defineProps<{ kind: TopoLine; d: string; silent?: boolean; chosen?: boolean }>()
</script>

<template>
  <g>
    <path class="line" :class="[kind, { silent, chosen }]" :d="d" />
    <path v-if="kind === 'serial'" class="line-core" :d="d" />
  </g>
</template>
