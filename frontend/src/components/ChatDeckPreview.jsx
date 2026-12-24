import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { duration, ease, spring } from '../motion/tokens'
import {
  ChevronLeft,
  ChevronRight,
  Play,
  ExternalLink,
  FileText,
  Download,
  Loader2,
  History,
  RotateCcw,
  Check,
} from 'lucide-react'
import SlideView from './SlideView'
import ExportModal from './ExportModal'
import ShareButton from './ShareButton'
import { api } from '../services/api'
import { getDesignSystemById } from '../services/designSystems'
import { useApp } from '../context/AppContext'

const SLIDE_ACTIONS = [
  { id: 'shorter', label: 'Shorter' },
  { id: 'simpler', label: 'Simpler' },
  { id: 'visual', label: 'More visual' },
  { id: 'data', label: 'Add data' },
]

export default function ChatDeckPreview({
  presentationId,
  onOpenPresent,
  onOpenWorkspace,
  onQuickPrompt,
  versionId = null,
  onRestored,
}) {
  const { presentationsVersion, notifyPresentationsUpdated, toast } = useApp() || {}
  // Which saved version is on screen: one fixed by the parent (an older chat message), one picked from the
  // History menu, or none (the live deck).
  const [pickedVid, setPickedVid] = useState(null)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [versions, setVersions] = useState(null)
  const [restoring, setRestoring] = useState(false)
  const vid = versionId || pickedVid
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [isUpdating, setIsUpdating] = useState(false)
  const [error, setError] = useState(null)
  const [idx, setIdxRaw] = useState(0)
  // which way the next slide should enter from
  const dirRef = useRef(1)
  const setIdx = (next) =>
    setIdxRaw((prev) => {
      const value = typeof next === 'function' ? next(prev) : next
      if (value !== prev) dirRef.current = value > prev ? 1 : -1
      return value
    })
  const [showNotes, setShowNotes] = useState(false)
  const [exportModalOpen, setExportModalOpen] = useState(false)

  useEffect(() => {
    if (!presentationId) return
    let active = true
    if (!data) {
      setLoading(true)
    } else {
      setIsUpdating(true)
    }
    setError(null)
    ;(vid ? api.getVersion(presentationId, vid) : api.presentation(presentationId))
      .then((res) => {
        if (active) {
          setData(res)
          setLoading(false)
          setIsUpdating(false)
          if (res?.slides?.length) {
            setIdx((prev) => Math.min(prev, res.slides.length - 1))
          }
        }
      })
      .catch((err) => {
        if (active) {
          if (!data) {
            setError(err.message || 'Could not load slide deck preview.')
          }
          setLoading(false)
          setIsUpdating(false)
        }
      })
    return () => {
      active = false
    }
  }, [presentationId, presentationsVersion, vid])

  // The deck changed (a chat edit, or a restore made from another card): go back to showing the live deck
  useEffect(() => {
    setPickedVid(null)
    setHistoryOpen(false)
  }, [presentationsVersion])

  const [acting, setActing] = useState(null)
  const runAction = async (action) => {
    const position = currentSlide.position
    setActing(action.id)
    try {
      await api.regenerateSlide(presentationId, position, { action: action.id })
      toast?.(`Slide ${position} updated. The version before is in History.`, 'success')
      notifyPresentationsUpdated?.()
    } catch (err) {
      toast?.(err.message || 'The slide could not be changed.', 'error')
    } finally {
      setActing(null)
    }
  }

  const toggleHistory = () => {
    const next = !historyOpen
    setHistoryOpen(next)
    if (next) {
      setVersions(null)
      api
        .listVersions(presentationId)
        .then((res) => setVersions(res.versions || []))
        .catch(() => setVersions([]))
    }
  }

  const restore = async () => {
    if (!vid || restoring) return
    setRestoring(true)
    try {
      await api.restoreVersion(presentationId, vid)
      toast?.(`Restored version ${data?.version?.number ?? ''}. It is now the current deck.`, 'success')
      setPickedVid(null)
      setHistoryOpen(false)
      notifyPresentationsUpdated?.()
      onRestored?.()
    } catch (err) {
      toast?.(err.message || 'Could not restore this version.', 'error')
    } finally {
      setRestoring(false)
    }
  }

  const when = (iso) => {
    if (!iso) return ''
    const d = new Date(iso)
    return isNaN(d) ? '' : d.toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
  }

  if (loading) {
    return (
      <div className="my-4 flex items-center justify-center rounded-2xl border border-white/10 bg-white/[0.02] p-8 text-xs text-outline font-mono gap-2 backdrop-blur-md">
        <Loader2 size={16} className="animate-spin text-primary" />
        <span>Loading slides…</span>
      </div>
    )
  }

  if (error || !data || !data.slides?.length) {
    return null
  }

  const slides = data.slides
  const currentSlide = slides[Math.min(idx, slides.length - 1)]
  const themeId = data.settings?.theme || 'swiss_minimal'
  const design = getDesignSystemById(themeId)
  const viewingOld = Boolean(vid) && data.version && !data.version.is_latest

  return (
    <motion.div
      initial={{ opacity: 0, y: 16, scale: 0.985 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={spring.gentle}
      className="glass-panel my-4 p-4 md:p-5"
    >
      {/* Deck Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3.5 border-b border-white/[0.08]">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="min-w-0">
            <h4 className="font-medium text-sm text-white truncate max-w-xs md:max-w-md">
              {data.title || 'Untitled presentation'}
            </h4>
            <div className="tabular flex items-center gap-2 text-xs text-[#9A9BA1]">
              <span>{slides.length} slides</span>
              <span>•</span>
              <span>{themeId.startsWith('brand:') ? data.settings?.brand?.name || 'My template' : design?.name || themeId}</span>
              {isUpdating && (
                <>
                  <span>•</span>
                  <span className="inline-flex items-center gap-1 text-[#F28C28]">
                    <Loader2 size={10} className="animate-spin" />
                    <span>Updating slides…</span>
                  </span>
                </>
              )}
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center gap-2 [&>button]:whitespace-nowrap">
          <button
            onClick={() => onOpenPresent?.(data, idx)}
            className="flex items-center gap-1.5 rounded-full liquid-glass-btn-primary px-3 py-1.5 text-xs font-semibold text-[#101114] cursor-pointer shadow-md transition active:scale-95"
          >
            <Play size={12} fill="currentColor" />
            <span>Present</span>
          </button>

          {!viewingOld && (
            <button
              onClick={() => onOpenWorkspace?.(data.id)}
              className="flex items-center gap-1.5 rounded-full liquid-glass-btn px-3 py-1.5 text-xs font-medium text-[#F4E6D3] hover:text-white cursor-pointer transition-colors"
            >
              <span>Open editor</span>
              <ExternalLink size={12} />
            </button>
          )}

          {!viewingOld && (
            <button
              onClick={() => setExportModalOpen(true)}
              className="flex items-center gap-1.5 rounded-full liquid-glass-btn px-3 py-1.5 text-xs font-medium text-[#F4E6D3] hover:text-[#F28C28] cursor-pointer transition-colors"
              title="Export as PowerPoint or PDF"
            >
              <Download size={13} />
              <span>Export</span>
            </button>
          )}

          {!viewingOld && (
            <ShareButton
              presentationId={presentationId}
              className="flex items-center gap-1.5 rounded-full liquid-glass-btn px-3 py-1.5 text-xs font-medium text-[#F4E6D3] hover:text-[#F28C28] cursor-pointer transition-colors"
            />
          )}

          {!versionId && (
            <div className="relative">
              <button
                onClick={toggleHistory}
                aria-expanded={historyOpen}
                className={`flex items-center gap-1.5 rounded-full liquid-glass-btn px-3 py-1.5 text-xs font-medium cursor-pointer transition-colors ${
                  historyOpen || pickedVid ? 'text-[#F28C28]' : 'text-[#F4E6D3] hover:text-[#F28C28]'
                }`}
                title="Earlier versions of this deck"
              >
                <History size={13} />
                <span>History</span>
              </button>
              {historyOpen && (
                <div className="absolute right-0 top-full z-30 mt-2 w-72 max-h-72 overflow-y-auto rounded-xl border border-white/[0.14] bg-[#141416] p-1.5 shadow-2xl">
                  {versions === null ? (
                    <div className="flex items-center gap-2 px-3 py-3 text-xs text-zinc-400">
                      <Loader2 size={13} className="animate-spin" />
                      <span>Loading versions…</span>
                    </div>
                  ) : versions.length === 0 ? (
                    <div className="px-3 py-3 text-xs text-zinc-400">
                      No earlier versions yet. One is saved each time you change the deck.
                    </div>
                  ) : (
                    versions.map((v) => {
                      const active = v.is_latest ? !pickedVid : pickedVid === v.id
                      return (
                        <button
                          key={v.id}
                          disabled={!v.restorable}
                          onClick={() => {
                            setPickedVid(v.is_latest ? null : v.id)
                            setIdx(0)
                            setHistoryOpen(false)
                          }}
                          className={`flex w-full items-start gap-2 rounded-lg px-2.5 py-2 text-left transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-40 ${
                            active ? 'bg-[#F28C28]/15' : 'hover:bg-white/[0.06]'
                          }`}
                        >
                          <span className="mt-0.5 w-4 shrink-0 text-[#F28C28]">{active && <Check size={13} />}</span>
                          <span className="min-w-0 flex-1">
                            <span className="flex items-center gap-1.5 text-xs font-medium text-[#F4E6D3]">
                              <span>Version {v.version_number}</span>
                              {v.is_latest && (
                                <span className="rounded-full bg-emerald-500/15 px-1.5 py-px text-xs text-emerald-300">Current</span>
                              )}
                            </span>
                            <span className="block truncate text-[11px] text-zinc-400">{v.reason}</span>
                            <span className="block text-xs text-zinc-500 font-mono">
                              {v.slide_count} slides · {when(v.created_at)}
                            </span>
                          </span>
                        </button>
                      )
                    })
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Older-version banner */}
      {viewingOld && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#F28C28]/30 bg-[#F28C28]/10 px-3.5 py-2 text-xs">
          <div className="flex min-w-0 items-center gap-2 text-[#F4E6D3]">
            <History size={13} className="shrink-0 text-[#F28C28]" />
            <span className="truncate">
              <span className="font-medium">Version {data.version.number}</span>
              <span className="text-[#C5C0B8]"> · an earlier version, saved {when(data.version.created_at)}</span>
            </span>
          </div>
          <div className="flex items-center gap-2">
            {pickedVid && (
              <button
                onClick={() => setPickedVid(null)}
                className="rounded-full px-2.5 py-1 text-[#C5C0B8] hover:text-white cursor-pointer transition-colors"
              >
                Back to current
              </button>
            )}
            <button
              onClick={restore}
              disabled={restoring}
              className="flex items-center gap-1.5 rounded-full bg-[#F28C28] px-3 py-1 font-semibold text-[#101114] hover:bg-[#DFA36D] disabled:opacity-60 cursor-pointer transition-colors"
            >
              {restoring ? <Loader2 size={12} className="animate-spin" /> : <RotateCcw size={12} />}
              <span>Restore this version</span>
            </button>
          </div>
        </div>
      )}

      {/* Slide Preview Canvas */}
      <div className="relative mt-3.5 w-full rounded-xl overflow-hidden border border-white/[0.12] shadow-xl group">
        <motion.div
          key={idx}
          initial={{ opacity: 0, x: dirRef.current * 28 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: duration.base, ease }}
        >
          <SlideView
            key={`${currentSlide?.position}-${vid || data.updated_at || presentationsVersion}`}
            slide={currentSlide}
            themeId={themeId}
            designSystem={design}
            first={idx === 0}
          />
        </motion.div>
        {acting && (
          <div role="status" className="absolute inset-0 flex items-center justify-center gap-2 bg-black/55 text-sm font-medium text-white backdrop-blur-[2px]">
            <Loader2 size={16} className="animate-spin" />
            <span>Rewriting this slide</span>
          </div>
        )}

        {/* Hover Slide Nav Buttons */}
        <button
          disabled={idx === 0}
          onClick={() => setIdx((i) => Math.max(0, i - 1))}
          className="absolute left-3 top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-black/60 border border-white/20 text-white flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity disabled:opacity-0 hover:bg-black/80 cursor-pointer shadow-lg"
          title="Previous slide"
          aria-label="Previous slide"
        >
          <ChevronLeft size={16} />
        </button>
        <button
          disabled={idx === slides.length - 1}
          onClick={() => setIdx((i) => Math.min(slides.length - 1, i + 1))}
          className="absolute right-3 top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-black/60 border border-white/20 text-white flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity disabled:opacity-0 hover:bg-black/80 cursor-pointer shadow-lg"
          title="Next slide"
          aria-label="Next slide"
        >
          <ChevronRight size={16} />
        </button>
      </div>

      {/* Slide Controls Bar */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-2">
          <button
            disabled={idx === 0}
            onClick={() => setIdx((i) => Math.max(0, i - 1))}
            className="rounded-md border border-white/10 bg-white/[0.03] p-1 text-zinc-300 hover:text-white hover:bg-white/[0.08] disabled:opacity-30 cursor-pointer disabled:cursor-not-allowed"
          >
            <ChevronLeft size={14} />
          </button>
          <span className="tabular px-1 text-[#C9C4BB]">
            Slide {idx + 1} of {slides.length}
          </span>
          <button
            disabled={idx === slides.length - 1}
            onClick={() => setIdx((i) => Math.min(slides.length - 1, i + 1))}
            className="rounded-md border border-white/10 bg-white/[0.03] p-1 text-zinc-300 hover:text-white hover:bg-white/[0.08] disabled:opacity-30 cursor-pointer disabled:cursor-not-allowed"
          >
            <ChevronRight size={14} />
          </button>
        </div>

        {/* Thumbnail Selector Dots */}
        <div className="flex items-center gap-1">
          {slides.map((_, i) => (
            <button
              key={i}
              onClick={() => setIdx(i)}
              className={`h-1.5 rounded-full transition-[width,height,background-color] cursor-pointer ${
                i === idx ? 'w-4 bg-primary' : 'w-1.5 bg-white/20 hover:bg-white/40'
              }`}
              title={`Slide ${i + 1}`}
              aria-label={`Go to slide ${i + 1}`}
              aria-current={i === idx ? 'true' : undefined}
            />
          ))}
        </div>

        {/* Speaker Notes Toggle */}
        <button
          onClick={() => setShowNotes(!showNotes)}
          className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
            showNotes
              ? 'bg-primary/20 text-primary border border-primary/30'
              : 'text-zinc-400 hover:text-white hover:bg-white/[0.05]'
          }`}
        >
          <FileText size={12} />
          <span>Speaker notes</span>
        </button>
      </div>

      {/* Speaker Notes Drawer */}
      {showNotes && (
        <div className="mt-3 rounded-xl border border-white/[0.08] bg-white/[0.02] p-3.5 text-xs text-zinc-300 leading-relaxed font-sans">
          <div className="mb-1 text-xs font-medium text-[#9A9BA1]">Notes for slide {idx + 1}</div>
          {currentSlide?.speaker_notes ? (
            <p className="whitespace-pre-wrap">{currentSlide.speaker_notes}</p>
          ) : (
            <p className="text-zinc-500 italic">This slide has no speaker notes yet.</p>
          )}
        </div>
      )}

      {/* Quick AI Micro-Action Chips (live deck only: they edit the current version) */}
      <div
        className={`mt-3.5 pt-3 border-t border-white/[0.08] items-center gap-2 overflow-x-auto pb-1 text-xs scrollbar-none ${
          viewingOld ? 'hidden' : 'flex'
        }`}
      >
        <span className="shrink-0 text-xs text-[#9A9BA1]">Slide {idx + 1}</span>

        {(currentSlide?.content?.spec?.blocks?.some((b) => b.type === 'sources') ? [] : SLIDE_ACTIONS).map((a) => (
          <button
            key={a.id}
            type="button"
            disabled={Boolean(acting)}
            onClick={() => runAction(a)}
            className="liquid-glass-pill flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-3 py-1 disabled:cursor-wait disabled:opacity-50"
          >
            {acting === a.id && <Loader2 size={12} className="animate-spin" />}
            <span>{a.label}</span>
          </button>
        ))}

        <button
          onClick={() =>
            onQuickPrompt?.(`Write engaging speaker notes and talking cues for slide ${idx + 1} ("${currentSlide?.title}").`)
          }
          className="liquid-glass-pill shrink-0 cursor-pointer rounded-full px-3 py-1"
        >
          <span>Write notes</span>
        </button>
      </div>

      {/* AI-Generated Content Disclaimer */}
      <div className="mt-3 flex items-center justify-between gap-4 border-t border-white/[0.06] pt-2.5 text-xs text-[#9A9BA1]">
        <span>Written by AI. Check facts, figures and dates before you share it.</span>
        <a href="/terms" target="_blank" rel="noreferrer" className="hover:text-[#F4E6D3] underline underline-offset-2 transition-colors">
          Terms
        </a>
      </div>

      {/* Export Customizer Modal */}
      <ExportModal
        isOpen={exportModalOpen}
        onClose={() => setExportModalOpen(false)}
        presentation={data}
      />
    </motion.div>
  )
}
