<script setup lang="ts">
import type { TopoIcon } from '@/api/types'

// The small pictures of the topology (FR-REG-010). Always beside a name, so they carry no text of their own.
defineProps<{ icon: TopoIcon | 'area' | 'runway' }>()
const PATHS: Record<TopoIcon | 'area' | 'runway', string> = {
  radio:
    'M12 21V11M8 21l4-10 4 10M9.5 17h5M8.5 8a5 5 0 0 1 0-5M15.5 8a5 5 0 0 0 0-5M5.8 9.8a9 9 0 0 1 0-8.5M18.2 9.8a9 9 0 0 0 0-8.5M12 4.6a1.4 1.4 0 1 0 .01 0',
  ap: 'M4.5 14h15A1.5 1.5 0 0 1 21 15.5v3a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5v-3A1.5 1.5 0 0 1 4.5 14zM7 17h.01M10 17h.01M12 14V9M8.5 7a5 5 0 0 1 7 0M6 4.3a9 9 0 0 1 12 0',
  camera:
    'M4 6h10a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2zM16 9l5-2v6l-5-2M8 14v5M5 19h6',
  pc: 'M4.5 4h15A1.5 1.5 0 0 1 21 5.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 14.5v-9A1.5 1.5 0 0 1 4.5 4zM1.5 20h21',
  server:
    'M5.5 3h13A1.5 1.5 0 0 1 20 4.5v4a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 8.5v-4A1.5 1.5 0 0 1 5.5 3zM5.5 14h13a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 19.5v-4A1.5 1.5 0 0 1 5.5 14zM8 6.5h.01M8 17.5h.01M12 6.5h5M12 17.5h5',
  hub: 'M3.5 8h17A1.5 1.5 0 0 1 22 9.5v5a1.5 1.5 0 0 1-1.5 1.5h-17A1.5 1.5 0 0 1 2 14.5v-5A1.5 1.5 0 0 1 3.5 8zM6 12h.01M9.5 12h.01M13 12h.01M16.5 12h2',
  ups: 'M7 3h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM13 6.5L9.5 12.5h5L11 18',
  site: 'M12 21v-9M8 21h8M4 9h16M4 9a2 2 0 1 0 .01 0M20 9a2 2 0 1 1-.01 0M12 12V4M9 6l3-2 3 2',
  sensor: 'M12 3a3 3 0 0 1 3 3v7a5 5 0 1 1-6 0V6a3 3 0 0 1 3-3zM12 8v8M12 16a1.5 1.5 0 1 0 .01 0',
  aftn: 'M4.5 5h15A1.5 1.5 0 0 1 21 6.5v11a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5v-11A1.5 1.5 0 0 1 4.5 5zM3 7l9 6 9-6',
  cloud: 'M7 18a4.5 4.5 0 0 1-.5-9 6 6 0 0 1 11.5 1.5A3.8 3.8 0 0 1 17.5 18z',
  solar:
    'M4 4h16a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zM3 9.5h18M9 4v11M15 4v11M12 15v5M8 20h8',
  box: 'M5 5h14a1.5 1.5 0 0 1 1.5 1.5v11A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5v-11A1.5 1.5 0 0 1 5 5zM7.5 9.5h9M7.5 14.5h5',
  area: 'M3 9V8a3 3 0 0 1 3-3h1M10.5 5h3M17 5h1a3 3 0 0 1 3 3v1M21 11v2M21 15v1a3 3 0 0 1-3 3h-1M13.5 19h-3M7 19H6a3 3 0 0 1-3-3v-1M3 13v-2',
  runway: 'M2 8h20v8H2zM5 12h2.5M10.8 12h2.5M16.5 12H19',
}
</script>

<template>
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.6"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path :d="PATHS[icon]" />
  </svg>
</template>
