/* A web address from saved data, for a link: anything that is not http(s), such as "javascript:", gives undefined. */
export function safeUrl(url) {
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? parsed.href : undefined
  } catch {
    return undefined
  }
}
