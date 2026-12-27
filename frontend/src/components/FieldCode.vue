<!-- A field's code. AWS Digi's names are long (wind_direction_prevailing_60): they may break after an underscore, so
     they wrap inside a narrow column instead of running under what is beside them. -->
<script setup lang="ts">
defineProps<{ code: string }>()
</script>

<template>
  <template v-for="(part, i) in code.split('_')" :key="i"
    >{{ i ? '_' : '' }}<wbr v-if="i" />{{ part }}</template
  >
</template>
