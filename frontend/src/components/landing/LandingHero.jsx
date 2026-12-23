import { motion } from 'framer-motion'
import { ease } from '../../motion/tokens'

const HEADLINE = [
  ['Turn'], ['your'], ['ideas'], ['into'], ['extraordinary', true], ['presentations.'],
]

const word = {
  hidden: { opacity: 0, y: 14, filter: 'blur(10px)' },
  show: { opacity: 1, y: 0, filter: 'blur(0px)', transition: { duration: 0.7, ease } },
}

/* Headline block shared by the home page and the empty chat screen. */
export default function LandingHero() {
  return (
    <motion.div
      initial="hidden"
      animate="show"
      variants={{ hidden: {}, show: { transition: { staggerChildren: 0.07 } } }}
      className="mx-auto max-w-4xl pt-4 pb-8 text-center sm:pt-10 sm:pb-10"
    >
      <h1 className="display-title" aria-label="Turn your ideas into extraordinary presentations.">
        {HEADLINE.map(([text, accent], i) => (
          <motion.span key={i} variants={word} aria-hidden="true" className="inline-block will-change-transform">
            {accent ? <em>{text}</em> : text}
            {i < HEADLINE.length - 1 ? '\u00A0' : ''}
          </motion.span>
        ))}
      </h1>
      <motion.p
        variants={word}
        className="mx-auto mt-5 max-w-xl text-base leading-relaxed text-[#C9C4BB] sm:text-lg"
      >
        Describe the deck you need. SlideMind researches the topic, writes the slides and designs them.
      </motion.p>
    </motion.div>
  )
}
