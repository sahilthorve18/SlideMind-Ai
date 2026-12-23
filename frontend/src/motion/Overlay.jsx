import { motion } from 'framer-motion'
import { duration, pop } from './tokens'

/* Dimmed layer behind a modal. Wrap the modal in <AnimatePresence> to get the exit as well. */
export function Backdrop({ children, className = '', ...rest }) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: duration.base }}
      className={className}
      {...rest}
    >
      {children}
    </motion.div>
  )
}

/* The modal surface: scales up a touch as it arrives. */
export function Panel({ children, className = '', ...rest }) {
  return (
    <motion.div role="dialog" aria-modal="true" {...pop} className={className} {...rest}>
      {children}
    </motion.div>
  )
}
