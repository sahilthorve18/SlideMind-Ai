import { forwardRef, useImperativeHandle, useLayoutEffect, useRef } from 'react'
import { filmProgress } from '../../motion/filmProgress'

/* `from` is where a scene's words come from and `to` is where they leave, so no two cuts look the same */
const STEPS = [
  {
    title: 'Start with a sentence',
    body: 'Type what the deck is about, or drop in a document that already has the facts.',
    from: { y: 46, scale: 0.98 },
    to: { y: -96, scale: 0.95 },
  },
  {
    title: 'It reads before it writes',
    body: 'Sources are gathered first, so the argument has something to stand on.',
    from: { y: 104, scale: 0.96, tilt: -38 },
    to: { y: -92, x: -26, scale: 0.97 },
  },
  {
    title: 'Every slide is composed',
    body: 'Type, layout and charts are set in the style you picked.',
    from: { x: -40, y: 96, scale: 0.97 },
    to: { y: -100, scale: 0.94, tilt: 26 },
  },
  {
    title: 'Walk in with a deck',
    body: 'Present it here, change it by asking, or export it to PowerPoint or PDF.',
    from: { y: 110, scale: 0.92 },
    to: { y: 0, scale: 0.95 },
  },
]

const clamp = (v) => Math.min(1, Math.max(0, v))
const easeOut = (t) => 1 - (1 - t) ** 3
const easeIn = (t) => t * t * (1.6 - 0.6 * t)

/* Captions for the particle film. The section is tall and its content sticks, so scrolling plays the scenes.
   Every word is placed from the scroll position alone: no timers, so scrolling back plays the cut in reverse. */
const ScrollFilm = forwardRef(function ScrollFilm({ captionClass = 'pt-28' }, outerRef) {
  const ref = useRef(null)
  const listRef = useRef(null)
  const barRef = useRef(null)
  useImperativeHandle(outerRef, () => ref.current)

  useLayoutEffect(() => {
    const scenes = [...listRef.current.children].map((li) => ({ li, parts: [...li.querySelectorAll('[data-part]')], shown: null }))

    return filmProgress.subscribe((step, exit) => {
      const side = window.innerWidth < 640 ? 0 : 1 // a phone has no margin to slide into
      scenes.forEach((scene, i) => {
        const into = step - i // 0..1 while this scene arrives
        const away = i === STEPS.length - 1 ? 0 : clamp(into - 1) // 0..1 while it hands over to the next
        const visible = into > 0.2 && away < 0.98
        if (visible !== scene.shown) {
          scene.shown = visible
          scene.li.style.opacity = visible ? 1 : 0
          // only the scenes on stage get their own layers
          scene.parts.forEach((el) => (el.style.willChange = visible ? 'transform, opacity' : 'auto'))
        }
        if (!visible) return

        const { from, to } = STEPS[i]
        const open = easeOut(clamp((into - 0.29) / 0.66))
        const close = easeIn(clamp(away / 0.5))
        const size = (from.scale + (1 - from.scale) * open) * (1 + (to.scale - 1) * close) * (1 - exit * 0.05)
        scene.li.style.transform = `scale(${size.toFixed(4)})`

        const last = scene.parts.length - 1
        scene.parts.forEach((el, n) => {
          const a = easeOut(clamp((into - 0.29 - n * 0.035) / 0.42))
          const b = easeIn(clamp((away - n * 0.018) / 0.4))
          const depth = n === last ? 1.35 : 1 // the paragraph sits closer to the viewer, so it travels further
          const x = ((from.x || 0) * (1 - a) + (to.x || 0) * b) * depth * side
          const y = (from.y * (1 - a) + to.y * b) * depth
          const tilt = (from.tilt || 0) * (1 - a) + (to.tilt || 0) * b
          el.style.transform = `perspective(700px) translate3d(${x.toFixed(2)}px, ${y.toFixed(2)}px, 0)${tilt ? ` rotateX(${tilt.toFixed(2)}deg)` : ''}`
          // words fade faster than they travel, so two headlines are never readable on top of each other
          el.style.opacity = (a ** 1.15 * (1 - b) ** 1.25 * (1 - exit * 0.9)).toFixed(3)
        })
      })
      barRef.current.style.transform = `scaleX(${clamp((step - 0.6) / 3.4).toFixed(4)})`
    })
  }, [])

  return (
    <section ref={ref} aria-label="How SlideMind makes a deck" className="relative mt-24 h-[440vh] sm:mt-32">
      <div className={`sticky top-0 flex h-screen items-start sm:items-center sm:pt-0 ${captionClass}`}>
        <ol ref={listRef} className="relative h-56 w-full sm:h-72 sm:w-[44%]">
          {STEPS.map((step) => (
            <li key={step.title} className="absolute inset-0 flex origin-left flex-col justify-start opacity-0 sm:justify-center">
              <h2 className="display-title !text-[clamp(2.25rem,4.6vw,4rem)] !text-left">
                {step.title.split(' ').map((w, n, all) => (
                  <span key={n}>
                    <span data-part className="inline-block origin-bottom">{w}</span>
                    {n < all.length - 1 ? ' ' : ''}
                  </span>
                ))}
              </h2>
              <p data-part className="mt-4 max-w-sm text-base leading-relaxed text-[#C9C4BB] sm:text-lg">{step.body}</p>
            </li>
          ))}
        </ol>
        <div aria-hidden="true" className="absolute bottom-10 left-0 h-px w-full bg-white/10 sm:w-[44%]">
          <div ref={barRef} className="h-px origin-left bg-[var(--amber)]" style={{ transform: 'scaleX(0)' }} />
        </div>
      </div>
    </section>
  )
})

export default ScrollFilm
