/** Links inside the app. Each system has its own board and sites, so a second system (AWOS CAT. I) fits in. */
export const boardPath = (code: string) => `/systems/${encodeURIComponent(code)}`
export const sitePath = (code: string, slug: string) => `${boardPath(code)}/sites/${encodeURIComponent(slug)}`
/** The page of one sensor, and of one piece of supporting equipment (FR-REG-008). Other applications link to them, so
 * these addresses never change. */
export const componentPath = (code: string, slug: string, type: string) =>
  `${sitePath(code, slug)}/components/${encodeURIComponent(type)}`
export const equipmentPath = (code: string, item: string) =>
  `${boardPath(code)}/equipment/${encodeURIComponent(item)}`
/** The drawing of a system's topology (FR-REG-010). */
export const topologyPath = (code: string) => `${boardPath(code)}/topology`
/** An Admin page of one system, for links from outside the Admin area: it opens with that system chosen (FR-ADM-001). */
export function adminPath(code: string, page: string, query: Record<string, string | number> = {}): string {
  const q = new URLSearchParams({ system: code })
  for (const [key, value] of Object.entries(query)) q.set(key, String(value))
  return `/admin/${page}?${q}`
}
