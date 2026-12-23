import { useState } from 'react'
import { X, ChevronLeft, ChevronRight, Search } from 'lucide-react'
import { DESIGN_SYSTEMS, CATEGORIES } from '../services/designSystems'
import SlideView from '../components/SlideView'
import ModernTemplateCard from '../components/ModernTemplateCard'

export default function Templates({ onUseTemplate, onBack }) {
  const [selectedCat, setSelectedCat] = useState('All Templates')
  const [search, setSearch] = useState('')
  const [previewTemplate, setPreviewTemplate] = useState(null)
  const [previewSlideIdx, setPreviewSlideIdx] = useState(0)

  const filtered = DESIGN_SYSTEMS.filter((t) => {
    const matchesCat =
      selectedCat === 'All Templates' || t.category === selectedCat
    const matchesSearch =
      t.name.toLowerCase().includes(search.toLowerCase()) ||
      t.tagline.toLowerCase().includes(search.toLowerCase()) ||
      t.category.toLowerCase().includes(search.toLowerCase()) ||
      t.features.some((f) => f.toLowerCase().includes(search.toLowerCase()))
    return matchesCat && matchesSearch
  })

  // Simulated slide deck for the interactive preview modal
  const getSimulatedSlides = (tmpl) => [
    {
      title: tmpl.sampleTitle,
      content: {
        layout: 'full_bleed_hero',
        purpose: tmpl.sampleSubtitle,
        bullets: [{ text: tmpl.sampleSubtitle, source_ids: [] }],
      },
    },
    {
      title: 'How the layout is built',
      content: {
        layout: 'cards_hierarchy',
        cards: tmpl.sampleKpis.map((k, i) => ({
          title: k.label,
          description: k.description,
          badge: `0${i + 1}`,
        })),
        bullets: tmpl.features.map((f) => ({ text: f, source_ids: [] })),
      },
    },
    {
      title: 'Numbers at a glance',
      content: {
        layout: 'stats_kpi',
        kpis: tmpl.sampleKpis,
        bullets: [{ text: tmpl.sampleStat, source_ids: [] }],
      },
    },
    {
      title: 'The takeaway',
      content: {
        layout: 'quote_testimonial',
        quote: {
          text: `“This is how a quote slide looks in ${tmpl.name}.”`,
          author: 'Sample speaker',
          role: tmpl.tagline,
        },
        bullets: [{ text: 'Closing point', source_ids: [] }],
      },
    },
  ]

  return (
    <div className="home-shell relative min-h-screen text-on-surface px-4 pb-16 pt-6 sm:px-6 sm:pt-8 md:px-12">
      <div className="mx-auto max-w-7xl">
        {/* Studio Header */}
        <div className="mb-6 sm:mb-8 flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-[#F4E6D3] md:text-3xl">Deck styles</h1>
            <p className="mt-1.5 max-w-lg text-sm leading-relaxed text-[#9A9BA1]">
              {DESIGN_SYSTEMS.length} styles. Each one sets the type, colour and layout of the whole deck.
            </p>
          </div>

          {/* Quick Search */}
          <div className="w-full md:w-72">
            <div className="relative">
              <Search
                size={15}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-[#888A90]"
              />
              <input
                type="text"
                placeholder="Search styles"
                aria-label="Search styles"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="h-9 w-full rounded-lg border border-white/[0.1] bg-white/[0.04] pl-9 pr-4 text-sm text-[#F4E6D3] placeholder:text-[#9A9BA1] transition-colors focus:border-[#F28C28]/60 focus:outline-none"
              />
            </div>
          </div>
        </div>

        {/* Category Pill Filters (Horizontally scrollable on mobile) */}
        <div className="mb-6 flex gap-2 overflow-x-auto pb-2 scrollbar-none sm:flex-wrap">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              onClick={() => setSelectedCat(cat)}
              aria-pressed={selectedCat === cat}
              className={`shrink-0 cursor-pointer rounded-full px-3.5 py-1.5 text-[13px] font-medium ${
                selectedCat === cat
                  ? 'liquid-glass-pill-active'
                  : 'liquid-glass-pill'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        {/* Templates Grid (1 col on mobile, 2 on tablet, 3 on desktop) */}
        <div className="template-grid grid grid-cols-1 gap-5 sm:gap-6 md:grid-cols-2 lg:grid-cols-3">
          {filtered.map((tmpl) => (
            <ModernTemplateCard
              key={tmpl.id}
              tmpl={tmpl}
              onInspect={(t) => {
                setPreviewTemplate(t)
                setPreviewSlideIdx(0)
              }}
              onUse={(t) => onUseTemplate(t)}
            />
          ))}
        </div>
      </div>

            {/* ========================================================= */}
      {/* EXPANDED INTERACTIVE MULTI-SLIDE PREVIEW MODAL             */}
      {/* ========================================================= */}
      {previewTemplate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-2 sm:p-4 backdrop-blur-md">
          <div className="relative flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden liquid-glass-modal shadow-2xl">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-white/[0.08] px-4 sm:px-6 py-3 sm:py-4">
              <div className="flex items-center gap-2.5">
                <div
                  className="h-3.5 w-3.5 rounded-full border border-white/20"
                  style={{ backgroundColor: previewTemplate.accent }}
                />
                <div>
                  <h2 className="text-sm sm:text-base font-bold text-[#F4E6D3]">
                    {previewTemplate.name}
                  </h2>
                  <p className="text-xs text-[#9A9BA1]">
                    {previewTemplate.fonts} · {previewTemplate.category}
                  </p>
                </div>
              </div>
              <button
                onClick={() => setPreviewTemplate(null)}
                aria-label="Close preview"
                className="rounded-lg p-1.5 text-[#C5C0B8] hover:text-[#F4E6D3] hover:bg-white/[0.08] cursor-pointer transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            {/* Modal Body: Active Slide View */}
            <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto p-3 sm:p-6">
              <div className="w-full max-w-3xl">
                {/* Slide Stage */}
                <div className="rounded-xl overflow-hidden shadow-2xl border border-white/[0.1]">
                  <SlideView
                    slide={getSimulatedSlides(previewTemplate)[previewSlideIdx]}
                    themeId={previewTemplate.id}
                    first={previewSlideIdx === 0}
                  />
                </div>

                {/* Slide Stepper Controls */}
                <div className="mt-3 sm:mt-4 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <button
                      disabled={previewSlideIdx === 0}
                      onClick={() => setPreviewSlideIdx((i) => Math.max(0, i - 1))}
                      className="liquid-glass-btn rounded-lg p-1.5 text-[#F4E6D3] disabled:opacity-30 cursor-pointer"
                    >
                      <ChevronLeft size={16} />
                    </button>
                    <span className="text-xs font-medium text-[#C5C0B8]">
                      Slide {previewSlideIdx + 1} of 4:
                      <span className="ml-1 text-[#F4E6D3] font-semibold">
                        {previewSlideIdx === 0
                          ? 'Cover'
                          : previewSlideIdx === 1
                          ? 'Cards'
                          : previewSlideIdx === 2
                          ? 'Metrics'
                          : 'Quote'}
                      </span>
                    </span>
                    <button
                      disabled={previewSlideIdx === 3}
                      onClick={() => setPreviewSlideIdx((i) => Math.min(3, i + 1))}
                      className="liquid-glass-btn rounded-lg p-1.5 text-[#F4E6D3] disabled:opacity-30 cursor-pointer"
                    >
                      <ChevronRight size={16} />
                    </button>
                  </div>

                  {/* Slide Thumbnail Dots */}
                  <div className="flex items-center gap-1.5">
                    {[0, 1, 2, 3].map((idx) => (
                      <button
                        key={idx}
                        aria-label={`Go to slide ${idx + 1}`}
                        onClick={() => setPreviewSlideIdx(idx)}
                        className={`h-2 rounded-full transition-[width,height,background-color] cursor-pointer ${
                          previewSlideIdx === idx
                            ? 'w-5 bg-[#F28C28]'
                            : 'w-2 bg-white/20 hover:bg-white/40'
                        }`}
                      />
                    ))}
                  </div>
                </div>
              </div>
            </div>

            {/* Modal Footer */}
            <div className="flex flex-col sm:flex-row items-center justify-between gap-3 border-t border-white/[0.08] bg-black/30 px-4 sm:px-6 py-3">
              <p className="hidden sm:block max-w-md text-xs text-[#888A90] truncate">
                {previewTemplate.tagline}
              </p>
              <div className="flex w-full sm:w-auto justify-end gap-2">
                <button
                  onClick={() => setPreviewTemplate(null)}
                  className="liquid-glass-btn rounded-full px-4 py-1.5 text-xs font-medium text-[#F4E6D3] cursor-pointer"
                >
                  Close
                </button>
                <button
                  onClick={() => {
                    const t = previewTemplate
                    setPreviewTemplate(null)
                    onUseTemplate(t)
                  }}
                  className="liquid-glass-btn-primary flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold cursor-pointer"
                >
                  <span>Use this style</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
