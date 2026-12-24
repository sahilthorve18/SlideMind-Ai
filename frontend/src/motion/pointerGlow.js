/*
 * Cursor-following light on glass surfaces.
 *
 * One passive pointer listener for the whole document writes four CSS variables
 * on the glass element under the cursor; the highlight itself is pure CSS (see
 * "Glass reflections" in index.css). No per-element listeners and no React state.
 */
const SELECTOR = '.liquid-glass-card, .liquid-glass-nav, .prompt-shell, .glass-panel, .glass-card, [data-glass]'

export function initPointerGlow() {
  if (typeof window === 'undefined') return () => {}
  if (window.matchMedia?.('(pointer: coarse)').matches) return () => {}

  let current = null
  let frame = 0
  let event = null
  const at = { x: 0, y: 0 }

  const clear = (el) => {
    el.style.removeProperty('--mx')
    el.style.removeProperty('--my')
    el.style.removeProperty('--ex')
    el.style.removeProperty('--ey')
    el.removeAttribute('data-lit')
  }

  const apply = () => {
    frame = 0
    const el = event.target instanceof Element ? event.target.closest(SELECTOR) : null
    const entered = current !== el
    if (current && entered) clear(current)
    current = el
    if (!el || !el.isConnected) return
    const r = el.getBoundingClientRect()
    const tx = event.clientX - r.left
    const ty = event.clientY - r.top
    // the light trails the cursor a little; it stops asking for frames once it has caught up
    at.x = entered ? tx : at.x + (tx - at.x) * 0.24
    at.y = entered ? ty : at.y + (ty - at.y) * 0.24
    const { x, y } = at
    if (Math.abs(tx - x) + Math.abs(ty - y) > 1) frame = requestAnimationFrame(apply)
    el.style.setProperty('--mx', `${x.toFixed(1)}px`)
    el.style.setProperty('--my', `${y.toFixed(1)}px`)
    // the lit edge sits on the side the cursor is nearest to
    el.style.setProperty('--ex', `${((x / r.width - 0.5) * 2).toFixed(2)}px`)
    el.style.setProperty('--ey', `${((y / r.height - 0.5) * 2).toFixed(2)}px`)
    el.setAttribute('data-lit', '')
  }

  const onMove = (e) => {
    event = e
    if (!frame) frame = requestAnimationFrame(apply)
  }
  const onLeave = () => {
    if (current) clear(current)
    current = null
  }

  document.addEventListener('pointermove', onMove, { passive: true })
  document.documentElement.addEventListener('pointerleave', onLeave)
  return () => {
    cancelAnimationFrame(frame)
    document.removeEventListener('pointermove', onMove)
    document.documentElement.removeEventListener('pointerleave', onLeave)
  }
}
