import type { StatusResponse } from '@/api/types'

export type SystemTone = 'ok' | 'warn' | 'bad'

/**
 * One colour for a system's menu button (FR-DSH-003): red when a CDP isn't producing data or (a fetched system,
 * WIDB) there's no connection, amber when some sensor isn't valid, green when all is well. Each system's own, so
 * every menu shows its system's state wherever you are.
 */
export function systemTone(status: StatusResponse): SystemTone {
  if (status.cdps.some((c) => c.data_flow === 'not_producing' || c.contact?.state === 'lost')) return 'bad'
  const valid = status.sites.reduce((n, s) => n + s.components.filter((c) => c.status === 'valid').length, 0)
  const total = status.sites.reduce((n, s) => n + s.components.length, 0)
  return valid < total ? 'warn' : 'ok'
}
