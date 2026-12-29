<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ApiProblem } from '@/api/client'

// Deletes a record that should not be there, after one question (FR-REG-008). The audit log keeps what it was.
const props = defineProps<{
  label: string
  question: string
  run: () => Promise<unknown>
  /** beside many lines: no red until it is meant */
  quiet?: boolean
}>()
const emit = defineEmits<{ deleted: [] }>()
const { t, te } = useI18n()
const asking = ref(false)
const busy = ref(false)
const error = ref<string | null>(null)
async function go() {
  if (busy.value) return
  busy.value = true
  error.value = null
  try {
    await props.run()
    emit('deleted')
  } catch (e) {
    const key = `records.error.${e instanceof ApiProblem ? e.code : 'network_error'}`
    error.value = te(key) ? t(key) : t('common.error')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <button
    v-if="!asking"
    type="button"
    class="tap text-xs hover:underline"
    :class="quiet ? 'text-ink-3 hover:text-bad' : 'text-bad'"
    @click="asking = true"
  >
    {{ label }}
  </button>
  <div
    v-else
    class="flex flex-col gap-2 rounded-md border border-bad/40 bg-bad/10 px-3 py-2.5"
    data-testid="delete-ask"
  >
    <p class="text-[0.8125rem]">{{ question }}</p>
    <p v-if="error" class="text-xs text-bad" role="alert">{{ error }}</p>
    <div class="flex gap-2">
      <button type="button" class="btn-danger py-1 text-xs" :disabled="busy" @click="go">
        {{ t('records.deleteYes') }}
      </button>
      <button type="button" class="btn py-1 text-xs" @click="asking = false">
        {{ t('flags.form.cancel') }}
      </button>
    </div>
  </div>
</template>
