import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { Check, Loader2, Upload, X } from 'lucide-react'
import Glyph from './Glyph'
import AttachmentList from './AttachmentList'
import { duration, ease, spring } from '../motion/tokens'
import { DESIGN_SYSTEMS } from '../services/designSystems'
import DropdownPopover from './DropdownPopover'
import { api } from '../services/api'
import { useApp } from '../context/AppContext'
import Tooltip from '../motion/Tooltip'
import { ACCEPT, isAccepted } from '../hooks/useAttachments'
import { useTypewriterPlaceholder } from '../hooks/useTypewriterPlaceholder'

export default function ChatInput({
  onSend,
  onStop,
  busy = false,
  onFiles,
  attachments = [],
  onRemoveAttachment,
  disabled,
  onOpenTemplates,
  selectedTheme,
  onSelectTheme,
  inConversation = false,
  draft = null,
  research,
  onResearchChange,
}) {
  const [text, setText] = useState('')
  const [isFocused, setIsFocused] = useState(false)
  const [localResearch, setLocalResearch] = useState(true)
  const deepResearch = research ?? localResearch
  const setDeepResearch = onResearchChange ?? setLocalResearch
  const [reviewOutline, setReviewOutlineState] = useState(() => localStorage.getItem('sm_review_outline') === '1')
  const setReviewOutline = (on) => {
    setReviewOutlineState(on)
    localStorage.setItem('sm_review_outline', on ? '1' : '0')
  }
  // 'detailed' | 'balanced' | 'concise'. Style and density are remembered: the composer is a new one in every chat
  const [density, setDensityState] = useState(() => localStorage.getItem('sm_density') || 'detailed')
  const setDensity = (id) => {
    setDensityState(id)
    localStorage.setItem('sm_density', id)
  }
  const [showStyleMenu, setShowStyleMenu] = useState(false)
  const [showDensityMenu, setShowDensityMenu] = useState(false)
  const [currentStyle, setCurrentStyleState] = useState(() => selectedTheme || localStorage.getItem('sm_deck_style') || 'linear_dark')
  const setCurrentStyle = (id) => {
    setCurrentStyleState(id)
    localStorage.setItem('sm_deck_style', id)
  }

  useEffect(() => {
    if (selectedTheme) setCurrentStyleState(selectedTheme)
  }, [selectedTheme])
  const fileRef = useRef(null)
  const { user, toast, openAuthModal } = useApp()
  const templateRef = useRef(null)
  const [templates, setTemplates] = useState([])
  const [uploading, setUploading] = useState(false)
  useEffect(() => {
    if (!user) {
      setTemplates([])
      return
    }
    let alive = true
    api
      .myTemplates()
      .then((list) => {
        if (!alive) return
        setTemplates(list)
        // a remembered template that was removed, or belongs to another account
        setCurrentStyleState((id) => (id.startsWith('brand:') && !list.some((t) => t.id === id) ? 'linear_dark' : id))
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [user?.id])

  const addTemplate = async (file) => {
    if (!file) return
    setUploading(true)
    try {
      const t = await api.uploadTemplate(file)
      setTemplates((list) => [t, ...list])
      setCurrentStyle(t.id)
      const swapped = ['title', 'body'].map((k) => t.fonts?.[k]).find((f) => f && f.wanted !== f.used)
      toast(
        `New decks will use "${t.name}"${t.has_logo ? ' with its logo' : ''}.${swapped ? ` ${swapped.wanted} is not available, so ${swapped.used} is used instead.` : ''}`,
        'success'
      )
    } catch (e) {
      toast(e.message, 'error')
    } finally {
      setUploading(false)
    }
  }
  const removeTemplate = async (id) => {
    try {
      await api.deleteTemplate(id)
      setTemplates((list) => list.filter((t) => t.id !== id))
      if (currentStyle === id) setCurrentStyle('linear_dark')
    } catch (e) {
      toast(e.message, 'error')
    }
  }
  const [dropping, setDropping] = useState(false)
  const dragDepth = useRef(0)

  // Files dropped on the composer go through the same handler as the Attach button
  const acceptsDrop = (e) => Boolean(onFiles) && [...(e.dataTransfer?.types || [])].includes('Files')
  const dropHandlers = {
    onDragEnter: (e) => {
      if (!acceptsDrop(e)) return
      e.preventDefault()
      dragDepth.current += 1
      setDropping(true)
    },
    onDragOver: (e) => {
      if (acceptsDrop(e)) e.preventDefault()
    },
    onDragLeave: (e) => {
      if (!acceptsDrop(e)) return
      dragDepth.current = Math.max(0, dragDepth.current - 1)
      if (dragDepth.current === 0) setDropping(false)
    },
    onDrop: (e) => {
      if (!acceptsDrop(e)) return
      e.preventDefault()
      dragDepth.current = 0
      setDropping(false)
      onFiles([...e.dataTransfer.files])
    },
  }
  const areaRef = useRef(null)
  const styleTriggerRef = useRef(null)
  const densityTriggerRef = useRef(null)

  const { placeholder: typewriterPlaceholder, handleInteraction } = useTypewriterPlaceholder({
    defaultPlaceholder: 'Describe the presentation you need',
  })

  useEffect(() => {
    const el = areaRef.current
    if (el) {
      el.style.height = 'auto'
      el.style.height = Math.min(el.scrollHeight, inConversation ? 90 : 120) + 'px'
    }
  }, [text, inConversation])

  // A message's "edit" button hands its text over as { text, nonce }: load it and put the cursor at the end
  useEffect(() => {
    if (!draft?.text) return
    setText(draft.text)
    requestAnimationFrame(() => {
      const el = areaRef.current
      if (el) {
        el.focus()
        el.setSelectionRange(draft.text.length, draft.text.length)
      }
    })
  }, [draft?.nonce])

  const filesPending = attachments.some((a) => a.status === 'uploading')
  const canSend = Boolean(text.trim()) && !filesPending

  // A copied screenshot or file is attached; copied text is pasted as usual
  const handlePaste = (e) => {
    const files = [...(e.clipboardData?.files || [])].filter(isAccepted)
    if (!onFiles || !files.length || e.clipboardData.getData('text/plain')) return
    e.preventDefault()
    onFiles(files)
  }

  const submit = () => {
    if (!canSend || disabled) return
    handleInteraction()
    const options = {
      style: currentStyle,
      deepResearch,
      density,
      reviewOutline,
      attachments: attachments.filter((a) => a.status === 'ready').map(({ id, kind, name, size, url }) => ({ id, kind, name, size, url })),
    }
    onSend(text.trim(), options)
    setText('')
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      if (e.metaKey || e.ctrlKey) {
        e.preventDefault()
        submit()
      } else if (!e.shiftKey) {
        e.preventDefault()
        submit()
      }
    }
  }

  const ownTemplate = templates.find((t) => t.id === currentStyle)
  const currentThemeObj = ownTemplate
    ? { name: ownTemplate.name, accent: `#${ownTemplate.tokens.accent}` }
    : DESIGN_SYSTEMS.find((d) => d.id === currentStyle) || DESIGN_SYSTEMS[0]

  const optionRow = (selected) =>
    `flex w-full cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-left transition-colors ${
      selected ? 'bg-white/[0.07] text-[#F4E6D3]' : 'text-[#C9C4BB] hover:bg-white/[0.05] hover:text-[#F4E6D3]'
    }`

  return (
    <div className="w-full">
      <input
        ref={fileRef}
        type="file"
        accept={ACCEPT}
        multiple
        hidden
        onChange={(e) => {
          onFiles?.([...e.target.files])
          e.target.value = ''
        }}
      />

      <input
        ref={templateRef}
        type="file"
        accept=".pptx,.potx"
        hidden
        onChange={(e) => {
          addTemplate(e.target.files[0])
          e.target.value = ''
        }}
      />

      <div className="prompt-shell relative" data-dropping={dropping || undefined} {...dropHandlers}>
        <AnimatePresence>
          {dropping && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: duration.fast }}
              className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center rounded-[inherit] border border-dashed border-[#F28C28]/70 bg-[#15171B]/90 text-sm font-medium text-[#F4E6D3]"
            >
              Drop files to attach them
            </motion.div>
          )}
        </AnimatePresence>
        <div className={inConversation ? 'px-3 pt-3 pb-2' : 'px-4 pt-4 pb-2.5'}>
          <AttachmentList items={attachments} onRemove={onRemoveAttachment} className="mb-2.5" />
          <textarea
            ref={areaRef}
            rows={inConversation ? 1 : 2}
            value={text}
            aria-label={inConversation ? 'Reply' : 'Describe your presentation'}
            onFocus={() => {
              setIsFocused(true)
              handleInteraction()
            }}
            onClick={handleInteraction}
            onBlur={() => setIsFocused(false)}
            onChange={(e) => {
              handleInteraction()
              setText(e.target.value)
            }}
            onKeyDown={handleKeyDown}
            onPaste={handlePaste}
            placeholder={
              inConversation ? 'Ask for changes or new slides' : text ? '' : typewriterPlaceholder
            }
            className="block w-full resize-none border-0 bg-transparent p-0 px-1 text-[15px] leading-relaxed text-[#F4E6D3] placeholder:text-[#F4E6D3]/55 focus:outline-none focus:ring-0 sm:text-base"
          />

          <div className="mt-2 flex items-end justify-between gap-2">
            <div className="flex min-w-0 flex-wrap items-center gap-0.5">
              <Tooltip label="Attach a document or image. Nothing confidential, please: a free AI service reads it.">
                <button
                  type="button"
                  aria-label="Attach a document or image"
                  onClick={() => fileRef.current?.click()}
                  className="composer-ctl"
                >
                  <Glyph name="attach" className="text-[18px]" />
                  <span className="hidden sm:inline">Attach</span>
                </button>
              </Tooltip>

              <Tooltip label={deepResearch ? 'Web research is on' : 'Web research is off'}>
                <button
                  type="button"
                  aria-pressed={deepResearch}
                  onClick={() => setDeepResearch(!deepResearch)}
                  aria-label="Web research"
                  className="composer-ctl"
                >
                  <motion.span
                    className="inline-flex text-[18px]"
                    aria-hidden="true"
                    initial={false}
                    animate={{ rotate: deepResearch ? 360 : 0 }}
                    transition={spring.smooth}
                  >
                    <Glyph name="web" />
                  </motion.span>
                  <AnimatePresence initial={false}>
                    {deepResearch && (
                      <motion.span
                        initial={{ width: 0, opacity: 0 }}
                        animate={{ width: 'auto', opacity: 1 }}
                        exit={{ width: 0, opacity: 0 }}
                        transition={{ duration: duration.base, ease }}
                        className="overflow-hidden whitespace-nowrap"
                      >
                        Research
                      </motion.span>
                    )}
                  </AnimatePresence>
                </button>
              </Tooltip>

              <Tooltip label={reviewOutline ? 'You will check the outline before slides are made' : 'Check the outline before slides are made'}>
                <button
                  type="button"
                  aria-pressed={reviewOutline}
                  aria-label="Check the outline first"
                  onClick={() => setReviewOutline(!reviewOutline)}
                  className="composer-ctl"
                >
                  <Glyph name="outline" className="text-[18px]" />
                  <span className={reviewOutline ? '' : 'hidden'}>Outline</span>
                </button>
              </Tooltip>

              <button
                ref={styleTriggerRef}
                type="button"
                aria-haspopup="listbox"
                aria-expanded={showStyleMenu}
                onClick={() => {
                  setShowStyleMenu(!showStyleMenu)
                  setShowDensityMenu(false)
                }}
                className="composer-ctl min-w-0"
                title="Deck style"
              >
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full ring-1 ring-white/20"
                  style={{ backgroundColor: currentThemeObj.accent }}
                />
                <span className="max-w-[110px] truncate sm:max-w-[180px]">{currentThemeObj.name}</span>
                <Glyph name="expand" className="text-[16px]" />
              </button>
              <DropdownPopover
                triggerRef={styleTriggerRef}
                isOpen={showStyleMenu}
                onClose={() => setShowStyleMenu(false)}
                widthClass="w-80 sm:w-96"
              >
                {({ maxHeight }) => (
                  <>
                    <div className="px-3 pt-2 pb-1.5 text-xs font-medium text-[#9A9BA1]">Deck style</div>
                    <div
                      role="listbox"
                      aria-label="Deck style"
                      style={{ maxHeight: Math.max(160, maxHeight - 36) }}
                      className="space-y-0.5 overflow-y-auto pr-1"
                    >
                      {templates.map((t) => (
                        <div key={t.id} className="flex items-center gap-1">
                          <button
                            type="button"
                            role="option"
                            aria-selected={currentStyle === t.id}
                            onClick={() => {
                              setCurrentStyle(t.id)
                              setShowStyleMenu(false)
                            }}
                            className={`${optionRow(currentStyle === t.id)} min-w-0 flex-1`}
                          >
                            <span className="flex min-w-0 items-center gap-3">
                              <span className="h-3 w-3 shrink-0 rounded-full ring-1 ring-white/20" style={{ backgroundColor: `#${t.tokens.accent}` }} />
                              <span className="min-w-0">
                                <span className="block truncate text-sm font-medium text-[#F4E6D3]">{t.name}</span>
                                <span className="mt-0.5 block truncate text-xs text-[#9A9BA1]">Your template{t.has_logo ? ', with logo' : ''}</span>
                              </span>
                            </span>
                            {currentStyle === t.id && <Check size={15} className="ml-2 shrink-0 text-[#F28C28]" />}
                          </button>
                          <button
                            type="button"
                            aria-label={`Remove template ${t.name}`}
                            onClick={() => removeTemplate(t.id)}
                            className="flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-lg text-[#9A9BA1] transition-colors hover:bg-white/[0.07] hover:text-[#F4E6D3]"
                          >
                            <X size={15} />
                          </button>
                        </div>
                      ))}
                      <button
                        type="button"
                        disabled={uploading}
                        onClick={() => (user ? templateRef.current?.click() : openAuthModal({ message: 'Sign in to use your own template.' }))}
                        className={optionRow(false)}
                      >
                        <span className="flex min-w-0 items-center gap-3">
                          {uploading ? <Loader2 size={14} className="shrink-0 animate-spin" /> : <Upload size={14} className="shrink-0" />}
                          <span className="min-w-0">
                            <span className="block text-sm font-medium text-[#F4E6D3]">Use my PowerPoint template</span>
                            <span className="mt-0.5 block truncate text-xs text-[#9A9BA1]">Takes its colours, fonts and logo (.pptx)</span>
                          </span>
                        </span>
                      </button>
                      {DESIGN_SYSTEMS.map((ds) => {
                        const isSelected = currentStyle === ds.id
                        return (
                          <button
                            key={ds.id}
                            type="button"
                            role="option"
                            aria-selected={isSelected}
                            onClick={() => {
                              setCurrentStyle(ds.id)
                              if (onSelectTheme) onSelectTheme(ds.id)
                              setShowStyleMenu(false)
                            }}
                            className={optionRow(isSelected)}
                          >
                            <span className="flex min-w-0 items-center gap-3">
                              <span
                                className="h-3 w-3 shrink-0 rounded-full ring-1 ring-white/20"
                                style={{ backgroundColor: ds.accent }}
                              />
                              <span className="min-w-0">
                                <span className="block truncate text-sm font-medium text-[#F4E6D3]">{ds.name}</span>
                                <span className="mt-0.5 block truncate text-xs text-[#9A9BA1]">{ds.tagline}</span>
                              </span>
                            </span>
                            {isSelected && <Check size={15} className="ml-2 shrink-0 text-[#F28C28]" />}
                          </button>
                        )
                      })}
                    </div>
                  </>
                )}
              </DropdownPopover>

              <button
                ref={densityTriggerRef}
                type="button"
                aria-haspopup="listbox"
                aria-expanded={showDensityMenu}
                onClick={() => {
                  setShowDensityMenu(!showDensityMenu)
                  setShowStyleMenu(false)
                }}
                className="composer-ctl"
                title="How much text goes on each slide"
              >
                <span className="capitalize">{density}</span>
                <Glyph name="expand" className="text-[16px]" />
              </button>
              <DropdownPopover
                triggerRef={densityTriggerRef}
                isOpen={showDensityMenu}
                onClose={() => setShowDensityMenu(false)}
                widthClass="w-72 sm:w-80"
              >
                {({ maxHeight }) => (
                  <>
                    <div className="px-3 pt-2 pb-1.5 text-xs font-medium text-[#9A9BA1]">Text per slide</div>
                    <div
                      role="listbox"
                      aria-label="Text per slide"
                      style={{ maxHeight: Math.max(140, maxHeight - 36) }}
                      className="space-y-0.5 overflow-y-auto"
                    >
                      {[
                        { id: 'detailed', label: 'Detailed', hint: 'Full context and sources on each slide' },
                        { id: 'balanced', label: 'Balanced', hint: 'Headlines with short supporting points' },
                        { id: 'concise', label: 'Concise', hint: 'Key numbers and very little text' },
                      ].map((dm) => {
                        const isSelected = density === dm.id
                        return (
                          <button
                            key={dm.id}
                            type="button"
                            role="option"
                            aria-selected={isSelected}
                            onClick={() => {
                              setDensity(dm.id)
                              setShowDensityMenu(false)
                            }}
                            className={optionRow(isSelected)}
                          >
                            <span className="min-w-0">
                              <span className="block text-sm font-medium text-[#F4E6D3]">{dm.label}</span>
                              <span className="mt-0.5 block truncate text-xs text-[#9A9BA1]">{dm.hint}</span>
                            </span>
                            {isSelected && <Check size={15} className="ml-2 shrink-0 text-[#F28C28]" />}
                          </button>
                        )
                      })}
                    </div>
                  </>
                )}
              </DropdownPopover>
            </div>

            {busy ? (
              <button
                type="button"
                onClick={onStop}
                title="Stop generating"
                aria-label="Stop generating"
                className="flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full border border-white/[0.16] bg-white/[0.08] transition-colors hover:bg-white/[0.14] active:scale-95"
              >
                <span className="h-2.5 w-2.5 rounded-[2px] bg-[#F4E6D3]" />
              </button>
            ) : (
              <motion.button
                type="button"
                onClick={submit}
                disabled={disabled || !canSend}
                aria-label="Send"
                title={filesPending ? 'Waiting for your files to finish uploading' : undefined}
                initial={false}
                animate={{ scale: canSend ? 1 : 0.92 }}
                whileTap={canSend ? { scale: 0.9 } : undefined}
                transition={spring.snappy}
                className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full transition-colors ${
                  canSend
                    ? 'liquid-glass-btn-primary cursor-pointer'
                    : 'cursor-default border border-white/[0.1] bg-white/[0.05] text-[#9A9BA1]'
                }`}
              >
                {disabled && canSend ? (
                  <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-[#14100A] border-t-transparent" />
                ) : (
                  <Glyph name="arrow-up" className={`text-[20px] ${canSend ? 'text-[#14100A]' : ''}`} />
                )}
              </motion.button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
