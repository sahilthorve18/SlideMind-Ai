import { useLayoutEffect, useRef, useState } from 'react'
import { AnimatePresence, motion, useInView, useReducedMotion } from 'framer-motion'
import { ArrowUp, Check } from 'lucide-react'
import { duration, ease, spring } from '../../motion/tokens'
import { Reveal } from '../../motion/Reveal'

const STEP_SECONDS = 6

/* The stage is drawn at this size and scaled to fit, so a phone shows exactly what a laptop shows */
const STAGE_W = 640
const STAGE_H = 360

const STEPS = [
  {
    tab: 'Describe',
    body: 'One sentence is enough. Add a document if the facts live in a file.',
  },
  {
    tab: 'Research',
    body: 'Sources are read first, then the argument is laid out slide by slide.',
  },
  {
    tab: 'Design',
    body: 'Layout, type and charts are set in the style you picked, ready to present or export.',
  },
]

const PROMPT = 'Investor pitch for a seed-stage fintech'

/* Step 1: a prompt being typed, then sent */
function DescribeScene() {
  const typed = PROMPT.length * 0.04
  const sent = 0.5 + typed
  const total = sent + 0.9
  return (
    <div className="flex h-full flex-col items-center justify-center gap-6">
      <motion.div
        initial={{ opacity: 0, y: 18, scale: 0.96 }}
        animate={{
          opacity: 1,
          y: 0,
          scale: 1,
          borderColor: ['rgba(255,255,255,0.12)', 'rgba(255,255,255,0.12)', 'rgba(242,140,40,0.7)', 'rgba(255,255,255,0.12)'],
        }}
        transition={{
          ...spring.gentle,
          borderColor: { duration: total, times: [0, sent / total, (sent + 0.2) / total, 1] },
        }}
        className="flex h-[68px] w-[520px] items-center gap-4 rounded-[22px] border bg-white/[0.05] pl-6 pr-3.5 shadow-[0_20px_50px_rgba(0,0,0,0.4)]"
      >
        <p className="min-w-0 flex-1 truncate text-[21px] text-[#F4E6D3]" aria-hidden="true">
          {PROMPT.split('').map((ch, i) => (
            <motion.span
              key={i}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.01, delay: 0.4 + i * 0.04 }}
            >
              {ch}
            </motion.span>
          ))}
          <span className="typewriter-cursor ml-0.5 inline-block h-[22px] w-0.5 translate-y-1 bg-[var(--amber)]" />
        </p>
        <span className="relative grid h-11 w-11 shrink-0 place-items-center">
          <motion.span
            initial={{ opacity: 0, scale: 1 }}
            animate={{ opacity: [0, 0.7, 0], scale: [1, 1.6, 2.6] }}
            transition={{ delay: sent + 0.15, duration: 0.9, ease: 'easeOut' }}
            className="absolute inset-0 rounded-full border-2 border-[var(--amber)]"
          />
          <motion.span
            initial={{ backgroundColor: 'rgba(255,255,255,0.08)', color: 'rgba(255,255,255,0.4)', scale: 0.9 }}
            animate={{ backgroundColor: 'rgba(242,140,40,1)', color: 'rgba(20,16,10,1)', scale: [0.9, 1.18, 1] }}
            transition={{ delay: sent, duration: 0.45, ease }}
            className="grid h-11 w-11 place-items-center rounded-full"
          >
            <ArrowUp size={22} strokeWidth={2.4} aria-hidden="true" />
          </motion.span>
        </span>
      </motion.div>
      <div className="flex justify-center gap-3">
        {['Editorial style', '10 slides', 'Research on'].map((label, i) => (
          <motion.span
            key={label}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ ...spring.smooth, delay: sent + 0.3 + i * 0.1 }}
            className="rounded-full border border-white/10 bg-white/[0.03] px-4 py-1.5 text-[15px] text-[#C9C4BB]"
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
const LINKS = ['M0 30 C 70 30, 60 100, 130 100', 'M0 100 L 130 100', 'M0 170 C 70 170, 60 100, 130 100']

/* Step 2: sources flow into an outline that writes itself */
function ResearchScene({ reduced }) {
  return (
    <div className="flex h-full items-center justify-center">
      <ul className="flex h-[200px] w-[190px] flex-col justify-between">
        {SOURCES.map((label, i) => (
          <motion.li
            key={label}
            initial={{ opacity: 0, x: -24 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ ...spring.smooth, delay: 0.1 + i * 0.14 }}
            className="flex h-[60px] items-center gap-3 rounded-2xl border border-white/10 bg-white/[0.05] px-4"
          >
            <span className="h-2 w-2 shrink-0 rounded-full bg-[#9A9BA1]" />
            <span className="truncate text-[15px] text-[#C9C4BB]">{label}</span>
          </motion.li>
        ))}
      </ul>

      <svg viewBox="0 0 130 200" width="130" height="200" fill="none" aria-hidden="true">
        {LINKS.map((d, i) => (
          <g key={d}>
            <motion.path
              d={d}
              stroke="rgba(242,140,40,0.35)"
              strokeWidth="1.5"
              strokeLinecap="round"
              initial={{ pathLength: 0 }}
              animate={{ pathLength: 1 }}
              transition={{ duration: 0.8, delay: 0.55 + i * 0.14, ease: 'easeInOut' }}
            />
            {!reduced && (
              <motion.path
                d={d}
                stroke="var(--amber)"
                strokeWidth="2.5"
                strokeLinecap="round"
                initial={{ pathLength: 0.16, pathOffset: 0, opacity: 0 }}
                animate={{ pathOffset: [0, 0.84], opacity: [0, 1, 1, 0] }}
                transition={{ duration: 1.1, delay: 1.3 + i * 0.22, repeat: Infinity, repeatDelay: 0.5, ease: 'easeInOut' }}
              />
            )}
          </g>
        ))}
      </svg>

      <motion.div
        initial={{ opacity: 0, scale: 0.94 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ ...spring.smooth, delay: 0.5 }}
        className="w-[230px] rounded-2xl border border-white/10 bg-white/[0.05] p-5 shadow-[0_20px_50px_rgba(0,0,0,0.4)]"
      >
        <p className="mb-4 text-[15px] font-medium text-[#F4E6D3]">Outline</p>
        <ol className="space-y-3.5">
          {OUTLINE.map((label, i) => {
            const at = 1.5 + i * 0.45
            return (
              <li key={label} className="flex items-center gap-3">
                <motion.span
                  initial={{ scale: 0, opacity: 0 }}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ ...spring.snappy, delay: at + 0.25 }}
                  className="grid h-[18px] w-[18px] shrink-0 place-items-center rounded-full bg-[var(--amber)] text-[#14100A]"
                >
                  <Check size={12} strokeWidth={3.5} aria-hidden="true" />
                </motion.span>
                <motion.span
                  initial={{ opacity: 0, clipPath: 'inset(0 100% 0 0)' }}
                  animate={{ opacity: 1, clipPath: 'inset(0 0% 0 0)' }}
                  transition={{ duration: 0.5, delay: at, ease }}
                  className="truncate text-[15px] text-[#C9C4BB]"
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
const CHART = [38, 58, 46, 80]

function ChartSlide() {
  return (
    <>
      <div className="h-1.5 w-8 rounded-sm bg-[var(--amber)]" />
      <div className="mt-2 h-2 w-1/2 rounded-sm bg-white/30" />
      <div className="mt-auto flex h-[64px] items-end gap-2">
        {CHART.map((h, i) => (
          <motion.div
            key={i}
            initial={{ scaleY: 0 }}
            animate={{ scaleY: 1 }}
            transition={{ ...spring.gentle, delay: 1.2 + i * 0.12 }}
            style={{ height: `${h}%` }}
            className={`w-full origin-bottom rounded-sm ${i === 3 ? 'bg-[var(--amber)]' : 'bg-white/20'}`}
          />
        ))}
      </div>
    </>
  )
}

const SLIDES = [
  <>
    <div className={`${bar} h-2 w-2/5`} />
    <div className="mt-4 grid flex-1 grid-cols-3 gap-2">
      <div className="rounded bg-white/10" />
      <div className="rounded bg-white/10" />
      <div className="rounded bg-white/10" />
    </div>
  </>,
  <>
    <div className={`${bar} h-2 w-2/5`} />
    <div className="mt-4 grid flex-1 grid-cols-2 gap-3">
      <div className="space-y-2">
        <div className={`${bar} h-1.5 w-full`} />
        <div className={`${bar} h-1.5 w-4/5`} />
        <div className={`${bar} h-1.5 w-3/5`} />
      </div>
      <div className="rounded bg-white/10" />
    </div>
  </>,
  <ChartSlide />,
  <>
    <div className={`${bar} h-2 w-1/3`} />
    <div className="tabular mt-auto text-right text-4xl font-semibold leading-none text-[#F4E6D3]">3.2×</div>
    <div className={`${bar} ml-auto mt-3 h-1.5 w-1/2`} />
  </>,
  <>
    <div className="ml-auto h-2 w-2/5 rounded-sm bg-white/15" />
    <div className="mt-4 flex-1 rounded bg-white/10" />
  </>,
]

const CARD_W = 230
const CARD_H = 129

/* Step 3: the finished slides fan out of a stack, then the chart on the front slide draws */
function DesignScene() {
  const mid = (SLIDES.length - 1) / 2
  return (
    <div className="relative h-full">
      {SLIDES.map((content, i) => {
        const off = i - mid
        const centre = off === 0
        return (
          <motion.div
            key={i}
            initial={{ opacity: 0, x: 0, y: 40, rotate: 0, scale: 0.8 }}
            animate={{
              opacity: 1,
              x: off * 86,
              y: Math.abs(off) * 20 - 6,
              rotate: off * 8,
              scale: centre ? 1.16 : 1,
            }}
            transition={{ ...spring.gentle, delay: 0.15 + Math.abs(off) * 0.14 }}
            style={{
              zIndex: 10 - Math.abs(off),
              width: CARD_W,
              height: CARD_H,
              left: (STAGE_W - CARD_W) / 2,
              top: (STAGE_H - CARD_H) / 2,
            }}
            className={`absolute flex flex-col rounded-xl border bg-[#23262E] p-4 shadow-[0_18px_40px_rgba(0,0,0,0.5)] ${
              centre ? 'border-[rgba(242,140,40,0.5)]' : 'border-white/10'
            }`}
          >
            {content}
          </motion.div>
        )
      })}
    </div>
  )
}

const SCENES = [DescribeScene, ResearchScene, DesignScene]

/* One stage that plays a short film in three parts, with the parts as tabs underneath. */
export default function HowItWorks() {
  const ref = useRef(null)
  const stageRef = useRef(null)
  const inView = useInView(ref, { amount: 0.35 })
  const reduced = useReducedMotion()
  const [active, setActive] = useState(0)
  const [scale, setScale] = useState(1)
  const Scene = SCENES[active]
  const auto = !reduced
  const running = auto && inView

  useLayoutEffect(() => {
    const el = stageRef.current
    if (!el) return undefined
    const fit = () => setScale(el.clientWidth / STAGE_W)
    fit()
    if (typeof ResizeObserver === 'undefined') return undefined
    const ro = new ResizeObserver(fit)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  return (
    <section ref={ref} className="pt-16 sm:pt-24" aria-labelledby="how-heading">
      <Reveal className="mx-auto mb-6 max-w-4xl text-center sm:mb-8">
        <h2 id="how-heading" className="text-xl font-semibold tracking-tight text-[#F4E6D3] sm:text-2xl">
          From a sentence to a finished deck
        </h2>
        <p className="mx-auto mt-1.5 max-w-md text-sm leading-relaxed text-[#9A9BA1]">
          You stay in the conversation the whole way, so you can steer it at any step.
        </p>
      </Reveal>

      <Reveal className="glass-panel mx-auto max-w-4xl overflow-hidden">
        <div
          ref={stageRef}
          className="how-stage relative w-full overflow-hidden"
          style={{ aspectRatio: `${STAGE_W} / ${STAGE_H}` }}
          role="img"
          aria-label={`Illustration: ${STEPS[active].body}`}
        >
          <div
            className="absolute left-0 top-0"
            style={{ width: STAGE_W, height: STAGE_H, transform: `scale(${scale})`, transformOrigin: '0 0' }}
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
                <Scene reduced={reduced} />
              </motion.div>
            </AnimatePresence>
          </div>
        </div>

        <div className="grid grid-cols-3 border-t border-white/[0.08]">
          {STEPS.map((step, i) => {
            const on = i === active
            return (
              <button
                key={step.tab}
                type="button"
                aria-pressed={on}
                onClick={() => setActive(i)}
                className="group relative flex min-h-[48px] cursor-pointer items-center justify-center gap-2 px-2 py-3 text-sm sm:text-[15px]"
              >
                <span className="absolute inset-x-0 top-[-1px] block h-0.5" aria-hidden="true">
                  {on && auto && (
                    <span
                      key={active}
                      className="how-progress block h-full w-full origin-left bg-[var(--amber)]"
                      style={{ animationDuration: `${STEP_SECONDS}s`, animationPlayState: running ? 'running' : 'paused' }}
                      onAnimationEnd={() => setActive((a) => (a + 1) % STEPS.length)}
                    />
                  )}
                  {on && !auto && <span className="block h-full w-full bg-[var(--amber)]" />}
                </span>
                <span className={`tabular transition-colors ${on ? 'text-[var(--amber)]' : 'text-[#6F7077]'}`}>
                  {String(i + 1).padStart(2, '0')}
                </span>
                <span
                  className={`font-medium transition-colors ${on ? 'text-[#F4E6D3]' : 'text-[#9A9BA1] group-hover:text-[#C9C4BB]'}`}
                >
                  {step.tab}
                </span>
              </button>
            )
          })}
        </div>
      </Reveal>

      <p className="mx-auto mt-4 min-h-[2.75rem] max-w-md text-center text-sm leading-relaxed text-[#9A9BA1]">
        {STEPS[active].body}
      </p>
    </section>
  )
}
