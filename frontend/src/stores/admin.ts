import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { useDisplayStore } from '@/stores/display'
import { DEFAULT_SYSTEM } from '@/stores/live'

const KEY = 'simola.admin.system'
const CODE = /^[A-Z0-9][A-Z0-9-]{0,39}$/ // a system's code, as in the registry

function saved(): string {
  try {
    const v = localStorage.getItem(KEY)
    if (v && CODE.test(v)) return v
  } catch {
    /* storage unavailable */
  }
  return DEFAULT_SYSTEM
}

/**
 * The monitored system the Admin area is changing (FR-ADM-001). Most Admin pages belong to one system (its sensors,
 * rules, flags, calibrations, alarm names, jobs); settings, users, the audit log and system health are for all of
 * SIMOLA. This browser remembers the choice, and a link that names a system (adminPath) chooses it.
 */
export const useAdminStore = defineStore('admin', () => {
  const display = useDisplayStore()
  const system = ref(saved())
  const known = (code: string) => !display.registry || display.registry.some((s) => s.code === code)

  /** Another system; one that isn't in SIMOLA changes nothing. */
  function choose(code: string) {
    if (CODE.test(code) && known(code)) system.value = code
  }
  // Once the systems are known: a remembered one that is no longer in SIMOLA gives way to the default.
  watch(
    () => display.registry,
    () => {
      if (!known(system.value)) system.value = DEFAULT_SYSTEM
    },
  )
  watch(
    system,
    (code) => {
      try {
        localStorage.setItem(KEY, code)
      } catch {
        /* storage unavailable: the choice lasts until the page is loaded again */
      }
    },
    { flush: 'sync' },
  )
  return { system, choose }
})

/** The chosen system's code, read once when a page opens: the Admin page is drawn again when the choice changes. */
export const useAdminSystem = (): string => useAdminStore().system
