import { motion } from 'framer-motion'
import { rise, stagger } from './tokens'

/* Fades and lifts content in the first time it scrolls into view. */
export function Reveal({ children, className, as = 'div', delay = 0 }) {
  const Tag = motion[as] || motion.div
  return (
    <Tag
      className={className}
      variants={rise}
      initial="hidden"
      whileInView="show"
      viewport={{ once: true, margin: '0px 0px -10% 0px' }}
      transition={{ delay }}
    >
      {children}
    </Tag>
  )
}

/* Parent that reveals its RevealItem children one after another. */
export function RevealGroup({ children, className, step = 0.06, delay = 0, inView = true }) {
  const view = inView
    ? { whileInView: 'show', viewport: { once: true, margin: '0px 0px -10% 0px' } }
    : { animate: 'show' }
  return (
    <motion.div className={className} variants={stagger(step, delay)} initial="hidden" {...view}>
      {children}
    </motion.div>
  )
}

export function RevealItem({ children, className, as = 'div' }) {
  const Tag = motion[as] || motion.div
  return (
    <Tag className={className} variants={rise}>
      {children}
    </Tag>
  )
}
