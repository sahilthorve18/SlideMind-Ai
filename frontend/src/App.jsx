import { Suspense, lazy, useCallback, useEffect, useState, useLayoutEffect } from 'react'
import { AnimatePresence } from 'framer-motion'
import { Route, Routes, useLocation, useNavigate, useParams, useNavigationType } from 'react-router-dom'
import FloatingNavigation from './components/FloatingNavigation'
import DocumentsPanel from './components/DocumentsPanel'
import SettingsModal from './components/SettingsModal'
import AuthModal from './components/AuthModal'
import WakingNotice from './components/WakingNotice'
import Toasts from './components/Toasts'
import CommandPalette from './components/CommandPalette'
import AmbientParticles from './components/AmbientParticles'
import Home from './pages/Home'
import NotFound from './pages/NotFound'
// These pages draw slides and bring the chart library with them, so they load on demand
const loadChat = () => import('./pages/Chat')
const Chat = lazy(loadChat)
const Templates = lazy(() => import('./pages/Templates'))
const Presentations = lazy(() => import('./pages/Presentations'))
const SharedDeck = lazy(() => import('./pages/SharedDeck'))
import Login from './pages/Login'
import Privacy from './pages/Privacy'
import Terms from './pages/Terms'
import ErrorBoundary from './components/ErrorBoundary'
import { useApp } from './context/AppContext'
import { api } from './services/api'
import { particleField } from './motion/particleField'

function PageLoading() {
  return (
    <div className="flex min-h-screen items-center justify-center" role="status" aria-label="Loading">
      <span className="h-6 w-6 animate-spin rounded-full border-2 border-white/15 border-t-[#F28C28]" />
    </div>
  )
}

function viewFromPath(path) {
  if (path.startsWith('/chat')) return 'chat'
  if (path.startsWith('/templates')) return 'templates'
  if (path.startsWith('/presentations')) return 'presentations'
  return 'home'
}

export default function App() {
  const { user, authReady, toast, authModalOpen, openAuthModal, closeAuthModal } = useApp()
  const navigate = useNavigate()
  const location = useLocation()
  const [docsOpen, setDocsOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [editing, setEditing] = useState(null)

  const refreshHistory = useCallback(() => {
    api.history().catch((e) => toast(e.message, 'error'))
  }, [toast])

  useEffect(() => {
    if (user) refreshHistory()
  }, [user, refreshHistory])

  // Chat sets its own mode (quiet while reading, assemble while a deck is generated)
  const view = viewFromPath(location.pathname)
  useEffect(() => {
    if (view !== 'chat') particleField.setMode(view === 'presentations' ? 'quiet' : 'ambient')
  }, [view])

  // a new page opens at its top; going back keeps the browser's own position
  const navigationType = useNavigationType()
  useLayoutEffect(() => {
    if (navigationType !== 'POP') window.scrollTo(0, 0)
  }, [view]) // eslint-disable-line react-hooks/exhaustive-deps

  // The chat is where people go next: fetch it once the first page is calm, so the click feels instant
  useEffect(() => {
    if (!authReady) return undefined
    const t = setTimeout(() => loadChat().catch(() => {}), 3000)
    return () => clearTimeout(t)
  }, [authReady])

  const openDocuments = () => {
    if (!user) openAuthModal({ message: 'Sign in to access reference documents.' })
    else setDocsOpen(true)
  }

  const handleNavigate = (targetView) => {
    if (targetView === 'home') navigate('/')
    else if (targetView === 'chat') {
      const id = sessionStorage.getItem('sm_active_chat') || localStorage.getItem('sm_active_chat')
      navigate(id ? `/chat/${id}` : '/chat')
    } else if (targetView === 'templates') navigate('/templates')
    else if (targetView === 'presentations') navigate('/presentations')
  }

  // A shared deck is for people without an account: no sign-in check, no app around it
  if (location.pathname.startsWith('/share/')) {
    return (
      <Suspense fallback={null}>
        <SharedDeck token={location.pathname.slice('/share/'.length).split('/')[0]} />
      </Suspense>
    )
  }

  if (!authReady) {
    return (
      <div className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-[#0E0F12] text-[#F4E6D3]" role="status">
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-white/15 border-t-[#F28C28]" />
        <p className="mt-4 text-sm text-[#C9C4BB]">Starting SlideMind</p>
        <p className="mt-1 text-xs text-[#9A9BA1]">If nobody used it for a while, the server needs about a minute to wake up.</p>
      </div>
    )
  }

  return (
    <>
      <div className="relative min-h-screen overflow-x-clip text-[#F4E6D3]">
        {/* Obsidian Orange Ambient Animated Particles */}
        {location.pathname !== '/login' && <AmbientParticles />}

        {location.pathname !== '/login' && (
        <FloatingNavigation
          currentView={viewFromPath(location.pathname)}
          onNavigate={handleNavigate}
          onOpenDocuments={openDocuments}
          onOpenSettings={() => {
            if (!user) openAuthModal({ message: 'Sign in to view settings and preferences.' })
            else setSettingsOpen(true)
          }}
          onOpenLogin={() => openAuthModal()}
        />
        )}

        <div key={view} className="route-enter relative z-10 min-h-screen">
          <Suspense fallback={<PageLoading />}>
          <Routes>
            <Route
              path="/"
              element={
                <Home
                  onNavigate={handleNavigate}
                  onStartWithPrompt={() => navigate('/chat')}
                  onOpenDocuments={openDocuments}
                  onRequireLogin={() => openAuthModal()}
                />
              }
            />
            <Route
              path="/login"
              element={
                <Login
                  onCancel={() => navigate('/')}
                  onSuccess={() => navigate('/')}
                />
              }
            />
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/terms" element={<Terms />} />
            <Route
              path="/chat/:conversationId?"
              element={
                <ChatRoute
                  refreshHistory={refreshHistory}
                  editing={editing}
                  onClearPresentation={() => setEditing(null)}
                />
              }
            />
            <Route
              path="/templates"
              element={
                <div className="pt-24 min-h-screen">
                  <Templates
                    onUseTemplate={(tmpl) =>
                      navigate('/presentations/new', {
                        state: { theme: tmpl.id, topic: tmpl.sampleTitle },
                      })
                    }
                    onBack={() => navigate('/')}
                  />
                </div>
              }
            />
            <Route
              path="/presentations/:presentationId?"
              element={
                <div className="pt-24 min-h-screen">
                    <Presentations
                      onEditInChat={(pres) => {
                        setEditing(pres)
                        sessionStorage.removeItem('sm_active_chat')
                        navigate('/chat')
                      }}
                    />
                </div>
              }
            />
            <Route path="*" element={<NotFound />} />
          </Routes>
          </Suspense>
        </div>
      </div>

      <AnimatePresence>
      {docsOpen && <DocumentsPanel key="docs" onClose={() => setDocsOpen(false)} />}
      {settingsOpen && (
        <SettingsModal
          key="settings"
          onClose={() => setSettingsOpen(false)}
          onOpenLogin={() => {
            setSettingsOpen(false)
            openAuthModal()
          }}
        />
      )}
      {authModalOpen && <AuthModal key="auth" onClose={closeAuthModal} />}
      </AnimatePresence>
      <Toasts />
      <WakingNotice />
      <CommandPalette />
    </>
  )
}

function ChatRoute({ refreshHistory, editing, onClearPresentation }) {
  const { conversationId } = useParams()
  const navigate = useNavigate()

  const handleConversationChange = useCallback((id) => {
    if (id) {
      sessionStorage.setItem('sm_active_chat', id)
      localStorage.setItem('sm_active_chat', id)
      navigate(`/chat/${id}`, { replace: true })
    } else {
      sessionStorage.removeItem('sm_active_chat')
      localStorage.removeItem('sm_active_chat')
      navigate('/chat', { replace: true })
    }
  }, [navigate])

  return (
    <div className="min-h-screen">
      <ErrorBoundary>
        <Chat
          conversationId={conversationId || null}
          onConversationChange={handleConversationChange}
          onMenu={() => {}}
          refreshHistory={refreshHistory}
          presentation={editing}
          onClearPresentation={onClearPresentation}
          onOpenPresentations={() => navigate('/presentations')}
          onOpenTemplates={() => navigate('/templates')}
        />
      </ErrorBoundary>
    </div>
  )
}
