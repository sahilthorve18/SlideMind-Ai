/* One motion vocabulary for the whole app. Import from here instead of writing durations inline. */
export const spring = {
  /* Small controls: presses, toggles, nav indicator */
  snappy: { type: 'spring', stiffness: 520, damping: 38, mass: 0.7 },
  /* Panels, popovers, layout shifts */
  smooth: { type: 'spring', stiffness: 280, damping: 30, mass: 0.9 },
  /* Large or slow things: page sections, the composer moving to the dock */
  gentle: { type: 'spring', stiffness: 170, damping: 26, mass: 1 },
}

export const ease = [0.16, 1, 0.3, 1]
export const duration = { fast: 0.14, base: 0.22, slow: 0.4 }

/* Fade and rise, used for content entering the page */
export const rise = {
  hidden: { opacity: 0, y: 10 },
  show: { opacity: 1, y: 0, transition: { duration: duration.slow, ease } },
}

export const stagger = (step = 0.06, delay = 0) => ({
  hidden: {},
  show: { transition: { staggerChildren: step, delayChildren: delay } },
})

/* Overlays grow from their trigger rather than fading in place */
export const pop = {
  initial: { opacity: 0, scale: 0.96, y: 4 },
  animate: { opacity: 1, scale: 1, y: 0, transition: spring.snappy },
  exit: { opacity: 0, scale: 0.98, transition: { duration: duration.fast } },
}
