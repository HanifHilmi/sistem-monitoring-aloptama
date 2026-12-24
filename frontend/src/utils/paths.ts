/** Links inside the app. Each system has its own board and sites, so a second system (AWOS CAT. I) fits in. */
export const boardPath = (code: string) => `/systems/${encodeURIComponent(code)}`
export const sitePath = (code: string, slug: string) => `${boardPath(code)}/sites/${encodeURIComponent(slug)}`
/** An Admin page of one system, for links from outside the Admin area: it opens with that system chosen (FR-ADM-001). */
export function adminPath(code: string, page: string, query: Record<string, string | number> = {}): string {
  const q = new URLSearchParams({ system: code })
  for (const [key, value] of Object.entries(query)) q.set(key, String(value))
  return `/admin/${page}?${q}`
}
