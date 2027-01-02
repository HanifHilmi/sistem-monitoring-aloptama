<script setup lang="ts">
import type { TopoLine } from '@/api/types'
import type { DeadLine } from '@/utils/topology'

// One line of a topology, in the drawing and in its key (FR-REG-010). A serial cable is two thin lines beside each other:
// a wide one with a narrow one of the paper's colour on it.
// Red: nothing comes over it, or a device at its end doesn't answer. Darker: it was only cut off with that one.
defineProps<{ kind: TopoLine; d: string; dead?: DeadLine; chosen?: boolean }>()
</script>

<template>
  <g>
    <path class="line" :class="[kind, dead, { chosen }]" :d="d" />
    <path v-if="kind === 'serial'" class="line-core" :d="d" />
  </g>
</template>
