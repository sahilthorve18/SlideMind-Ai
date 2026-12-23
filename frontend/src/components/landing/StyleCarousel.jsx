import { useEffect, useRef, useState } from 'react'
import { animate, motion, useMotionValue, useMotionValueEvent, useReducedMotion, useTransform } from 'framer-motion'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import ModernTemplateCard from '../ModernTemplateCard'
import { spring } from '../../motion/tokens'

const REACH = 3 // cards kept mounted on each side of the centre
const clamp = (v, a, b) => Math.min(b, Math.max(a, v))

function FlowCard({ index, pos, step, centred, onSelect, children, label }) {
  const off = useTransform(pos, (p) => index - p)
  // neighbours turn away and recede; past the first one they pack closer together
  const x = useTransform(off, (o) => Math.sign(o) * (Math.min(Math.abs(o), 1) * step + Math.max(Math.abs(o) - 1, 0) * step * 0.62))
  const z = useTransform(off, (o) => -Math.min(Math.abs(o), 4) * 170)
  const rotateY = useTransform(off, (o) => clamp(o, -1, 1) * -42)
  const opacity = useTransform(off, (o) => clamp(3.2 - Math.abs(o), 0, 1))
  const shade = useTransform(off, (o) => clamp(Math.abs(o) * 0.34, 0, 0.72))
  const zIndex = useTransform(off, (o) => 50 - Math.round(Math.abs(o) * 10))

  return (
    <motion.li style={{ x, z, rotateY, opacity, zIndex }} className="flow-card absolute left-1/2 top-0 h-full" aria-hidden={!centred}>
      <div className="flex h-full" inert={centred ? undefined : ''}>{children}</div>
      <motion.div style={{ opacity: shade }} className="pointer-events-none absolute inset-0 rounded-[1.25rem] bg-[#0E0F12]" />
      {/* stays mounted when centred: a touch drag that began here ends if its target is removed */}
      <button
        type="button"
        tabIndex={-1}
        aria-label={label}
        onClick={onSelect}
        className={`absolute inset-0 cursor-pointer rounded-[1.25rem] ${centred ? 'pointer-events-none' : ''}`}
        aria-hidden="true"
      />
    </motion.li>
  )
}

/* A 3D strip of deck styles: drag or flick it, click a neighbour, or use the arrow keys. */
export default function StyleCarousel({ items, onUse, onInspect }) {
  const reduced = useReducedMotion()
  const boxRef = useRef(null)
  const startAt = Math.min(2, items.length - 1)
  const pos = useMotionValue(startAt)
  const [active, setActive] = useState(startAt)
  const [step, setStep] = useState(300)
  const drag = useRef({ from: 0, moved: false })

  useEffect(() => {
    const fit = () => setStep(clamp((boxRef.current?.clientWidth || 900) * 0.3, 210, 330))
    fit()
    window.addEventListener('resize', fit)
    return () => window.removeEventListener('resize', fit)
  }, [])

  useMotionValueEvent(pos, 'change', (p) => setActive(clamp(Math.round(p), 0, items.length - 1)))

  const goTo = (i) => {
    const to = clamp(Math.round(i), 0, items.length - 1)
    if (reduced) pos.set(to)
    else animate(pos, to, spring.gentle)
  }

  const onKeyDown = (e) => {
    if (e.key === 'ArrowRight') goTo(active + 1)
    else if (e.key === 'ArrowLeft') goTo(active - 1)
    else return
    e.preventDefault()
  }

  const arrow = 'liquid-glass-pill grid h-11 w-11 cursor-pointer place-items-center rounded-full disabled:cursor-default disabled:opacity-35'

  return (
    <div role="group" aria-roledescription="carousel" aria-label="Deck styles" onKeyDown={onKeyDown}>
      <motion.ul
        ref={boxRef}
        className="relative h-[400px] cursor-grab select-none active:cursor-grabbing sm:h-[440px]"
        style={{ perspective: 1300, touchAction: 'pan-y' }}
        onPointerDownCapture={() => {
          // recorded here, not in onPanStart: framer calls that a frame after the first onPan
          pos.stop()
          drag.current = { from: pos.get(), moved: false }
        }}
        onPointerUp={() => {
          // a press that caught the strip mid-glide still has to settle on a card
          if (!drag.current.moved && !Number.isInteger(pos.get())) goTo(pos.get())
        }}
        onPan={(_, info) => {
          drag.current.moved = true
          pos.set(clamp(drag.current.from - info.offset.x / step, -0.4, items.length - 0.6))
        }}
        onPanEnd={(_, info) => {
          goTo(pos.get() - (info.velocity.x / step) * 0.22)
          setTimeout(() => (drag.current.moved = false), 0)
        }}
        onClickCapture={(e) => {
          // letting go after a drag must not press whatever is under the cursor
          if (!drag.current.moved) return
          e.preventDefault()
          e.stopPropagation()
        }}
        onDragStart={(e) => e.preventDefault()}
      >
        {items.map((tmpl, i) =>
          Math.abs(i - active) > REACH ? null : (
            <FlowCard key={tmpl.id} index={i} pos={pos} step={step} centred={i === active} label={`Show ${tmpl.name}`} onSelect={() => goTo(i)}>
              <ModernTemplateCard tmpl={tmpl} onInspect={onInspect} onUse={() => onUse?.(tmpl)} />
            </FlowCard>
          ),
        )}
      </motion.ul>
      <div className="mt-6 flex items-center justify-center gap-5">
        <button type="button" className={arrow} aria-label="Previous style" disabled={active === 0} onClick={() => goTo(active - 1)}>
          <ChevronLeft size={18} aria-hidden="true" />
        </button>
        <p className="tabular min-w-[11rem] text-center text-sm text-[#C9C4BB]" aria-live="polite">
          {items[active].name}
          <span className="ml-2 text-[#9A9BA1]">{active + 1} / {items.length}</span>
        </p>
        <button type="button" className={arrow} aria-label="Next style" disabled={active === items.length - 1} onClick={() => goTo(active + 1)}>
          <ChevronRight size={18} aria-hidden="true" />
        </button>
      </div>
    </div>
  )
}
