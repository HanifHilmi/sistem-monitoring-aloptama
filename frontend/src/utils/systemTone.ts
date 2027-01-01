import type { StatusResponse } from '@/api/types'

export type SystemTone = 'ok' | 'warn' | 'bad'

/**
 * One colour for a system's menu button (FR-DSH-003): red when a CDP isn't producing data or (a fetched system,
 * WIDB) there's no connection, amber when some sensor isn't valid, green when all is well. Each system's own, so
 * every menu shows its system's state wherever you are.
 */
export function systemTone(status: StatusResponse): SystemTone {
  if (status.cdps.some((c) => c.data_flow === 'not_producing' || c.contact?.state === 'lost')) return 'bad'
  // a sensor under a mark that is still running is a known fault: amber stays for something new
  const fine = (s: string) => s === 'valid' || s === 'flagged'
  const valid = status.sites.reduce((n, s) => n + s.components.filter((c) => fine(c.status)).length, 0)
  const total = status.sites.reduce((n, s) => n + s.components.length, 0)
  return valid < total ? 'warn' : 'ok'
}

/** A system's components with valid data now, and all of them. */
export function componentCount(status: StatusResponse | null): { valid: number; total: number } {
  const all = (status?.sites ?? []).flatMap((s) => s.components)
  return { valid: all.filter((c) => c.status === 'valid').length, total: all.length }
}
