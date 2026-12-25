import Glyph from '../components/Glyph'
import LandingHero from '../components/landing/LandingHero'
import TemplateShowcase from '../components/landing/TemplateShowcase'
import HowItWorks from '../components/landing/HowItWorks'
import ScrollFilm from '../components/landing/ScrollFilm'
import ParticleScene, { canPlayScene } from '../components/landing/scene/ParticleScene'
import SiteFooter from '../components/landing/SiteFooter'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { duration, ease, spring } from '../motion/tokens'
import ReactMarkdown from 'react-markdown'
import ChatInput from '../components/ChatInput'
import AttachmentList from '../components/AttachmentList'
import { useAttachments } from '../hooks/useAttachments'
import ChatDeckPreview from '../components/ChatDeckPreview'
import JobProgress from '../components/JobProgress'
import OutlineReview from '../components/OutlineReview'
import ChatSidebar from '../components/ChatSidebar'
import PresenterModal from '../components/PresenterModal'
import ErrorBoundary from '../components/ErrorBoundary'
import { api } from '../services/api'
import { useApp } from '../context/AppContext'
import { particleField } from '../motion/particleField'

/* Small actions that appear when a message is hovered (always visible on touch screens, which cannot hover). */
function MessageActions({ text, onEdit, align = 'start' }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text || '')
    } catch {
      // older browsers / non-secure pages: fall back to a hidden textarea
      const ta = document.createElement('textarea')
      ta.value = text || ''
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      try {
        document.execCommand('copy')
      } catch {}
      document.body.removeChild(ta)
    }
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  const btn =
    'flex h-7 w-7 items-center justify-center rounded-lg text-[#888A90] hover:text-[#F4E6D3] hover:bg-white/[0.08] transition-colors cursor-pointer focus-visible:outline focus-visible:outline-1 focus-visible:outline-[#F28C28]'
  return (
    <div
      className={`mt-1 flex items-center gap-0.5 px-1 transition-opacity duration-150 opacity-100 md:opacity-0 md:group-hover/msg:opacity-100 md:focus-within:opacity-100 ${
        align === 'end' ? 'justify-end' : 'justify-start'
      }`}
    >
      <button type="button" onClick={copy} className={btn} title={copied ? 'Copied' : 'Copy'} aria-label="Copy message">
        <Glyph name={copied ? 'check' : 'copy'} className={`text-[15px] ${copied ? 'text-emerald-400' : ''}`} />
      </button>
      {onEdit && (
        <button type="button" onClick={onEdit} className={btn} title="Edit and resend" aria-label="Edit message">
          <Glyph name="edit" className="text-[15px]" />
        </button>
      )}
    </div>
  )
}

const AssistantLabel = () => (
  <div className="mb-1.5 flex items-center gap-2 text-[13px] font-medium text-[#9A9BA1]">
    <span className="h-1.5 w-1.5 rounded-full bg-[#F28C28]" aria-hidden="true" />
    SlideMind
  </div>
)

// Files attached on the start page, handed over with the first prompt
const readInitialAttachments = () => {
  try {
    return JSON.parse(sessionStorage.getItem('initialAttachments')) || []
  } catch {
    return []
  }
}

export default function Chat({
  conversationId,
  onConversationChange,
  onMenu,
  refreshHistory,
  presentation,
  onClearPresentation,
  onOpenPresentations,
  onOpenTemplates,
}) {
  const {
    user,
    authReady,
    toast,
    activeJobId,
    setActiveJobId,
    activePresentationId,
    setActivePresentationId,
    notifyPresentationsUpdated,
    setCommandPaletteOpen,
    openAuthModal,
  } = useApp()
  const navigate = useNavigate()
  const files = useAttachments()
  const [draft, setDraft] = useState(null) // { text, nonce }: a message handed back to the composer for editing
  const [openVersions, setOpenVersions] = useState({}) // message id -> its older deck version is expanded
  const [pendingConfirmation, setPendingConfirmation] = useState(() => {
    try {
      return typeof window !== 'undefined' ? sessionStorage.getItem('sm_pending_prompt') : null
    } catch {
      return null
    }
  })

  useEffect(() => {
    if (user) {
      try {
        const stored = sessionStorage.getItem('sm_pending_prompt')
        if (stored && !pendingConfirmation) {
          setPendingConfirmation(stored)
        }
      } catch {}
    }
  }, [user])
  const [messages, setMessages] = useState(() => {
    try {
      const initPrompt = typeof window !== 'undefined' ? sessionStorage.getItem('initialPrompt') : null
      if (initPrompt) {
        const cleanText = initPrompt.replace(/\[Style:[^\]]+\]/gi, '').replace(/\[Deep Research\]/gi, '').trim() || initPrompt
        if (cleanText) {
          return [{ id: 'optimistic-initial-prompt', role: 'user', content: cleanText, attachments: readInitialAttachments() }]
        }
      }
    } catch {}
    return []
  })
  const [busy, setBusy] = useState(() => {
    try {
      return typeof window !== 'undefined' && Boolean(sessionStorage.getItem('initialPrompt'))
    } catch {
      return false
    }
  })
  const [loadingConversation, setLoadingConversation] = useState(false)
  const [conversationError, setConversationError] = useState(null)
  // one research setting for the composer, the style cards and Retry
  const [research, setResearch] = useState(true)
  const [dragging, setDragging] = useState(false)
  const [citation, setCitation] = useState(null)
  const [presenterDeck, setPresenterDeck] = useState(null)
  const [sidebarOpen, setSidebarOpen] = useState(() => {
    try {
      if (typeof window !== 'undefined' && window.innerWidth < 1024) {
        return false
      }
      const saved = localStorage.getItem('sm_chat_sidebar_open')
      return saved === null ? true : saved === 'true'
    } catch {
      return false
    }
  })
  const endRef = useRef(null)
  const prevMsgCountRef = useRef(0)
  const seenMessagesRef = useRef(new Set())
  const prevConvIdRef = useRef(conversationId)
  const skipLoadFor = useRef(null)
  const isSendingRef = useRef(false)
  const abortControllerRef = useRef(null)

  const handleStopGeneration = () => {
    const jobToCancel = activeJobId
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
      abortControllerRef.current = null
    }
    if (jobToCancel) {
      api.cancelJob(jobToCancel).catch(() => {})
      setActiveJobId?.(null)
    }
    setBusy(false)
    isSendingRef.current = false
    setMessages((m) => [
      ...m,
      {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: 'Generation stopped.',
      },
    ])
    toast('Generation stopped.', 'info')
  }

  const scrollToBottom = (smooth = true) => {
    requestAnimationFrame(() => {
      if (endRef.current) {
        endRef.current.scrollIntoView({
          behavior: smooth ? 'smooth' : 'auto',
          block: 'end',
        })
      }
    })
  }

  const toggleSidebar = () => {
    setSidebarOpen((prev) => {
      const next = !prev
      try {
        localStorage.setItem('sm_chat_sidebar_open', String(next))
      } catch {}
      return next
    })
  }

  useEffect(() => {
    if (presentation?.id) {
      setActivePresentationId?.(presentation.id)
    }
  }, [presentation?.id, setActivePresentationId])

  // A chat URL (/chat/<id>) must never fall back to the landing hero: that stacked the hero composer on the docked one.
  const authPending = Boolean(conversationId) && !authReady
  const signedOutOnConversation = Boolean(conversationId) && authReady && !user && messages.length === 0

  // Background particles: gather into a slide outline while a deck is generated, stay quiet behind a conversation
  const inConversation = messages.length > 0 || Boolean(conversationId)
  const filmRef = useRef(null)
  const [scene, setScene] = useState(canPlayScene) // false without WebGL or with reduced motion
  useEffect(() => {
    particleField.setMode(activeJobId ? 'assemble' : inConversation || scene ? 'quiet' : 'ambient')
  }, [activeJobId, inConversation, scene])

  // The sidebar only pushes the page aside on large screens; below that it floats over it
  const [sidebarInset, setSidebarInset] = useState(0)
  useEffect(() => {
    const large = window.matchMedia('(min-width: 1024px)')
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16
    const update = () => setSidebarInset(sidebarOpen && large.matches ? 19 * rem : 0) // --sidebar-w + --sidebar-inset
    update()
    large.addEventListener('change', update)
    return () => large.removeEventListener('change', update)
  }, [sidebarOpen])

  // bring the progress card into view when a job starts
  useEffect(() => {
    if (!activeJobId) return
    const t = setTimeout(() => scrollToBottom(true), 200)
    return () => clearTimeout(t)
  }, [activeJobId])

  const unseen = messages.filter((m) => m.id && !seenMessagesRef.current.has(m.id))
  const animateArrivals = unseen.length > 0 && unseen.length <= 2
  useEffect(() => {
    messages.forEach((m) => m.id && seenMessagesRef.current.add(m.id))
  }, [messages])

  const handleNewChat = () => {
    onClearPresentation?.()
    setActivePresentationId?.(null)
    onConversationChange(null)
    setMessages([])
    files.clear()
    setLoadingConversation(false)
    setConversationError(null)
    prevMsgCountRef.current = 0
    navigate('/chat')
  }

  useEffect(() => {
    prevConvIdRef.current = conversationId

    if (!conversationId || !user) {
      // If we are actively sending, busy, or have active in-memory messages, DO NOT wipe them!
      if (isSendingRef.current || busy || messages.length > 0) {
        setLoadingConversation(false)
        setConversationError(null)
        return
      }
      setMessages([])
      setLoadingConversation(false)
      setConversationError(null)
      prevMsgCountRef.current = 0
      return
    }

    if (skipLoadFor.current === conversationId) {
      skipLoadFor.current = null
      setLoadingConversation(false)
      setConversationError(null)
      return
    }

    let isCurrent = true
    if (messages.length === 0) {
      setLoadingConversation(true)
    }
    setConversationError(null)

    api
      .getConversation(conversationId)
      .then((c) => {
        if (!isCurrent) return
        let msgs = c?.messages || []
        if (c?.active_job && c.active_job.status !== 'done' && c.active_job.status !== 'failed' && c.active_job.status !== 'cancelled') {
          setActiveJobId?.(c.active_job.job_id)
          const activeJob = c.active_job
          const hasJobMsg = msgs.some((m) => m.job_id === activeJob.job_id && !m.outline_review)
          if (!hasJobMsg) {
            msgs = [
              ...msgs,
              {
                id: `job-${activeJob.job_id}`,
                role: 'assistant',
                content:
                  activeJob.kind === 'edit_presentation'
                    ? 'Updating the presentation…'
                    : 'Creating your presentation…',
                job_id: activeJob.job_id,
                kind: activeJob.kind,
                generating: true,
              },
            ]
          } else {
            msgs = msgs.map((m) =>
              m.job_id === activeJob.job_id && !m.outline_review
                ? { ...m, generating: true, kind: activeJob.kind || m.kind }
                : m
            )
          }
        } else if ((!c?.active_job || c.active_job.status === 'done' || c.active_job.status === 'failed' || c.active_job.status === 'cancelled') && activeJobId) {
          setActiveJobId?.(null)
        }
        setMessages((prev) => {
          if (msgs.length === 0 && prev.length > 0) return prev
          return msgs
        })
        if (c?.active_presentation_id) {
          setActivePresentationId?.(c.active_presentation_id)
        }
        prevMsgCountRef.current = msgs.length
        setLoadingConversation(false)
        setConversationError(null)
        setTimeout(() => scrollToBottom(false), 50)
      })
      .catch((e) => {
        if (!isCurrent) return
        console.error('Failed to load conversation:', e)
        setLoadingConversation(false)
        if (e.status === 401 || e.code === 'unauthorized') {
          setConversationError('Please sign in to view this conversation.')
        } else {
          setConversationError(e.message || 'Failed to load conversation')
          toast(e.message || 'Could not load conversation', 'error')
        }
      })

    return () => {
      isCurrent = false
    }
  }, [conversationId, user])

  useEffect(() => {
    if (messages.length > 0 && messages.length !== prevMsgCountRef.current) {
      prevMsgCountRef.current = messages.length
      scrollToBottom(true)
    }
  }, [messages.length])

  useEffect(() => {
    const initPrompt = sessionStorage.getItem('initialPrompt')
    if (initPrompt) {
      sessionStorage.removeItem('initialPrompt')
      const initStyle = sessionStorage.getItem('initialStyle')
      const initDeepResearch = sessionStorage.getItem('initialDeepResearch') === '1'
      sessionStorage.removeItem('initialStyle')
      const initDensity = sessionStorage.getItem('initialDensity') || undefined
      sessionStorage.removeItem('initialDeepResearch')
      setResearch(initDeepResearch)
      sessionStorage.removeItem('initialDensity')
      const initOutline = sessionStorage.getItem('initialOutline') === '1'
      sessionStorage.removeItem('initialOutline')
      const initAttachments = readInitialAttachments()
      sessionStorage.removeItem('initialAttachments')
      send(initPrompt, { style: initStyle, deepResearch: initDeepResearch, density: initDensity, reviewOutline: initOutline, attachments: initAttachments }, true)
    }
  }, [])

  const handleJobDone = async (result) => {
    setActiveJobId?.(null)
    notifyPresentationsUpdated?.()
    refreshHistory?.()
    const targetPid = result?.presentation_id
    if (targetPid) {
      setActivePresentationId?.(targetPid)
    }
    const currentConvId = conversationId || sessionStorage.getItem('sm_active_chat')
    if (currentConvId) {
      try {
        const c = await api.getConversation(currentConvId)
        if (c?.messages && c.messages.length > 0) {
          setMessages(c.messages)
          setTimeout(() => scrollToBottom(true), 100)
          return
        }
      } catch (err) {
        console.warn('Could not reload conversation after job completed:', err)
      }
    }
    setMessages((m) =>
      m.map((msg) =>
        msg.job_id
          ? {
              ...msg,
              generating: false,
              presentation_id: targetPid || msg.presentation_id,
              content: result?.summary || msg.content,
            }
          : msg
      )
    )
    setTimeout(() => scrollToBottom(true), 100)
  }

  // The outline is ready: its card replaces the progress card until the user builds or discards it
  const handleOutlineReady = (job) => {
    setActiveJobId?.(null)
    setBusy(false)
    setMessages((prev) =>
      prev.map((msg) =>
        msg.job_id === job.job_id
          ? { ...msg, id: `outline-${job.job_id}`, generating: false, outline_review: true, content: 'Here is the outline. Change anything you like, then build the slides.' }
          : msg
      )
    )
  }

  const handleOutlineBuild = (jobId) => {
    setActiveJobId?.(jobId)
    setMessages((prev) => [
      ...prev,
      { id: `job-${jobId}`, role: 'assistant', content: 'Building the slides from your outline…', job_id: jobId, kind: 'generate_presentation', generating: true },
    ])
  }

  const handleJobCancelled = async (jobData) => {
    setActiveJobId?.(null)
    setBusy(false)
    notifyPresentationsUpdated?.()
    refreshHistory?.()
    const targetPid = jobData?.result?.presentation_id
    if (targetPid) {
      setActivePresentationId?.(targetPid)
    }
    const currentConvId = conversationId || sessionStorage.getItem('sm_active_chat')
    if (currentConvId) {
      try {
        const c = await api.getConversation(currentConvId)
        if (c?.messages && c.messages.length > 0) {
          setMessages(c.messages)
          setTimeout(() => scrollToBottom(true), 100)
          return
        }
      } catch (err) {
        console.warn('Could not reload conversation after job cancelled:', err)
      }
    }
    setMessages((m) =>
      m.map((msg) =>
        msg.job_id
          ? {
              ...msg,
              generating: false,
              presentation_id: targetPid || msg.presentation_id,
              content: jobData?.result?.summary || 'Cancelled by user.',
            }
          : msg
      )
    )
    setTimeout(() => scrollToBottom(true), 100)
  }

  const adopt = (id) => {
    if (id && id !== conversationId) {
      sessionStorage.setItem('sm_active_chat', id)
      localStorage.setItem('sm_active_chat', id)
      skipLoadFor.current = id
      onConversationChange(id)
    }
  }

  const send = async (text, sendOptions = {}, isInitial = false) => {
    let kept = {}
    if (pendingConfirmation && pendingConfirmation === text) {
      // sent again after signing in: with the style and settings it was written with
      try {
        kept = JSON.parse(sessionStorage.getItem('sm_pending_options')) || {}
      } catch {}
    }
    const options = {
      deepResearch: research,
      reviewOutline: localStorage.getItem('sm_review_outline') === '1',
      ...kept,
      ...sendOptions,
    }
    if (isSendingRef.current || (!isInitial && (busy || Boolean(activeJobId))) || !text.trim()) return
    const cleanText = text.replace(/\[Style:[^\]]+\]/gi, '').replace(/\[Deep Research\]/gi, '').trim() || text

    if (!user) {
      setBusy(false)
      isSendingRef.current = false
      setMessages((m) => m.filter((msg) => msg.id !== 'optimistic-initial-prompt'))
      try {
        sessionStorage.setItem('sm_pending_prompt', cleanText)
        sessionStorage.setItem('sm_pending_options', JSON.stringify(options))
      } catch {}
      openAuthModal?.({
        message: 'Sign in to continue chatting with SlideMind AI.',
        pendingMessage: cleanText,
        onSuccess: () => {
          setPendingConfirmation(cleanText)
        },
      })
      return
    }

    if (pendingConfirmation === cleanText) {
      setPendingConfirmation(null)
      try {
        sessionStorage.removeItem('sm_pending_prompt')
        sessionStorage.removeItem('sm_pending_options')
      } catch {}
    }

    isSendingRef.current = true
    setMessages((m) => {
      const hasInit = m.some((msg) => msg.id === 'optimistic-initial-prompt' && msg.content === cleanText)
      if (hasInit) {
        return m.map((msg) =>
          msg.id === 'optimistic-initial-prompt' ? { ...msg, id: crypto.randomUUID() } : msg
        )
      }
      return [...m, { id: crypto.randomUUID(), role: 'user', content: cleanText, attachments: options.attachments || [] }]
    })
    setBusy(true)
    setTimeout(() => scrollToBottom(true), 50)
    abortControllerRef.current = new AbortController()
    try {
      const activePid = presentation?.id || activePresentationId || null
      const res = await api.chat(cleanText, conversationId, activePid, {
        ...options,
        signal: abortControllerRef.current.signal,
      })
      adopt(res.conversation_id)
      if (res.job_id) {
        setActiveJobId?.(res.job_id)
        setMessages((m) => [
          ...m,
          {
            id: `job-${res.job_id}`,
            role: 'assistant',
            content:
              res.reply ||
              (res.kind === 'edit_presentation'
                ? 'Updating the presentation…'
                : 'Creating your presentation…'),
            job_id: res.job_id,
            kind: res.kind || 'edit_presentation',
            generating: true,
            request: { text: cleanText, options },
          },
        ])
      } else {
        const nextPid = res.active_presentation_id || activePid || null
        setMessages((m) => [
          ...m,
          {
            id: res.message_id || crypto.randomUUID(),
            role: 'assistant',
            content: res.reply || '',
            citations: res.citations || [],
            tool_calls: res.tool_calls || [],
            presentation_id: nextPid,
          },
        ])
        if (nextPid) {
          setActivePresentationId?.(nextPid)
        }
        notifyPresentationsUpdated?.()
        refreshHistory?.()
      }
      setTimeout(() => scrollToBottom(true), 80)
    } catch (e) {
      if (e.name === 'CanceledError' || e.code === 'ERR_CANCELED' || e.message === 'canceled') {
        return
      }
      adopt(e.details?.conversation_id)
      if (e.code === 'job_in_progress' && e.details?.job_id) {
        const currentCid = conversationId || sessionStorage.getItem('sm_active_chat')
        if (!e.details?.conversation_id || e.details.conversation_id === currentCid) {
          setActiveJobId?.(e.details.job_id)
          setMessages((m) =>
            m.some((msg) => msg.job_id === e.details.job_id)
              ? m
              : [
                  ...m,
                  {
                    id: `job-${e.details.job_id}`,
                    role: 'assistant',
                    content: 'Resuming active presentation task…',
                    job_id: e.details.job_id,
                    generating: true,
                  },
                ]
          )
          return
        }
      }
      let errorMessage = e.message
      if (e.status === 401 || e.code === 'unauthorized') {
        errorMessage = 'Please sign in to continue chatting.'
        openAuthModal?.({
          message: 'Sign in to continue chatting with SlideMind AI.',
          pendingMessage: cleanText,
          onSuccess: () => setPendingConfirmation(cleanText),
        })
      } else if (e.code === 'rate_limit_exceeded') {
        errorMessage = e.message // says when the free limit resets
      } else if (e.code === 'ai_unavailable') {
        errorMessage = `AI service error: ${e.message}`
      } else if (e.code === 'ai_not_configured') {
        errorMessage = 'The AI service is not configured. Please contact the administrator.'
      } else if (e.status === 429) {
        errorMessage = 'Too many requests. Please wait a moment and try again.'
      } else if (e.status >= 500) {
        errorMessage = 'Server error. Please try again in a moment.'
      }
      setMessages((m) => [...m, { id: crypto.randomUUID(), role: 'error', content: errorMessage }])
      toast(errorMessage, 'error')
      setTimeout(() => scrollToBottom(true), 80)
    } finally {
      setBusy(false)
      isSendingRef.current = false
      refreshHistory?.()
    }
  }

  // Ask again for what failed: the same words and options if we still have them, else the user's last message before it
  const retryMessage = (m, idx) => {
    if (m.request) return send(m.request.text, m.request.options)
    const asked = messages.slice(0, idx).reverse().find((x) => x.role === 'user')
    if (asked) send(asked.content, { attachments: asked.attachments })
  }

  // The composer hands its files over with the message, then starts empty
  const sendFromComposer = (text, options) => {
    files.clear()
    send(text, options)
  }

  const handleUseTemplateCard = (tmpl) => {
    send(`Create a presentation about ${tmpl.sampleTitle || tmpl.tagline}`, { style: tmpl.id })
  }

  return (
    <main
      className="home-shell relative flex min-h-screen min-w-0 flex-1 flex-col text-on-surface font-body-md antialiased overflow-x-clip selection:bg-primary-container selection:text-white"
      onDragOver={(e) => {
        e.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        const taken = e.defaultPrevented // dropped on the composer, which already has them
        e.preventDefault()
        setDragging(false)
        if (!taken) files.add([...e.dataTransfer.files])
      }}
    >
      {/* Full strength on the empty screen, a faint backdrop once there is something to read */}
      {scene && (
        <ParticleScene
          filmRef={filmRef}
          onFail={() => setScene(false)}
          strength={activeJobId ? 0.2 : inConversation ? 0.38 : 1}
          busy={busy || Boolean(activeJobId)}
          insetLeft={sidebarInset}
        />
      )}

      {/* Drag & Drop Upload Overlay */}
      {dragging && (
        <div className="fixed inset-6 z-50 flex flex-col items-center justify-center rounded-3xl bg-[#101114]/90 border-2 border-dashed border-[#F28C28] text-[#F28C28] backdrop-blur-xl">
          <Glyph name="upload" className="text-5xl mb-3" />
          <p className="text-xl font-headline-sm text-[#F4E6D3] font-medium">Drop documents or images here</p>
          <p className="mt-1 text-sm text-[#888A90]">Supported formats: PDF, DOCX, PPTX, TXT, PNG, JPG, WEBP</p>
        </div>
      )}

      {/* Liquid Glass Left Sidebar for New Chat & History */}
      <ChatSidebar
        conversationId={conversationId}
        onSelectConversation={(id) => onConversationChange(id)}
        onNewChat={handleNewChat}
        isOpen={sidebarOpen}
        onToggle={toggleSidebar}
      />

      {/* Main Viewport Container */}
      <div
        className={`relative z-10 flex flex-1 flex-col transition-[padding] duration-300 ease-out-expo ${
          sidebarOpen ? 'lg:pl-[calc(var(--sidebar-w)+var(--sidebar-inset))]' : ''
        }`}
      >
      <div className="mx-auto w-full max-w-7xl flex-1 px-4 pt-36 pb-16 sm:px-6 md:px-12 xl:pt-24">
        {(loadingConversation || authPending) && messages.length === 0 ? (
          <div className="max-w-4xl mx-auto space-y-6 pb-48 pt-6">
            <div role="status" aria-label="Loading chat" className="w-full max-w-[88%] space-y-3 animate-pulse">
              <div className="h-3 w-24 rounded-full bg-white/[0.08]" />
              <div className="h-3.5 w-3/4 rounded-full bg-white/[0.08]" />
              <div className="h-3.5 w-5/6 rounded-full bg-white/[0.08]" />
              <div className="h-3.5 w-1/2 rounded-full bg-white/[0.08]" />
            </div>
          </div>
        ) : conversationError ? (
          <div className="max-w-2xl mx-auto pt-16 pb-24 text-center">
            <div className="liquid-glass-card rounded-2xl border border-red-500/30 bg-red-500/10 p-8 shadow-2xl backdrop-blur-xl">
              <div className="w-12 h-12 rounded-full bg-red-500/20 border border-red-500/40 flex items-center justify-center mx-auto mb-4 text-red-400">
                <Glyph name="alert" className="text-2xl" />
              </div>
              <h3 className="text-lg font-headline-sm font-semibold text-[#F4E6D3] mb-2">
                Conversation Unavailable
              </h3>
              <p className="text-sm text-[#C5C0B8] mb-6 max-w-md mx-auto">
                {conversationError}
              </p>
              <div className="flex items-center justify-center gap-3">
                <button
                  type="button"
                  onClick={handleNewChat}
                  className="liquid-glass-btn-primary px-5 py-2 rounded-full text-[#101114] text-xs font-semibold cursor-pointer"
                >
                  Start New Chat
                </button>
                {conversationId && (
                  <button
                    type="button"
                    onClick={() => {
                      setConversationError(null)
                      setLoadingConversation(true)
                      api
                        .getConversation(conversationId)
                        .then((c) => {
                          setMessages(c?.messages || [])
                          setLoadingConversation(false)
                        })
                        .catch((err) => {
                          setConversationError(err.message || 'Failed to load conversation')
                          setLoadingConversation(false)
                        })
                    }}
                    className="liquid-glass-btn px-5 py-2 rounded-full text-[#F4E6D3] text-xs font-semibold cursor-pointer"
                  >
                    Retry
                  </button>
                )}
              </div>
            </div>
          </div>
        ) : signedOutOnConversation ? (
          <div className="max-w-2xl mx-auto pt-16 pb-24 text-center">
            <div className="liquid-glass-card rounded-2xl p-8 shadow-2xl backdrop-blur-xl">
              <div className="w-12 h-12 rounded-full bg-[#F28C28]/15 border border-[#F28C28]/35 flex items-center justify-center mx-auto mb-4 text-[#F28C28]">
                <Glyph name="lock" className="text-2xl" />
              </div>
              <h3 className="text-lg font-headline-sm font-semibold text-[#F4E6D3] mb-2">Sign in to open this chat</h3>
              <p className="text-sm text-[#C5C0B8] mb-6 max-w-md mx-auto">
                This conversation belongs to an account. Sign in to pick up where you left off.
              </p>
              <div className="flex items-center justify-center gap-3">
                <button
                  type="button"
                  onClick={() => openAuthModal?.({ message: 'Sign in to view this conversation.' })}
                  className="liquid-glass-btn-primary px-5 py-2 rounded-full text-[#101114] text-xs font-semibold cursor-pointer"
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={handleNewChat}
                  className="liquid-glass-btn px-5 py-2 rounded-full text-[#F4E6D3] text-xs font-semibold cursor-pointer"
                >
                  Start New Chat
                </button>
              </div>
            </div>
          </div>
        ) : messages.length === 0 && !conversationId ? (
          <div>
            <LandingHero />

            {/* Central Prompt Composer */}
            <motion.section layoutId="composer" transition={spring.gentle} className="max-w-3xl mx-auto">
              {user && pendingConfirmation && (
                <div className="mb-2.5 flex items-center justify-between rounded-2xl border border-[#F28C28]/35 bg-[#17191E]/95 backdrop-blur-xl px-4 py-2 text-xs shadow-xl">
                  <div className="flex items-center gap-2 truncate pr-2">
                    <Glyph name="chat" className="text-[#F28C28] text-sm" />
                    <span className="text-[#888A90]">Ready to send:</span>
                    <strong className="text-[#F4E6D3] font-medium truncate">"{pendingConfirmation}"</strong>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => {
                        const msgToSend = pendingConfirmation
                        setPendingConfirmation(null)
                        try {
                          sessionStorage.removeItem('sm_pending_prompt')
                        } catch {}
                        send(msgToSend)
                      }}
                      className="liquid-glass-btn-primary px-3 py-1 rounded-full text-[11px] font-semibold text-[#101114] cursor-pointer"
                    >
                      Send Message
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setPendingConfirmation(null)
                        try {
                          sessionStorage.removeItem('sm_pending_prompt')
                        } catch {}
                      }}
                      className="text-[#888A90] hover:text-[#F4E6D3] text-[11px] px-2 py-1 transition-colors cursor-pointer"
                    >
                      Dismiss
                    </button>
                  </div>
                </div>
              )}
              {presentation && (
                <div className="mb-3 flex items-center justify-between rounded-2xl border border-[#F28C28]/35 bg-[#17191E]/95 backdrop-blur-xl px-4 py-2 text-xs shadow-xl">
                  <span className="truncate text-[#C5C0B8]">
                    Editing presentation: <strong className="text-[#F4E6D3] font-medium">{presentation.title}</strong>
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      onClearPresentation?.()
                      setActivePresentationId?.(null)
                    }}
                    className="text-[#888A90] hover:text-[#F4E6D3] hover:underline text-[11px] ml-3 transition-colors cursor-pointer shrink-0"
                  >
                    Clear
                  </button>
                </div>
              )}
              <ChatInput
                onSend={sendFromComposer}
                onStop={handleStopGeneration}
                busy={busy || Boolean(activeJobId)}
                onFiles={files.add}
                attachments={files.items}
                onRemoveAttachment={files.remove}
                disabled={busy || Boolean(activeJobId)}
                onOpenTemplates={onOpenTemplates}
                inConversation={false}
                research={research}
                onResearchChange={setResearch}
              />
            </motion.section>

            {/* starts lower on phones, clear of the Chats button */}
            {scene ? <ScrollFilm ref={filmRef} captionClass="pt-36" /> : <HowItWorks />}

            <TemplateShowcase onOpenAll={onOpenTemplates} onUse={handleUseTemplateCard} />
          </div>
        ) : (
          /* Active Conversation Stream */
          <div className="max-w-4xl mx-auto space-y-6 pb-48">
            {messages.map((m, idx) => (
              <motion.div
                key={m.id || idx}
                initial={animateArrivals && m.id && !seenMessagesRef.current.has(m.id) ? { opacity: 0, y: 12 } : false}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: duration.slow, ease }}
                className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}
              >
                {m.role === 'error' ? (
                  <div className="flex max-w-[85%] items-start gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200">
                    <Glyph name="alert" className="text-red-400" />
                    <span>{m.content}</span>
                  </div>
                ) : m.role === 'user' ? (
                  <div className="group/msg flex flex-col items-end max-w-[85%]">
                    <AttachmentList items={m.attachments} className="mb-1.5 justify-end" />
                    <div className="rounded-2xl rounded-br-md border border-white/[0.08] bg-white/[0.07] px-4 py-2.5">
                      <p className="whitespace-pre-wrap text-[15px] leading-relaxed text-[#F4E6D3]">{m.content}</p>
                    </div>
                    <MessageActions
                      text={m.content}
                      align="end"
                      onEdit={() => {
                        files.replace(m.attachments || [])
                        setDraft({ text: m.content || '', nonce: Date.now() })
                      }}
                    />
                  </div>
                ) : (
                  <div className="group/msg flex w-full flex-col items-start sm:max-w-[88%]">
                    <AssistantLabel />
                    <div className="w-full text-[15px] text-[#F4E6D3]">
                      {m.tool_calls?.length > 0 && (
                        <ul className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-[#9A9BA1]">
                          {m.tool_calls.map((t, i) => (
                            <li key={i} className="flex items-center gap-1.5" title={`${t.duration_ms || 0} ms`}>
                              <Glyph name={t.status === 'success' ? 'check' : 'close'} className={`text-[15px] ${ t.status === 'success' ? 'text-emerald-400' : 'text-red-400' }`} />
                              <span>
                                {(t.name || 'tool').replace(/_/g, ' ')}
                                {t.status !== 'success' && ' (failed)'}
                              </span>
                            </li>
                          ))}
                        </ul>
                      )}

                      <ErrorBoundary>
                        <ReactMarkdown className="prose prose-invert max-w-none text-[15px] leading-relaxed text-[#F4E6D3]">
                          {m.failed ? '' : m.content || ''}
                        </ReactMarkdown>

                        {/* Citations */}
                        {m.citations?.length > 0 && (
                          <div className="mt-3.5 flex flex-wrap gap-1.5 border-t border-white/[0.06] pt-2.5">
                            {m.citations.map((c) => (
                              <button
                                key={c.n}
                                onClick={() => setCitation(c)}
                                className="glass-pill tabular cursor-pointer rounded-full px-2.5 py-0.5 text-xs"
                              >
                                [{c.n}] {c.filename}
                                {c.page_number ? ` p.${c.page_number}` : ''}
                              </button>
                            ))}
                          </div>
                        )}

                        {m.outline_review && m.job_id && activeJobId !== m.job_id && (
                          <OutlineReview jobId={m.job_id} onBuild={handleOutlineBuild} />
                        )}

                        {/* In-Flight Background Generation / Edit Progress */}
                        {m.job_id && !m.outline_review && (m.generating || m.failed || (activeJobId && activeJobId === m.job_id)) && (
                          <div className="mt-4">
                            <JobProgress
                              jobId={m.job_id}
                              kind={m.kind}
                              onDone={handleJobDone}
                              onCancelled={handleJobCancelled}
                              onReview={handleOutlineReady}
                              onFailed={(err, failedJob) => {
                                setActiveJobId?.(null)
                                setBusy(false)
                                notifyPresentationsUpdated?.()
                                // the card stays on screen with the reason and a Retry button
                                setMessages((prev) =>
                                  prev.map((msg) =>
                                    msg.job_id === m.job_id
                                      ? { ...msg, generating: false, failed: Boolean(failedJob) }
                                      : msg
                                  )
                                )
                                if (failedJob) return
                                // the job is gone from the server: show whatever it left in the conversation
                                if (err) toast(err, 'error')
                                const cid = conversationId || sessionStorage.getItem('sm_active_chat')
                                if (cid) {
                                  api
                                    .getConversation(cid)
                                    .then((c) => c?.messages?.length && setMessages(c.messages))
                                    .catch(() => {})
                                }
                              }}
                              onRetry={() => retryMessage(m, idx)}
                            />
                          </div>
                        )}

                        {/* A failure saved in the conversation, seen again after a reload */}
                        {m.error && idx === messages.length - 1 && !busy && !activeJobId && (
                          <button
                            type="button"
                            onClick={() => retryMessage(m, idx)}
                            className="liquid-glass-btn mt-3 cursor-pointer rounded-lg px-3 py-1.5 text-[13px] font-medium"
                          >
                            Retry
                          </button>
                        )}

                        {/* Interactive In-Chat Slide Deck Canvas */}
                        {m.presentation_id && (() => {
                          let lastIdxForPres = -1
                          for (let i = messages.length - 1; i >= 0; i--) {
                            if (messages[i]?.presentation_id === m.presentation_id) {
                              lastIdxForPres = i
                              break
                            }
                          }
                          const isLatestForDeck = lastIdxForPres === idx

                          if (!isLatestForDeck) {
                            const mkey = m.id || idx
                            const open = Boolean(openVersions[mkey])
                            if (!m.version?.id) {
                              // messages from before version history existed have nothing to show
                              return (
                                <div className="mt-3.5 flex items-center justify-between rounded-xl border border-white/[0.08] bg-white/[0.02] px-3.5 py-2 text-xs text-[#888A90] backdrop-blur-md">
                                  <div className="flex items-center gap-2">
                                    <Glyph name="history" className="text-sm text-[#F28C28]" />
                                    <span>Earlier revision of this deck</span>
                                  </div>
                                  <button
                                    type="button"
                                    onClick={() => scrollToBottom(true)}
                                    className="text-xs text-[#F28C28] hover:text-[#DFA36D] transition-colors cursor-pointer flex items-center gap-1 font-medium"
                                  >
                                    <span>View latest slides</span>
                                    <Glyph name="arrow-down" className="text-xs" />
                                  </button>
                                </div>
                              )
                            }
                            return (
                              <div className="mt-3.5">
                                <div className="flex items-center justify-between rounded-xl border border-white/[0.08] bg-white/[0.02] px-3.5 py-2 text-xs text-[#888A90] backdrop-blur-md">
                                  <div className="flex items-center gap-2">
                                    <Glyph name="history" className="text-sm text-[#F28C28]" />
                                    <span>
                                      Version {m.version.number} <span className="text-[#6b6d73]">· the deck as it was here</span>
                                    </span>
                                  </div>
                                  <button
                                    type="button"
                                    aria-expanded={open}
                                    onClick={() => setOpenVersions((o) => ({ ...o, [mkey]: !o[mkey] }))}
                                    className="text-xs text-[#F28C28] hover:text-[#DFA36D] transition-colors cursor-pointer flex items-center gap-1 font-medium"
                                  >
                                    <span>{open ? 'Hide' : 'View this version'}</span>
                                    <Glyph name={open ? 'collapse' : 'expand'} className="text-xs" />
                                  </button>
                                </div>
                                {open && (
                                  <ErrorBoundary>
                                    <ChatDeckPreview
                                      presentationId={m.presentation_id}
                                      versionId={m.version.id}
                                      onOpenPresent={(pres, slideIdx) =>
                                        setPresenterDeck({ presentation: pres, slideIndex: slideIdx })
                                      }
                                      onRestored={() => {
                                        setOpenVersions({})
                                        scrollToBottom(true)
                                      }}
                                    />
                                  </ErrorBoundary>
                                )}
                              </div>
                            )
                          }

                          return (
                            <ErrorBoundary>
                              <ChatDeckPreview
                                presentationId={m.presentation_id}
                                onOpenPresent={(pres, slideIdx) =>
                                  setPresenterDeck({ presentation: pres, slideIndex: slideIdx })
                                }
                                onOpenWorkspace={(pid) => navigate(`/presentations/${pid}`)}
                                onQuickPrompt={(promptText) => send(promptText)}
                              />
                            </ErrorBoundary>
                          )
                        })()}
                      </ErrorBoundary>
                    </div>
                    {!m.generating && !m.failed && m.content && <MessageActions text={m.content} />}
                  </div>
                )}
              </motion.div>
            ))}

            {busy && (
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: duration.base, ease }}
                role="status"
                className="flex flex-col items-start"
              >
                <AssistantLabel />
                <div className="flex items-center gap-2.5 text-[15px] text-[#C9C4BB]">
                  <span className="thinking-dots" aria-hidden="true">
                    <i />
                    <i />
                    <i />
                  </span>
                  <span>Thinking</span>
                </div>
              </motion.div>
            )}

            <div ref={endRef} className="h-6" />
          </div>
        )}

        {/* Fixed Docked Prompt Composer for Active Conversation / Loading State */}
        {(messages.length > 0 || Boolean(conversationId) || loadingConversation) && !signedOutOnConversation && !conversationError && (
          <div
            className={`pointer-events-none fixed inset-x-0 bottom-0 z-40 bg-gradient-to-t from-[#0E0F12] via-[#0E0F12]/85 to-transparent pt-10 pb-4 transition-[padding] duration-300 ease-out-expo sm:pb-6 ${
              sidebarOpen ? 'lg:pl-[calc(var(--sidebar-w)+var(--sidebar-inset))]' : ''
            }`}
          >
          <motion.div layoutId="composer" transition={spring.gentle} className="pointer-events-auto mx-auto w-[92%] max-w-4xl">
            {user && pendingConfirmation && (
              <div className="mb-2.5 flex items-center justify-between rounded-2xl border border-[#F28C28]/35 bg-[#17191E]/95 backdrop-blur-xl px-4 py-2 text-xs shadow-xl">
                <div className="flex items-center gap-2 truncate pr-2">
                  <Glyph name="chat" className="text-[#F28C28] text-sm" />
                  <span className="text-[#888A90]">Ready to send:</span>
                  <strong className="text-[#F4E6D3] font-medium truncate">"{pendingConfirmation}"</strong>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => {
                      const msgToSend = pendingConfirmation
                      setPendingConfirmation(null)
                      try {
                        sessionStorage.removeItem('sm_pending_prompt')
                      } catch {}
                      send(msgToSend)
                    }}
                    className="liquid-glass-btn-primary px-3 py-1 rounded-full text-[11px] font-semibold text-[#101114] cursor-pointer"
                  >
                    Send Message
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setPendingConfirmation(null)
                      try {
                        sessionStorage.removeItem('sm_pending_prompt')
                      } catch {}
                    }}
                    className="text-[#888A90] hover:text-[#F4E6D3] text-[11px] px-2 py-1 transition-colors cursor-pointer"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
            )}
            {presentation && (
              <div className="mb-2 flex items-center justify-between rounded-xl border border-white/10 bg-zinc-900/95 backdrop-blur-xl px-4 py-1.5 text-xs text-outline shadow-xl">
                <span className="truncate text-white/80">
                  Context: <strong className="text-white font-medium">{presentation.title}</strong>
                </span>
                <button
                  onClick={() => {
                    onClearPresentation?.()
                    setActivePresentationId?.(null)
                  }}
                  className="text-white/60 hover:text-white hover:underline text-[11px] ml-3 transition-colors cursor-pointer"
                >
                  Clear
                </button>
              </div>
            )}
            <ChatInput
              onSend={sendFromComposer}
              onStop={handleStopGeneration}
              busy={busy || Boolean(activeJobId)}
              onFiles={files.add}
              attachments={files.items}
              onRemoveAttachment={files.remove}
              disabled={busy || Boolean(activeJobId) || loadingConversation}
              onOpenTemplates={onOpenTemplates}
              inConversation={true}
              research={research}
              onResearchChange={setResearch}
              draft={draft}
            />
          </motion.div>
          </div>
        )}

      </div>
        {!loadingConversation && !conversationError && !conversationId && messages.length === 0 && <SiteFooter />}
      </div>

      {/* Citation Detail Modal */}
      {citation && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          onClick={() => setCitation(null)}
        >
          <div
            className="rounded-2xl bg-[#17191E] border border-white/[0.14] max-h-[80vh] w-full max-w-xl overflow-y-auto p-6 shadow-2xl backdrop-blur-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-4 flex items-start justify-between">
              <div>
                <h3 className="text-base font-headline-sm font-medium text-[#F4E6D3]">
                  {citation.filename}
                </h3>
                <p className="mt-0.5 text-xs text-[#888A90]">
                  {citation.page_number ? `Page ${citation.page_number}` : 'Reference'}
                  {citation.section_heading && ` · ${citation.section_heading}`}
                </p>
              </div>
              <button
                onClick={() => setCitation(null)}
                className="rounded-lg p-1.5 text-[#888A90] hover:text-[#F4E6D3]"
              >
                <Glyph name="close" className="text-lg" />
              </button>
            </div>
            <div className="rounded-xl bg-[#1E2026] border border-white/[0.08] p-4 text-xs leading-relaxed text-[#C5C0B8] font-mono">
              {citation.passage}
            </div>
            <div className="mt-4 flex justify-end">
              <button
                onClick={() => setCitation(null)}
                className="liquid-glass-btn rounded-full px-4 py-1.5 text-xs font-semibold text-[#F4E6D3] cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Fullscreen Presenter Mode */}
      {presenterDeck && (
        <PresenterModal
          presentation={presenterDeck.presentation}
          initialSlideIndex={presenterDeck.slideIndex || 0}
          onClose={() => setPresenterDeck(null)}
        />
      )}
    </main>
  )
}
