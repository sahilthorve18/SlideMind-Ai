import { useRef } from 'react'
import { motion, useReducedMotion, useScroll, useTransform } from 'framer-motion'
import { DESIGN_SYSTEMS } from '../../services/designSystems'
import StyleCarousel from './StyleCarousel'

/* A 3D carousel of deck styles with a link to the full gallery. Shared by the home page and the empty chat screen. */
export default function TemplateShowcase({ onUse, onOpenAll }) {
  const ref = useRef(null)
  const reduced = useReducedMotion()
  // tied to the scroll position, so it also plays backwards
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start 0.98', 'start 0.62'] })
  const opacity = useTransform(scrollYProgress, [0, 1], [0, 1])
  const y = useTransform(scrollYProgress, [0, 1], [56, 0])
  const linkY = useTransform(scrollYProgress, [0.2, 1], [80, 0])
  return (
    <section className="pt-10 sm:pt-16">
      <div ref={ref} className="mb-6 flex items-end justify-between gap-4 sm:mb-8">
        <motion.div style={reduced ? undefined : { opacity, y }}>
          <h2 className="text-xl font-semibold tracking-tight text-[#F4E6D3] sm:text-2xl">Start from a style</h2>
          <p className="mt-1.5 max-w-md text-sm leading-relaxed text-[#9A9BA1]">
            A style sets the type, colour and layout of the whole deck. You can change it later.
          </p>
        </motion.div>
        {onOpenAll && (
          <motion.button
            style={reduced ? undefined : { opacity, y: linkY }}
            type="button"
            onClick={onOpenAll}
            className="shrink-0 cursor-pointer rounded-lg px-2.5 py-1.5 text-sm font-medium text-[#C9C4BB] transition-colors hover:bg-white/[0.06] hover:text-[#F4E6D3]"
          >
            All {DESIGN_SYSTEMS.length} styles
            <span aria-hidden="true" className="ml-1.5">→</span>
          </motion.button>
        )}
      </div>
      <StyleCarousel items={DESIGN_SYSTEMS} onUse={onUse} onInspect={onOpenAll} />
    </section>
  )
}
