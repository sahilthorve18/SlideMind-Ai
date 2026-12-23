import { forwardRef, useImperativeHandle, useRef, useState } from 'react'
import { motion, useMotionValueEvent, useScroll } from 'framer-motion'
import { ease } from '../../motion/tokens'

const STEPS = [
  { title: 'Start with a sentence', body: 'Type what the deck is about, or drop in a document that already has the facts.' },
  { title: 'It reads before it writes', body: 'Sources are gathered first, so the argument has something to stand on.' },
  { title: 'Every slide is composed', body: 'Type, layout and charts are set in the style you picked.' },
  { title: 'Walk in with a deck', body: 'Present it here, change it by asking, or export it to PowerPoint or PDF.' },
]

/* Captions for the particle film. The section is tall and its content sticks, so scrolling plays the steps. */
const ScrollFilm = forwardRef(function ScrollFilm({ captionClass = 'pt-28' }, outerRef) {
  const ref = useRef(null)
  useImperativeHandle(outerRef, () => ref.current)
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] })
  const [active, setActive] = useState(0)

  // the caption changes as its shape forms, a little after the particles let go of the last one
  useMotionValueEvent(scrollYProgress, 'change', (v) => {
    const along = v * 3.999
    const k = Math.floor(along)
    setActive(Math.min(3, along - k > 0.74 ? k + 1 : k))
  })

  return (
    <section ref={ref} aria-label="How SlideMind makes a deck" className="relative mt-24 h-[440vh] sm:mt-32">
      <div className={`sticky top-0 flex h-screen items-start sm:items-center sm:pt-0 ${captionClass}`}>
        <ol className="relative h-56 w-full sm:h-72 sm:w-[44%]">
          {STEPS.map((step, i) => {
            const on = i === active
            return (
              <motion.li
                key={step.title}
                initial={false}
                animate={{ opacity: on ? 1 : 0, y: on ? 0 : i < active ? -36 : 36, filter: on ? 'blur(0px)' : 'blur(8px)' }}
                transition={{ duration: 0.65, ease }}
                className="absolute inset-0 flex flex-col justify-start sm:justify-center"
              >
                <h2 className="display-title !text-[clamp(2.25rem,4.6vw,4rem)] !text-left">{step.title}</h2>
                <p className="mt-4 max-w-sm text-base leading-relaxed text-[#C9C4BB] sm:text-lg">{step.body}</p>
              </motion.li>
            )
          })}
        </ol>
        <div aria-hidden="true" className="absolute bottom-10 left-0 h-px w-full bg-white/10 sm:w-[44%]">
          <motion.div className="h-px origin-left bg-[var(--amber)]" style={{ scaleX: scrollYProgress }} />
        </div>
      </div>
    </section>
  )
})

export default ScrollFilm
