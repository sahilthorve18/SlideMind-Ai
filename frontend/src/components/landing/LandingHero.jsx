import { RevealGroup, RevealItem } from '../../motion/Reveal'

/* Headline block shared by the home page and the empty chat screen. */
export default function LandingHero() {
  return (
    <RevealGroup inView={false} step={0.09} className="mx-auto max-w-4xl pt-4 pb-8 text-center sm:pt-10 sm:pb-10">
      <RevealItem as="h1" className="display-title">
        Turn your ideas into <em>extraordinary</em> presentations.
      </RevealItem>
      <RevealItem as="p" className="mx-auto mt-5 max-w-xl text-base leading-relaxed text-[#C9C4BB] sm:text-lg">
        Describe the deck you need. SlideMind researches the topic, writes the slides and designs them.
      </RevealItem>
    </RevealGroup>
  )
}
