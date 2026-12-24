import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from '../services/api'

const Ctx = createContext(null)
export const useApp = () => useContext(Ctx)

export function AppProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem('sm_theme') || 'dark')
  const [user, setUser] = useState(null)
  const [authReady, setAuthReady] = useState(false)
  const [activeJobId, setActiveJobIdState] = useState(() => {
    try {
      return localStorage.getItem('sm_active_job_id') || null
    } catch {
      return null
    }
  })
  const [activePresentationId, setActivePresentationIdState] = useState(() => {
    try {
      return localStorage.getItem('sm_active_pres_id') || null
    } catch {
      return null
    }
  })
  const [presentationsVersion, setPresentationsVersion] = useState(0)
  const [isPresenting, setIsPresenting] = useState(false)
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false)

  const setActiveJobId = useCallback((id) => {
    setActiveJobIdState(id)
    try {
      if (id) localStorage.setItem('sm_active_job_id', id)
      else localStorage.removeItem('sm_active_job_id')
    } catch {}
  }, [])

  const setActivePresentationId = useCallback((id) => {
    setActivePresentationIdState(id)
    try {
      if (id) localStorage.setItem('sm_active_pres_id', id)
      else localStorage.removeItem('sm_active_pres_id')
    } catch {}
  }, [])

  const notifyPresentationsUpdated = useCallback(() => {
    setPresentationsVersion((v) => v + 1)
  }, [])

  const [toasts, setToasts] = useState([])
  const [preferences, setPreferences] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('sm_preferences')) || {
        defaultDesignSystem: 'futuristic_ai',
        defaultSlideCount: 10,
        defaultFormat: 'pptx',
        density: 'balanced',
        autoAudit: true,
      }
    } catch {
      return {
        defaultDesignSystem: 'futuristic_ai',
        defaultSlideCount: 10,
        defaultFormat: 'pptx',
        density: 'balanced',
        autoAudit: true,
      }
    }
  })

  const updatePreferences = (newPrefs) => {
    setPreferences((prev) => {
      const updated = { ...prev, ...newPrefs }
      localStorage.setItem('sm_preferences', JSON.stringify(updated))
      return updated
    })
  }

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('sm_theme', theme)
  }, [theme])

  const ERRORS = {
    google_denied: 'Google access was not granted.', invalid_state: 'Sign-in expired or was tampered with. Please try again.',
    google_failed: 'Google sign-in failed. Please try again.', email_unverified: 'Your Google email is not verified.',
    google_not_configured: 'Google sign-in is not configured on this server.',
  }

  // Signing in from a guest session: remember the guest until their decks have moved to the account
  const startSession = (token) => {
    const guest = localStorage.getItem('sm_is_guest') === '1' && localStorage.getItem('sm_token')
    if (guest) localStorage.setItem('sm_guest_token', guest)
    localStorage.removeItem('sm_is_guest')
    localStorage.setItem('sm_token', token)
  }

  const bringGuestWork = async (u) => {
    const guest = localStorage.getItem('sm_guest_token')
    if (!guest || u.is_guest) return
    try {
      await api.claimGuest(guest)
      localStorage.removeItem('sm_guest_token')
      notifyPresentationsUpdated()
      toast('Your guest decks are now in this account.', 'success')
    } catch (e) {
      // Still being made, or the server did not answer: try again on the next visit
      if (e.status === 400) localStorage.removeItem('sm_guest_token')
    }
  }

  // Finish a Google redirect: the backend puts our session token + the state in the URL fragment.
  const finishGoogleRedirect = () => {
    const hash = window.location.hash.replace(/^#/, '')
    const params = new URLSearchParams(hash)
    if (!params.has('token') && !params.has('error')) return null
    window.history.replaceState(null, '', window.location.pathname + window.location.search) // scrub token from the URL
    if (params.get('error')) {
      return { error: ERRORS[params.get('error')] || 'Sign-in failed.' }
    }
    const expected = sessionStorage.getItem('sm_oauth_state') || localStorage.getItem('sm_oauth_state')
    sessionStorage.removeItem('sm_oauth_state')
    localStorage.removeItem('sm_oauth_state')
    if (!expected || expected !== params.get('state')) {
      return { error: ERRORS.invalid_state } // not started in this browser: a link made by someone else must not sign you in
    }
    const token = params.get('token')
    if (token) {
      startSession(token)
      return { ok: true }
    }
    return null
  }

  const [authModalOpen, setAuthModalOpen] = useState(false)
  const [authModalConfig, setAuthModalConfig] = useState({
    message: '',
    pendingMessage: '',
    onSuccess: null,
  })

  const openAuthModal = useCallback((cfg = {}) => {
    setAuthModalConfig({
      message: cfg.message || 'Sign in to continue chatting with SlideMind AI.',
      pendingMessage: cfg.pendingMessage || '',
      onSuccess: cfg.onSuccess || null,
    })
    setAuthModalOpen(true)
  }, [])

  const closeAuthModal = useCallback(() => {
    setAuthModalOpen(false)
  }, [])

  useEffect(() => {
    const redirect = finishGoogleRedirect()
    if (redirect?.error) toast(redirect.error, 'error')
    const token = localStorage.getItem('sm_token')
    if (!token) {
      setUser(null)
      setAuthReady(true)
      return
    }

    let active = true
    const timeoutId = setTimeout(() => {
      if (active) setAuthReady(true)
    }, 12000)

    // While the server wakes up, keep asking instead of treating the visitor as signed out
    const whoAmI = (tries) =>
      api.me().catch((e) => {
        if (!active || e.status === 401 || tries <= 1) throw e
        return new Promise((done) => setTimeout(done, 6000)).then(() => whoAmI(tries - 1))
      })

    whoAmI(15)
      .then(async (u) => {
        if (!active) return
        if (u.token) localStorage.setItem('sm_token', u.token) // the server renews sessions that are in use
        if (u.is_guest) localStorage.setItem('sm_is_guest', '1')
        await bringGuestWork(u)
        if (!active) return
        setUser(u)
        if (redirect?.ok) {
          toast('Signed in with Google.', 'success')
          const postRedirect = sessionStorage.getItem('sm_post_login_redirect')
          if (postRedirect) {
            sessionStorage.removeItem('sm_post_login_redirect')
            window.location.replace(postRedirect)
          }
        }
      })
      .catch((e) => {
        if (!active) return
        // A sleeping or unreachable server says nothing about the session: keep the token for the next try
        if (e.status !== 401) return
        // Expired or invalid token: clean it up and show signed-out state.
        // Never automatically create a guest account.
        localStorage.removeItem('sm_token')
        setUser(null)
      })
      .finally(() => {
        clearTimeout(timeoutId)
        if (active) setAuthReady(true)
      })

    return () => {
      active = false
      clearTimeout(timeoutId)
    }
  }, [])

  // Validate activeJobId on mount so completed or stale jobs are not retained
  useEffect(() => {
    const savedJobId = localStorage.getItem('sm_active_job_id')
    const token = localStorage.getItem('sm_token')
    if (savedJobId && token) {
      api.jobStatus(savedJobId)
        .then((j) => {
          if (!j || j.status === 'done' || j.status === 'failed' || j.status === 'cancelled' || j.status === 'review') {
            setActiveJobId(null)
          }
        })
        .catch(() => {
          setActiveJobId(null)
        })
    } else if (savedJobId && !token) {
      setActiveJobId(null)
    }
  }, [setActiveJobId])

  const startGoogle = async (returnTo) => {
    const origin = window.location.origin
    const targetUrl = returnTo || origin
    const { auth_url, state } = await api.googleStart(targetUrl)
    sessionStorage.setItem('sm_oauth_state', state)
    localStorage.setItem('sm_oauth_state', state)
    window.location.assign(auth_url)
  }
  const disconnectGoogle = async () => setUser(await api.googleDisconnect())

  const toast = useCallback((message, type = 'info') => {
    const id = crypto.randomUUID()
    setToasts((t) => [...t, { id, message, type }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500)
  }, [])

  const codeLogin = async (email, code) => {
    const res = await api.verifyCode(email, code)
    startSession(res.token)
    await bringGuestWork(res.user)
    setUser(res.user)
    return res.user
  }

  const guestLogin = async () => {
    const res = await api.guestLogin()
    localStorage.setItem('sm_token', res.token)
    localStorage.setItem('sm_is_guest', '1')
    setUser(res.user)
    return res.user
  }

  const logout = () => {
    localStorage.removeItem('sm_token')
    localStorage.removeItem('sm_is_guest')
    localStorage.removeItem('sm_guest_token')
    sessionStorage.removeItem('sm_oauth_state')
    localStorage.removeItem('sm_oauth_state')
    sessionStorage.removeItem('sm_active_chat')
    localStorage.removeItem('sm_active_chat')
    sessionStorage.removeItem('sm_active_job_id')
    localStorage.removeItem('sm_active_job_id')
    sessionStorage.removeItem('sm_active_pres_id')
    localStorage.removeItem('sm_active_pres_id')
    sessionStorage.removeItem('sm_pending_prompt')
    setUser(null)
    setActiveJobIdState(null)
    setActivePresentationIdState(null)
    toast('You have been signed out.', 'info')
  }

  const logoutEverywhere = async () => {
    try {
      await api.logoutEverywhere()
      logout()
    } catch (e) {
      toast(e.message, 'error')
    }
  }

  return (
    <Ctx.Provider
      value={{
        theme,
        setTheme,
        user,
        authReady,
        codeLogin,
        guestLogin,
        logout,
        logoutEverywhere,
        toast,
        toasts,
        startGoogle,
        disconnectGoogle,
        preferences,
        updatePreferences,
        activeJobId,
        setActiveJobId,
        activePresentationId,
        setActivePresentationId,
        presentationsVersion,
        notifyPresentationsUpdated,
        isPresenting,
        setIsPresenting,
        commandPaletteOpen,
        setCommandPaletteOpen,
        authModalOpen,
        openAuthModal,
        closeAuthModal,
        authModalConfig,
      }}
    >
      {children}
    </Ctx.Provider>
  )
}
