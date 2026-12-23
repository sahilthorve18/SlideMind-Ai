/*
 * Tiny store that lets any component steer the background particle field
 * without re-rendering React: the canvas reads it once per frame.
 *
 *   ambient  - free drift, reacts to the cursor (landing pages)
 *   quiet    - same motion at lower contrast, for screens people read (a chat)
 *   assemble - particles spring into the outline of a slide (a deck is being generated)
 */
const state = { mode: 'ambient' }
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
  subscribe(fn) {
    listeners.add(fn)
    return () => listeners.delete(fn)
  },
}

// Handy when tuning the field from the browser console during development
if (import.meta.env.DEV && typeof window !== 'undefined') window.__particleField = particleField
