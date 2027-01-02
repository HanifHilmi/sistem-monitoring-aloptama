<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useLiveStore } from '@/stores/live'

// The Problems button (FR-DSH-010), always in the top bar: every system's problems and the network's, whichever page
// is open. A system's live state sits at the top of its menu (SystemStatus).
const emit = defineEmits<{ problems: [] }>()
const live = useLiveStore()
const { t } = useI18n()

// a system whose problems could not be read: then never "all clear"
const unread = computed(() => live.error || live.problemsUnread.length > 0)
const problemTone = computed(() =>
  !live.problemsReady || !live.allProblems.length
    ? 'text-ink-2'
    : live.worst === 'critical' || live.worst === 'major'
      ? 'border-bad/50 bg-bad/10 text-bad'
      : 'border-warn/50 bg-warn/10 text-warn',
)
</script>

<template>
  <div class="flex min-w-0 items-center gap-3 text-xs text-ink-2">
    <span v-if="live.error" class="text-warn">{{ t('live.unavailable') }}</span>
    <button
      type="button"
      class="inline-flex items-center gap-1.5 rounded-md border border-line px-2 py-1 font-medium"
      :class="problemTone"
      :aria-label="t('problems.open')"
      @click="emit('problems')"
    >
      <template v-if="!live.problemsReady">…</template>
      <template v-else>
        <span aria-hidden="true">{{ live.allProblems.length ? '●' : unread ? '?' : '✓' }}</span>
        {{
          live.allProblems.length
            ? t('problems.count', live.allProblems.length)
            : t(unread ? 'problems.notRead' : 'problems.none')
        }}
      </template>
    </button>
  </div>
</template>
