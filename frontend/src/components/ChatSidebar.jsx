import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { api } from '../services/api'
import { useApp } from '../context/AppContext'
import { spring } from '../motion/tokens'

/**
 * ChatSidebar.jsx
 * Liquid glass sidebar with curved edges for starting a New Chat
 * and accessing/managing previous chat conversations.
 */

export default function ChatSidebar({
  conversationId,
  onSelectConversation,
  onNewChat,
  isOpen,
  onToggle,
}) {
  const { user, toast } = useApp()
  const [conversations, setConversations] = useState([])
  const [loading, setLoading] = useState(false)
  const [search, setSearch] = useState('')
  const [deletingId, setDeletingId] = useState(null)

  const loadHistory = async (silent = false) => {
    if (!user) return
    if (!silent) setLoading(true)
    try {
      const history = await api.history()
      setConversations(history || [])
    } catch (e) {
      console.error('Failed to load chat history:', e)
    } finally {
      if (!silent) setLoading(false)
    }
  }

  useEffect(() => {
    loadHistory(conversations.length > 0)
  }, [user, conversationId])

  const handleSelectConversation = (id) => {
    onSelectConversation(id)
    if (typeof window !== 'undefined' && window.innerWidth < 1024) {
      onToggle?.()
    }
  }

  const handleDelete = async (e, id) => {
    e.stopPropagation()
    if (deletingId) return
    setDeletingId(id)
    try {
      await api.deleteConversation(id)
      setConversations((prev) => prev.filter((c) => c.id !== id))
      toast('Conversation deleted', 'info')
      if (conversationId === id) {
        onNewChat?.()
      }
    } catch (err) {
      toast(err.message || 'Failed to delete conversation', 'error')
    } finally {
      setDeletingId(null)
    }
  }

  const filtered = conversations.filter((c) =>
    (c.title || 'Untitled chat').toLowerCase().includes(search.toLowerCase())
  )

  const formatTimestamp = (isoString) => {
    if (!isoString) return ''
    try {
      // the API sends UTC without a zone marker; without this a new chat reads as hours old
      const date = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(isoString) ? isoString : `${isoString}Z`)
      const now = new Date()
      const diffMs = now - date
      const diffMins = Math.floor(diffMs / 60000)
      const diffHours = Math.floor(diffMs / 3600000)
      const diffDays = Math.floor(diffMs / 86400000)

      if (diffMins < 2) return 'Just now'
      if (diffMins < 60) return `${diffMins}m ago`
      if (diffHours < 24) return `${diffHours}h ago`
      if (diffDays === 1) return 'Yesterday'
      if (diffDays < 7) return `${diffDays}d ago`
      return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
    } catch {
      return ''
    }
  }

  return (
    <>
      {/* Liquid Glass Toggle Button when Sidebar is closed */}
      <AnimatePresence>
        {!isOpen && (
          <motion.button
            initial={{ opacity: 0, x: -8 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -8 }}
            transition={spring.snappy}
            onClick={onToggle}
            title="Show chats"
            aria-label="Show chats"
            className="fixed left-4 top-24 z-40 flex h-9 cursor-pointer items-center gap-2 rounded-xl border border-white/[0.1] bg-[#15171B]/80 px-3 text-[13px] font-medium text-[#C9C4BB] backdrop-blur-md transition-colors hover:bg-[#1B1D22] hover:text-[#F4E6D3]"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">dock_to_right</span>
            <span className="hidden sm:inline">Chats</span>
          </motion.button>
        )}
      </AnimatePresence>

      {/* Floating Liquid Glass Sidebar */}
      <AnimatePresence>
        {isOpen && (
          <>
            {/* Mobile backdrop */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={onToggle}
              className="lg:hidden fixed inset-0 z-40 bg-black/60 backdrop-blur-sm"
            />

            <motion.aside
              initial={{ x: -320, opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: -320, opacity: 0 }}
              transition={spring.smooth}
              aria-label="Chats"
              className="glass-panel fixed left-[var(--sidebar-inset)] top-24 bottom-6 z-50 flex w-[min(var(--sidebar-w),calc(100vw-2rem))] flex-col overflow-hidden !rounded-2xl"
            >
              {/* Header Bar */}
              <div className="flex items-center justify-between pl-4 pr-2.5 pt-3 pb-2">
                <h3 className="text-sm font-semibold text-[#F4E6D3]">Chats</h3>

                <button
                  onClick={onToggle}
                  title="Hide chats"
                  aria-label="Hide chats"
                  className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg text-[#9A9BA1] transition-colors hover:bg-white/[0.07] hover:text-[#F4E6D3]"
                >
                  <span className="material-symbols-outlined text-base">
                    dock_to_left
                  </span>
                </button>
              </div>

              {/* Action Button: NEW CHAT */}
              <div className="px-3 pb-3">
                <button
                  onClick={onNewChat}
                  className="liquid-glass-btn flex h-9 w-full cursor-pointer items-center justify-center gap-2 rounded-xl text-[13px] font-medium"
                >
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">add</span>
                  <span>New chat</span>
                </button>
              </div>

              {/* Search Filter for Old Chats */}
              {conversations.length > 5 && (
                <div className="px-3 pb-2">
                  <div className="relative flex items-center">
                    <span className="material-symbols-outlined absolute left-2.5 text-[#888A90] text-sm pointer-events-none">
                      search
                    </span>
                    <input
                      type="text"
                      placeholder="Search chats"
                      aria-label="Search chats"
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      className="h-8 w-full rounded-lg border border-white/[0.08] bg-white/[0.03] pl-8 pr-3 text-[13px] text-[#F4E6D3] placeholder-[#9A9BA1] transition-colors focus:border-[#F28C28]/60 focus:outline-none"
                    />
                  </div>
                </div>
              )}

              {/* Old Chats List */}
              <div className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-3">
                {loading && conversations.length === 0 ? (
                  <div className="flex flex-col items-center justify-center py-12 text-[#888A90] text-xs">
                    <span>Loading chats…</span>
                  </div>
                ) : filtered.length === 0 ? (
                  <div className="text-center py-10 px-3 text-[#888A90] text-xs">
                    {search ? 'No chats match that search.' : 'Your chats will appear here.'}
                  </div>
                ) : (
                  filtered.map((c) => {
                    const isActive = c.id === conversationId
                    const isDeleting = deletingId === c.id

                    return (
                      <div
                        key={c.id}
                        role="button"
                        tabIndex={0}
                        aria-current={isActive ? 'true' : undefined}
                        onClick={() => handleSelectConversation(c.id)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault()
                            handleSelectConversation(c.id)
                          }
                        }}
                        className={`group relative flex cursor-pointer items-center justify-between rounded-lg py-2 pl-3 pr-1.5 transition-colors ${
                          isActive
                            ? 'bg-white/[0.08] text-[#F4E6D3]'
                            : 'text-[#C9C4BB] hover:bg-white/[0.05] hover:text-[#F4E6D3]'
                        }`}
                      >
                        {isActive && <span className="absolute left-0 top-2 bottom-2 w-0.5 rounded-full bg-[#F28C28]" />}
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-[13px] font-medium leading-snug">
                            {c.title || 'Untitled chat'}
                          </p>
                          <p className="tabular mt-0.5 text-xs text-[#9A9BA1]">
                            {formatTimestamp(c.updated_at)}
                            {c.active_presentation_id && ' · has a deck'}
                          </p>
                        </div>

                        {/* Delete button on hover */}
                        <button
                          onClick={(e) => handleDelete(e, c.id)}
                          disabled={isDeleting}
                          title="Delete chat"
                          aria-label="Delete chat"
                          className="ml-1 flex h-7 w-7 flex-shrink-0 cursor-pointer items-center justify-center rounded-md text-[#9A9BA1] opacity-0 transition-opacity hover:bg-red-500/15 hover:text-red-400 focus-visible:opacity-100 group-hover:opacity-100 max-lg:opacity-100"
                        >
                          <span className="material-symbols-outlined text-sm">
                            {isDeleting ? 'autorenew' : 'delete'}
                          </span>
                        </button>
                      </div>
                    )
                  })
                )}
              </div>

            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </>
  )
}
