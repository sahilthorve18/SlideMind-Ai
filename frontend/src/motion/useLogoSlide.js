import { useReducedMotion, useSpring } from 'framer-motion'
import { spring } from './tokens'

/* Slides the two halves of the logo along its cut, following the mouse across the element. Pressing closes them. */
export function useLogoSlide() {
  const still = useReducedMotion()
  const slide = useSpring(0, spring.snappy)
  const follow = (e) => {
    if (still || e.pointerType !== 'mouse' || e.buttons) return
    const box = e.currentTarget.getBoundingClientRect()
    slide.set(0.35 + 0.65 * Math.min(1, Math.max(0, (e.clientX - box.left) / box.width)))
  }
  const close = () => slide.set(0)
  return {
    slide,
    handlers: {
      onPointerEnter: follow,
      onPointerMove: follow,
      onPointerUp: follow,
      onPointerDown: close,
      onPointerLeave: close,
      onFocus: (e) => !still && e.currentTarget.matches(':focus-visible') && slide.set(0.7),
      onBlur: close,
    },
  }
}
