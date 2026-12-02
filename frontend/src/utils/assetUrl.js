/**
 * Resolve an image or asset URL for browser <img> rendering.
 * Prefixes VITE_API_URL onto relative /api/ paths so split Vercel/Render deployments
 * do not request backend assets from the static frontend origin.
 */
export function assetSrc(url) {
  if (typeof url !== 'string') return ''
  const trimmed = url.trim()
  if (!trimmed) return ''
  if (trimmed.startsWith('/api/')) {
    const base = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')
    return `${base}${trimmed}`
  }
  return trimmed
}
