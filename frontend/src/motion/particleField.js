/*
 * Tiny store that lets any component steer the background particle field
 * without re-rendering React: the canvas reads it once per frame.
 *
 *   ambient  - free drift, reacts to the cursor (landing pages)
 *   quiet    - same motion at lower contrast, for screens people read (a chat)
 *   assemble - particles gather into a frame around the anchor element (a deck is being generated)
 */
const state = { mode: 'ambient', anchor: null }
const listeners = new Set()

export const particleField = {
  get mode() {
    return state.mode
  },
  setMode(mode) {
    if (state.mode === mode) return
    state.mode = mode
    listeners.forEach((fn) => fn(mode))
  },
  /* The element the assemble frame is drawn around, usually the generation progress card */
  get anchor() {
    return state.anchor
  },
  setAnchor(el) {
    state.anchor = el
  },
  subscribe(fn) {
    listeners.add(fn)
    return () => listeners.delete(fn)
  },
}

// Handy when tuning the field from the browser console during development
if (import.meta.env.DEV && typeof window !== 'undefined') window.__particleField = particleField
