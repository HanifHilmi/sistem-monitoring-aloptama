// States of AWOS CAT.III for the wall screen (FR-DSH-015). The browser's store `simola-sample-wall` can hold one:
// 'normal' (nothing wrong), 'cdp2' (CDP2 without data since 17 minutes) or 'many' (more problems at once than a column
// shows). Without it, one sensor's field is missing, as everywhere in the sample.
import type { Problem } from '@/api/types'

export type WallScene = 'normal' | 'cdp2' | 'many' | null

export function wallScene(): WallScene {
  try {
    return localStorage.getItem('simola-sample-wall') as WallScene
  } catch {
    return null
  }
}

const ago = (now: number, minutes: number) => new Date(now - minutes * 60_000).toISOString()

/** The problems of that state; null: the sample's usual ones. */
export function wallProblems(now: number): Problem[] | null {
  const scene = wallScene()
  if (!scene) return null
  if (scene === 'normal') return []
  const link = '/systems/WIDN-CAT3'
  const cdp2: Problem = {
    code: 'cdp_no_data',
    severity: 'major',
    link,
    params: { cdp: 'CDP2', since: ago(now, 17) },
  }
  if (scene === 'cdp2') return [cdp2]
  return [
    cdp2,
    { code: 'cdp_unreachable', severity: 'major', link, params: { cdp: 'CDP2', since: ago(now, 17) } },
    { code: 'site_no_data', severity: 'major', link, params: { site: 'RWY22', since: ago(now, 12) } },
    ...['ATRH', 'BARO'].map((component): Problem => ({
      code: 'component_field_missing',
      severity: 'minor',
      link,
      params: { site: 'RWY04', component, since: ago(now, 1500) },
    })),
  ]
}
