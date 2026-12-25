import { motion, useMotionValue, useTransform } from 'framer-motion'

// How far each half travels along the logo's diagonal cut, in viewBox units
const REACH = { x: 145, y: -68 }

/* `slide` is an optional motion value: 0 is the logo at rest, 1 is both halves fully slid apart.
   The same two shapes are in public/favicon.svg: change both together. */
export default function BrandLogo({ size = 18, className = 'text-[#FF8033]', slide }) {
  const rest = useMotionValue(0)
  const amount = slide || rest
  const topX = useTransform(amount, (v) => v * REACH.x)
  const topY = useTransform(amount, (v) => v * REACH.y)
  const bottomX = useTransform(amount, (v) => v * -REACH.x)
  const bottomY = useTransform(amount, (v) => v * -REACH.y)
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 1024 1024"
      fill="currentColor"
      overflow="visible"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 ${className}`}
    >
      <motion.path
        style={{ x: topX, y: topY }}
        d="M1016 41C1016 172 955.5 264.5 822 326L252 594C177 553 140 467.5 140 390C140 195 298 41 495 41Z"
      />
      <motion.path
        style={{ x: bottomX, y: bottomY }}
        d="M776 417C887 464 946 545 946 661C946 841 765 983 538 983H8C8 863 84 756 209.5 694Z"
      />
    </svg>
  )
}
