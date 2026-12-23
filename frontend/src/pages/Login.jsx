import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, ArrowLeft, Mail } from 'lucide-react'
import BrandLogo from '../components/BrandLogo'
import AmbientParticles from '../components/AmbientParticles'
import { useApp } from '../context/AppContext'

export default function Login({ onCancel, onSuccess }) {
  const navigate = useNavigate()
  const { login, guestLogin, toast, startGoogle } = useApp()
  const [email, setEmail] = useState('')
  const [busy, setBusy] = useState(false)
  const [guestBusy, setGuestBusy] = useState(false)
  const [googleBusy, setGoogleBusy] = useState(false)

  const handleComplete = () => {
    const postLoginRedirect = sessionStorage.getItem('sm_post_login_redirect')
    if (postLoginRedirect) {
      sessionStorage.removeItem('sm_post_login_redirect')
      navigate(postLoginRedirect)
      return
    }
    if (onSuccess) onSuccess()
    else if (onCancel) onCancel()
    else navigate('/')
  }

  const handleBack = () => {
    if (onCancel) onCancel()
    else navigate('/')
  }

  const submit = async (e) => {
    e.preventDefault()
    if (!email.trim()) return
    setBusy(true)
    try {
      await login(email.trim())
      toast('Signed in successfully! Welcome to SlideMind AI.', 'success')
      handleComplete()
    } catch (err) {
      toast(err.message || 'Failed to sign in. Please try again.', 'error')
    } finally {
      setBusy(false)
    }
  }

  const handleGuestLogin = async () => {
    setGuestBusy(true)
    try {
      await guestLogin()
      toast('Welcome! You are exploring SlideMind AI as a guest.', 'success')
      handleComplete()
    } catch (err) {
      toast(err.message || 'Failed to start guest session.', 'error')
    } finally {
      setGuestBusy(false)
    }
  }

  const handleGoogle = async () => {
    if (googleBusy) return
    setGoogleBusy(true)
    try {
      await startGoogle()
    } catch (err) {
      if (err.code === 'google_not_configured' || err.status === 503) {
        toast('Google sign-in is not configured on this server. Please use 1-Click Guest Pass or email.', 'info')
      } else {
        toast(err.message || 'Google sign-in failed.', 'error')
      }
      setGoogleBusy(false)
    }
  }

  return (
    <div className="home-shell relative flex min-h-screen w-full items-center justify-center overflow-hidden p-4 text-zinc-100 md:p-8">
      <AmbientParticles />

      <button
        onClick={handleBack}
        className="absolute left-4 top-4 z-20 flex h-9 cursor-pointer items-center gap-2 rounded-lg px-3 text-sm font-medium text-[#C9C4BB] transition-colors hover:bg-white/[0.06] hover:text-[#F4E6D3] md:left-8 md:top-8"
      >
        <ArrowLeft size={16} />
        <span>Back</span>
      </button>

      <div className="relative z-10 grid w-full max-w-5xl items-center gap-12 lg:grid-cols-12">
        <div className="hidden pr-6 lg:col-span-7 lg:block">
          <div className="flex items-center gap-2.5 text-[#F4E6D3]">
            <BrandLogo size={22} />
            <span className="text-base font-semibold tracking-tight">SlideMind AI</span>
          </div>

          <h1 className="display-title mt-10 !text-[clamp(2.25rem,4vw,3.5rem)]">
            A finished deck from one <em>prompt</em>.
          </h1>
          <p className="mt-5 max-w-md text-base leading-relaxed text-[#C9C4BB]">
            Sign in to keep your chats and decks, upload your own documents as sources, and export to Google
            Slides, PowerPoint or PDF.
          </p>
        </div>

        {/* Right Side: Clean Authentication Card */}
        <div className="w-full lg:col-span-5 max-w-md mx-auto">
          <div className="liquid-glass-modal p-7 sm:p-8 shadow-2xl">
            <div className="text-center mb-6">
              <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center text-[#F4E6D3] lg:hidden">
                <BrandLogo size={24} />
              </div>
              <h2 className="text-xl font-semibold tracking-tight text-[#F4E6D3]">Sign in to SlideMind</h2>
              <p className="mt-1.5 text-sm text-[#9A9BA1]">
                Try it as a guest, or sign in to keep your work.
              </p>
            </div>

            {/* Option 1: 1-Click Instant Guest Pass (Easiest for friends/reviewers) */}
            <button
              type="button"
              onClick={handleGuestLogin}
              disabled={guestBusy || busy}
              className="liquid-glass-btn-primary group mb-3 flex w-full cursor-pointer items-center justify-between rounded-xl px-4 py-2.5 disabled:opacity-50"
            >
              <div className="flex items-center gap-2.5">
                <div className="text-left">
                  <div className="text-sm font-semibold text-[#14100A]">Continue as guest</div>
                  <div className="text-xs font-normal text-[#14100A]/75">No account needed</div>
                </div>
              </div>
              {guestBusy ? (
                <div className="h-4 w-4 animate-spin rounded-full border-2 border-[#101114] border-t-transparent" />
              ) : (
                <ArrowRight size={15} className="text-[#101114]/80 group-hover:translate-x-0.5 transition-transform" />
              )}
            </button>

            {/* Option 2: Google OAuth Button */}
            <button
              type="button"
              onClick={handleGoogle}
              disabled={googleBusy}
              className="liquid-glass-btn flex h-11 w-full cursor-pointer items-center justify-center gap-3 rounded-xl px-4 text-sm font-medium disabled:opacity-50"
            >
              {googleBusy ? (
                <div className="h-4 w-4 animate-spin rounded-full border-2 border-orange-400 border-t-transparent" />
              ) : (
                <svg aria-hidden="true" className="h-4 w-4 shrink-0" viewBox="0 0 24 24">
                  <path
                    fill="#4285F4"
                    d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                  />
                  <path
                    fill="#34A853"
                    d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                  />
                  <path
                    fill="#FBBC05"
                    d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
                  />
                  <path
                    fill="#EA4335"
                    d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                  />
                </svg>
              )}
              <span>{googleBusy ? 'Opening Google…' : 'Continue with Google'}</span>
            </button>

            <div className="relative my-4">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-white/[0.08]" />
              </div>
              <div className="relative flex justify-center text-[11px]">
                <span className="bg-[#15171B] px-2.5 text-[#9A9BA1]">or use your email</span>
              </div>
            </div>

            {/* Option 3: Passwordless Email Form */}
            <form onSubmit={submit} className="space-y-3">
              <div>
                <label htmlFor="login-email" className="mb-1.5 block text-[13px] font-medium text-[#C9C4BB]">
                  Email
                </label>
                <div className="relative">
                  <Mail size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[#888A90]" />
                  <input
                    id="login-email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="h-11 w-full rounded-xl border border-white/[0.12] bg-white/[0.03] pl-9 pr-3.5 text-sm text-[#F4E6D3] placeholder:text-[#9A9BA1] transition-colors focus:border-[#F28C28]/70 focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={busy || guestBusy}
                className="liquid-glass-btn flex h-11 w-full cursor-pointer items-center justify-center gap-2 rounded-xl px-4 text-sm font-medium disabled:opacity-50"
              >
                {busy ? (
                  <div className="flex items-center justify-center gap-2">
                    <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-[#F28C28] border-t-transparent" />
                    <span>Signing in…</span>
                  </div>
                ) : (
                  <>
                    <span>Continue with email</span>
                    <ArrowRight size={13} className="text-[#888A90]" />
                  </>
                )}
              </button>
            </form>

            <p className="mt-5 text-center text-xs leading-relaxed text-[#9A9BA1]">
              By continuing you agree to the{' '}
              <a href="/terms" target="_blank" rel="noopener noreferrer" className="text-[#C9C4BB] underline underline-offset-2 hover:text-[#F4E6D3]">
                Terms
              </a>{' '}
              and{' '}
              <a href="/privacy" target="_blank" rel="noopener noreferrer" className="text-[#C9C4BB] underline underline-offset-2 hover:text-[#F4E6D3]">
                Privacy Policy
              </a>.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
