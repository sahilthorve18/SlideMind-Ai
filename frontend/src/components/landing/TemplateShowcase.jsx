import ModernTemplateCard from '../ModernTemplateCard'
import { DESIGN_SYSTEMS } from '../../services/designSystems'
import { Reveal, RevealGroup, RevealItem } from '../../motion/Reveal'

/* Six deck styles with a link to the full gallery. Shared by the home page and the empty chat screen. */
export default function TemplateShowcase({ onUse, onOpenAll }) {
  return (
    <section className="pt-10 sm:pt-16">
      <Reveal className="mb-6 flex items-end justify-between gap-4 sm:mb-8">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-[#F4E6D3] sm:text-2xl">Start from a style</h2>
          <p className="mt-1.5 max-w-md text-sm leading-relaxed text-[#9A9BA1]">
            A style sets the type, colour and layout of the whole deck. You can change it later.
          </p>
        </div>
        {onOpenAll && (
          <button
            type="button"
            onClick={onOpenAll}
            className="shrink-0 cursor-pointer rounded-lg px-2.5 py-1.5 text-sm font-medium text-[#C9C4BB] transition-colors hover:bg-white/[0.06] hover:text-[#F4E6D3]"
          >
            All {DESIGN_SYSTEMS.length} styles
            <span aria-hidden="true" className="ml-1.5">→</span>
          </button>
        )}
      </Reveal>
      <RevealGroup className="template-grid grid grid-cols-1 gap-5 sm:gap-6 md:grid-cols-2 lg:grid-cols-3">
        {DESIGN_SYSTEMS.slice(0, 6).map((tmpl) => (
          <RevealItem key={tmpl.id} className="flex">
            <ModernTemplateCard tmpl={tmpl} onInspect={onOpenAll} onUse={() => onUse?.(tmpl)} />
          </RevealItem>
        ))}
      </RevealGroup>
    </section>
  )
}
