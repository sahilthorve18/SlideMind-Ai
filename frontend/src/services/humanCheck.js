/* Cloudflare Turnstile, the "are you human" check. Most visitors never see it: the token comes back on its own.
   Only when Cloudflare is unsure does a small box appear at the bottom of the screen. */
const SCRIPT = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'
let loading

function load() {
  loading ||= new Promise((resolve, reject) => {
    const el = document.createElement('script')
    el.src = SCRIPT
    el.async = true
    el.onload = () => resolve(window.turnstile)
    el.onerror = () => {
      loading = null
      el.remove()
      reject(new Error('The check that you are a person could not load. Turn off content blockers for this site, or check your connection.'))
    }
    document.head.appendChild(el)
  })
  return loading
}

/** A one-time token for one request. Rejects with a readable message. */
export async function humanToken(siteKey) {
  const turnstile = await load()
  const box = document.createElement('div')
  box.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:2147483000'
  document.body.appendChild(box)
  let id
  try {
    return await new Promise((resolve, reject) => {
      const failed = () => reject(new Error('We could not confirm you are a person. Reload the page and try again.'))
      const timer = setTimeout(failed, 90_000)
      id = turnstile.render(box, {
        sitekey: siteKey,
        theme: 'dark',
        appearance: 'interaction-only',
        callback: (token) => {
          clearTimeout(timer)
          resolve(token)
        },
        'error-callback': () => {
          clearTimeout(timer)
          failed()
          return true
        },
      })
    })
  } finally {
    if (id !== undefined) turnstile.remove(id)
    box.remove()
  }
}
