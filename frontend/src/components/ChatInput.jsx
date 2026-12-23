import { useEffect, useRef, useState } from 'react'
import { Check } from 'lucide-react'
import { DESIGN_SYSTEMS } from '../services/designSystems'
import DropdownPopover from './DropdownPopover'
import Tooltip from '../motion/Tooltip'
import { useTypewriterPlaceholder } from '../hooks/useTypewriterPlaceholder'

const ACCEPT = '.pdf,.docx,.pptx,.txt,.png,.jpg,.jpeg,.webp,.gif'

export default function ChatInput({
  onSend,
  onStop,
  busy = false,
  onFiles,
  disabled,
  onOpenTemplates,
  selectedTheme,
  onSelectTheme,
  inConversation = false,
  draft = null,
}) {
  const [text, setText] = useState('')
  const [isFocused, setIsFocused] = useState(false)
  const [deepResearch, setDeepResearch] = useState(true)
  const [density, setDensity] = useState('detailed') // 'detailed' | 'balanced' | 'concise'
  const [showStyleMenu, setShowStyleMenu] = useState(false)
  const [showDensityMenu, setShowDensityMenu] = useState(false)
  const [currentStyle, setCurrentStyle] = useState(selectedTheme || 'linear_dark')

  useEffect(() => {
    if (selectedTheme) setCurrentStyle(selectedTheme)
  }, [selectedTheme])
  const fileRef = useRef(null)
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

  const submit = () => {
    if (!text.trim() || disabled) return
    handleInteraction()
    const options = {
      style: currentStyle,
      deepResearch,
      density,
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

  const currentThemeObj =
    DESIGN_SYSTEMS.find((d) => d.id === currentStyle) || DESIGN_SYSTEMS[0]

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

      <div className="prompt-shell">
        <div className={inConversation ? 'px-3 pt-3 pb-2' : 'px-4 pt-4 pb-2.5'}>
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
            placeholder={
              inConversation ? 'Ask for changes or new slides' : text ? '' : typewriterPlaceholder
            }
            className="block w-full resize-none border-0 bg-transparent p-0 px-1 text-[15px] leading-relaxed text-[#F4E6D3] placeholder:text-[#F4E6D3]/55 focus:outline-none focus:ring-0 sm:text-base"
          />

          <div className="mt-2 flex items-end justify-between gap-2">
            <div className="flex min-w-0 flex-wrap items-center gap-0.5">
              <Tooltip label="Attach a document or image">
                <button
                  type="button"
                  aria-label="Attach a document or image"
                  onClick={() => fileRef.current?.click()}
                  className="composer-ctl"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">attach_file</span>
                  <span className="hidden sm:inline">Attach</span>
                </button>
              </Tooltip>

              <Tooltip label={deepResearch ? 'Web research is on' : 'Web research is off'}>
                <button
                  type="button"
                  aria-pressed={deepResearch}
                  onClick={() => setDeepResearch(!deepResearch)}
                  className="composer-ctl"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">travel_explore</span>
                  <span>Research</span>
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
                <span className="material-symbols-outlined text-[16px]" aria-hidden="true">expand_more</span>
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
                <span className="material-symbols-outlined text-[16px]" aria-hidden="true">expand_more</span>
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
              <button
                type="button"
                onClick={submit}
                disabled={disabled || !text.trim()}
                aria-label="Send"
                className="liquid-glass-btn-primary flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full"
              >
                {disabled && text.trim() ? (
                  <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-[#14100A] border-t-transparent" />
                ) : (
                  <span className="material-symbols-outlined text-[20px] text-[#14100A]" aria-hidden="true">arrow_upward</span>
                )}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
