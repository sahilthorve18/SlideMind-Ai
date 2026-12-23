import { useId, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { duration, ease } from './tokens'

/* Label that appears after a short hover or on keyboard focus. Wrap a single control. */
export default function Tooltip({ label, children, side = 'top' }) {
  const [open, setOpen] = useState(false)
  const timer = useRef(null)
  const id = useId()

  const show = (delay) => {
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setOpen(true), delay)
  }
  const hide = () => {
    clearTimeout(timer.current)
    setOpen(false)
  }

  const pos = side === 'top' ? 'bottom-full mb-2' : 'top-full mt-2'
  const from = side === 'top' ? 4 : -4

  return (
    <span
      className="relative inline-flex"
      onPointerEnter={(e) => e.pointerType !== 'touch' && show(350)}
      onPointerLeave={hide}
      onPointerDown={hide}
      onFocus={(e) => e.target.matches?.(':focus-visible') && show(0)}
      onBlur={hide}
      aria-describedby={open ? id : undefined}
    >
      {children}
      <AnimatePresence>
        {open && (
          <motion.span
            id={id}
            role="tooltip"
            initial={{ opacity: 0, y: from, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, scale: 0.98 }}
            transition={{ duration: duration.fast, ease }}
            className={`pointer-events-none absolute left-1/2 z-[60] -translate-x-1/2 whitespace-nowrap rounded-md border border-white/[0.12] bg-[#22242A] px-2 py-1 text-xs font-medium text-[#F4E6D3] shadow-lg ${pos}`}
          >
            {label}
          </motion.span>
        )}
      </AnimatePresence>
    </span>
  )
}
