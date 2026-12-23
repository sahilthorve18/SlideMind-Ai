import { useRef, useState } from 'react'
import { AnimatePresence, motion, useInView, useReducedMotion } from 'framer-motion'
import { ArrowUp, Check } from 'lucide-react'
import { duration, ease, spring } from '../../motion/tokens'
import { Reveal } from '../../motion/Reveal'

const STEP_SECONDS = 5.5

const STEPS = [
  {
    title: 'Describe the deck',
    body: 'One sentence is enough. Add a document if the facts live in a file.',
  },
  {
    title: 'It researches and outlines',
    body: 'Sources are read first, then the argument is laid out slide by slide.',
  },
  {
    title: 'It designs every slide',
    body: 'Layout, type and charts are set in the style you picked, ready to present or export.',
  },
]

const PROMPT = 'Investor pitch for a seed-stage fintech'

/* Step 1: a prompt being typed, then sent */
function DescribeScene() {
  const typed = PROMPT.length * 0.035
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 px-5">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={spring.gentle}
        className="flex w-full max-w-md items-center gap-3 rounded-2xl border border-white/10 bg-white/[0.04] py-3 pl-4 pr-3"
      >
        <p className="min-w-0 flex-1 truncate text-sm text-[#F4E6D3] sm:text-[15px]" aria-hidden="true">
          {PROMPT.split('').map((ch, i) => (
            <motion.span
              key={i}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.01, delay: 0.35 + i * 0.035 }}
            >
              {ch}
            </motion.span>
          ))}
          <span className="typewriter-cursor ml-0.5 inline-block h-4 w-px translate-y-0.5 bg-[var(--amber)]" />
        </p>
        <motion.span
          initial={{ backgroundColor: 'rgba(255,255,255,0.08)', color: 'rgba(255,255,255,0.4)', scale: 0.92 }}
          animate={{ backgroundColor: 'rgba(242,140,40,1)', color: 'rgba(20,16,10,1)', scale: [0.92, 1.12, 1] }}
          transition={{ delay: 0.45 + typed, duration: 0.45, ease }}
          className="grid h-8 w-8 shrink-0 place-items-center rounded-full"
        >
          <ArrowUp size={16} strokeWidth={2.4} aria-hidden="true" />
        </motion.span>
      </motion.div>
      <div className="flex flex-wrap justify-center gap-2">
        {['Editorial style', '10 slides', 'Research on'].map((label, i) => (
          <motion.span
            key={label}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ ...spring.smooth, delay: 0.7 + typed + i * 0.09 }}
            className="rounded-full border border-white/10 px-3 py-1 text-xs text-[#9A9BA1]"
          >
            {label}
          </motion.span>
        ))}
      </div>
    </div>
  )
}

const SOURCES = ['Market report', 'Annual filing', 'Survey data']
const OUTLINE = ['The problem', 'Market size', 'How it works', 'The ask']
const LINKS = ['M0 22 C 40 22, 40 70, 80 70', 'M0 70 L 80 70', 'M0 118 C 40 118, 40 70, 80 70']

/* Step 2: sources flow into an outline that writes itself */
function ResearchScene() {
  return (
    <div className="grid h-full grid-cols-[minmax(0,1fr)_3rem_minmax(0,1fr)] items-center gap-1 px-4 sm:grid-cols-[minmax(0,1fr)_5rem_minmax(0,1fr)] sm:px-8">
      <ul className="flex h-[140px] flex-col justify-between">
        {SOURCES.map((label, i) => (
          <motion.li
            key={label}
            initial={{ opacity: 0, x: -14 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ ...spring.smooth, delay: 0.1 + i * 0.14 }}
            className="flex h-11 items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-3"
          >
            <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-[#9A9BA1]" />
            <span className="truncate text-xs text-[#C9C4BB]">{label}</span>
          </motion.li>
        ))}
      </ul>

      <svg viewBox="0 0 80 140" preserveAspectRatio="none" className="h-[140px] w-full" fill="none" aria-hidden="true">
        {LINKS.map((d, i) => (
          <g key={d}>
            <path d={d} stroke="rgba(255,255,255,0.1)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
            <motion.path
              d={d}
              stroke="var(--amber)"
              strokeWidth="1.5"
              strokeLinecap="round"
              vectorEffect="non-scaling-stroke"
              initial={{ pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: [0, 1, 1, 0.35] }}
              transition={{ duration: 0.9, delay: 0.6 + i * 0.16, ease: 'easeInOut' }}
            />
          </g>
        ))}
      </svg>

      <motion.div
        initial={{ opacity: 0, scale: 0.96 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ ...spring.smooth, delay: 0.5 }}
        className="rounded-xl border border-white/10 bg-white/[0.04] p-3 sm:p-4"
      >
        <p className="mb-2.5 text-xs font-medium text-[#F4E6D3]">Outline</p>
        <ol className="space-y-2">
          {OUTLINE.map((label, i) => {
            const at = 1.5 + i * 0.32
            return (
              <li key={label} className="flex items-center gap-2">
                <motion.span
                  initial={{ scale: 0, opacity: 0 }}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ ...spring.snappy, delay: at + 0.2 }}
                  className="grid h-3.5 w-3.5 shrink-0 place-items-center rounded-full bg-[var(--amber)] text-[#14100A]"
                >
                  <Check size={9} strokeWidth={3.5} aria-hidden="true" />
                </motion.span>
                <motion.span
                  initial={{ opacity: 0, clipPath: 'inset(0 100% 0 0)' }}
                  animate={{ opacity: 1, clipPath: 'inset(0 0% 0 0)' }}
                  transition={{ duration: 0.45, delay: at, ease }}
                  className="truncate text-xs text-[#C9C4BB]"
                >
                  {label}
                </motion.span>
              </li>
            )
          })}
        </ol>
      </motion.div>
    </div>
  )
}

/* Abstract slide layouts: blocks only, so they read as slides at thumbnail size */
const bar = 'rounded-sm bg-white/15'
const SLIDES = [
  <>
    <div className={`${bar} h-1.5 w-1/2`} />
    <div className="mt-auto flex items-end gap-1.5">
      {[40, 65, 50, 85].map((h, i) => (
        <div key={i} className={`w-full rounded-sm ${i === 3 ? 'bg-[var(--amber)]' : 'bg-white/15'}`} style={{ height: `${h * 0.42}px` }} />
      ))}
    </div>
  </>,
  <>
    <div className={`${bar} h-1.5 w-2/5`} />
    <div className="mt-3 grid flex-1 grid-cols-2 gap-2">
      <div className="space-y-1.5">
        <div className={`${bar} h-1 w-full`} />
        <div className={`${bar} h-1 w-4/5`} />
        <div className={`${bar} h-1 w-3/5`} />
      </div>
      <div className="rounded bg-white/10" />
    </div>
  </>,
  <>
    <div className="h-1 w-6 rounded-sm bg-[var(--amber)]" />
    <div className="mt-auto h-2.5 w-4/5 rounded-sm bg-white/30" />
    <div className={`${bar} mt-1.5 h-2.5 w-3/5`} />
    <div className={`${bar} mb-1 mt-3 h-1 w-2/5`} />
  </>,
  <>
    <div className={`${bar} h-1.5 w-1/3`} />
    <div className="mt-auto text-2xl font-semibold leading-none text-[#F4E6D3] tabular">3.2×</div>
    <div className={`${bar} mb-1 mt-2 h-1 w-1/2`} />
  </>,
  <>
    <div className={`${bar} h-1.5 w-2/5`} />
    <div className="mt-3 grid flex-1 grid-cols-3 gap-1.5">
      <div className="rounded bg-white/10" />
      <div className="rounded bg-white/10" />
      <div className="rounded bg-white/10" />
    </div>
  </>,
]

/* Step 3: the finished slides fan out of a stack */
function DesignScene() {
  const mid = (SLIDES.length - 1) / 2
  return (
    <div className="relative h-full">
      <div className="absolute left-1/2 top-1/2 h-0 w-0 scale-[0.62] sm:scale-100">
        {SLIDES.map((content, i) => {
          const off = i - mid
          const centre = off === 0
          return (
            <motion.div
              key={i}
              initial={{ opacity: 0, x: -88, y: 10, rotate: 0, scale: 0.9 }}
              animate={{
                opacity: 1,
                x: -88 + off * 78,
                y: -58 + Math.abs(off) * 14,
                rotate: off * 8,
                scale: centre ? 1.1 : 1,
              }}
              transition={{ ...spring.gentle, delay: 0.15 + Math.abs(off) * 0.12 }}
              style={{ zIndex: 10 - Math.abs(off) }}
              className={`absolute flex aspect-video w-44 flex-col rounded-lg border bg-[#23262E] p-3 shadow-[0_14px_30px_rgba(0,0,0,0.45)] ${
                centre ? 'border-[rgba(242,140,40,0.45)]' : 'border-white/10'
              }`}
            >
              {content}
            </motion.div>
          )
        })}
      </div>
    </div>
  )
}

const SCENES = [DescribeScene, ResearchScene, DesignScene]

/* Three steps with one stage that plays a short animation for the selected step. */
export default function HowItWorks() {
  const ref = useRef(null)
  const inView = useInView(ref, { amount: 0.4 })
  const reduced = useReducedMotion()
  const [active, setActive] = useState(0)
  const [hovering, setHovering] = useState(false)
  const Scene = SCENES[active]
  const auto = !reduced
  const running = auto && inView && !hovering

  return (
    <section ref={ref} className="pt-16 sm:pt-24" aria-labelledby="how-heading">
      <Reveal className="mb-6 sm:mb-8">
        <h2 id="how-heading" className="text-xl font-semibold tracking-tight text-[#F4E6D3] sm:text-2xl">
          From a sentence to a finished deck
        </h2>
        <p className="mt-1.5 max-w-md text-sm leading-relaxed text-[#9A9BA1]">
          You stay in the conversation the whole way, so you can steer it at any step.
        </p>
      </Reveal>

      <Reveal
        className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-8"
      >
        <ol
          className="flex flex-col"
          onPointerEnter={() => setHovering(true)}
          onPointerLeave={() => setHovering(false)}
        >
          {STEPS.map((step, i) => {
            const on = i === active
            return (
              <li key={step.title} className="relative">
                <button
                  type="button"
                  aria-pressed={on}
                  onClick={() => setActive(i)}
                  className="group flex w-full cursor-pointer gap-4 rounded-xl py-4 pl-1 pr-3 text-left"
                >
                  <span
                    className={`tabular mt-0.5 text-sm transition-colors ${on ? 'text-[var(--amber)]' : 'text-[#6F7077] group-hover:text-[#9A9BA1]'}`}
                  >
                    {String(i + 1).padStart(2, '0')}
                  </span>
                  <span className="min-w-0">
                    <span
                      className={`block text-base font-medium transition-colors ${on ? 'text-[#F4E6D3]' : 'text-[#9A9BA1] group-hover:text-[#C9C4BB]'}`}
                    >
                      {step.title}
                    </span>
                    <motion.span
                      initial={false}
                      animate={{ height: on ? 'auto' : 0, opacity: on ? 1 : 0 }}
                      transition={{ duration: duration.slow, ease }}
                      className="block overflow-hidden text-sm leading-relaxed text-[#9A9BA1]"
                    >
                      <span className="block pt-1.5">{step.body}</span>
                    </motion.span>
                  </span>
                </button>
                <span className="block h-px w-full bg-white/[0.08]" aria-hidden="true">
                  {on && auto && (
                    <span
                      key={active}
                      className="how-progress block h-px w-full origin-left bg-[var(--amber)]"
                      style={{ animationDuration: `${STEP_SECONDS}s`, animationPlayState: running ? 'running' : 'paused' }}
                      onAnimationEnd={() => setActive((a) => (a + 1) % STEPS.length)}
                    />
                  )}
                </span>
              </li>
            )
          })}
        </ol>

        <div
          className="glass-panel relative order-first h-[260px] overflow-hidden sm:h-[320px] lg:order-none"
          onPointerEnter={() => setHovering(true)}
          onPointerLeave={() => setHovering(false)}
          role="img"
          aria-label={`Illustration: ${STEPS[active].title}`}
        >
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={active}
              className="absolute inset-0"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: duration.base }}
            >
              <Scene />
            </motion.div>
          </AnimatePresence>
        </div>
      </Reveal>
    </section>
  )
}
