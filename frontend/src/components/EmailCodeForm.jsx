import { useEffect, useRef, useState } from 'react'
import { ArrowRight, Mail } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api } from '../services/api'

let options = null // asked once per visit

/* "or use your email": ask for the address, send a six-digit code, sign in with it.
   Renders nothing when the server cannot send email. */
export default function EmailCodeForm({ disabled, onDone }) {
  const { codeLogin, toast } = useApp()
  const [available, setAvailable] = useState(Boolean(options?.email))
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [step, setStep] = useState('email')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [wait, setWait] = useState(0)
  const codeInput = useRef(null)

  useEffect(() => {
    if (options) return undefined
    let alive = true
    api.signInOptions()
      .then((o) => {
        options = o
        if (alive) setAvailable(o.email)
      })
      .catch(() => {}) // older or sleeping server: Google and guest still work
    return () => {
      alive = false
    }
  }, [])

  useEffect(() => {
    if (step === 'code') codeInput.current?.focus()
  }, [step])

  useEffect(() => {
    if (!wait) return undefined
    const t = setTimeout(() => setWait(wait - 1), 1000)
    return () => clearTimeout(t)
  }, [wait])

  if (!available) return null

  const send = async () => {
    if (busy || !email.trim()) return
    setBusy(true)
    setError('')
    try {
      await api.sendCode(email.trim())
      setCode('')
      setStep('code')
      setWait(45)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const check = async (value) => {
    if (busy || value.length !== 6) return
    setBusy(true)
    setError('')
    try {
      const user = await codeLogin(email.trim(), value)
      toast('You are signed in.', 'success')
      onDone?.(user)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  const submit = (e) => {
    e.preventDefault()
    if (step === 'email') send()
    else check(code)
  }

  const field =
    'h-11 w-full rounded-xl border border-white/[0.12] bg-white/[0.03] text-[#F4E6D3] placeholder:text-[#9A9BA1] transition-colors focus:border-[#F28C28]/70 focus:outline-none'

  return (
    <>
      <div className="my-4 flex items-center gap-3 text-xs text-[#9A9BA1]">
        <span className="h-px flex-1 bg-white/[0.08]" />
        or use your email
        <span className="h-px flex-1 bg-white/[0.08]" />
      </div>
      <form onSubmit={submit} className="space-y-3">
        {step === 'email' ? (
          <div>
            <label htmlFor="signin-email" className="mb-1.5 block text-[13px] font-medium text-[#C9C4BB]">
              Email
            </label>
            <div className="relative">
              <Mail size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[#888A90]" />
              <input
                id="signin-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className={`${field} pl-9 pr-3.5 text-base sm:text-sm`}
              />
            </div>
          </div>
        ) : (
          <div>
            <label htmlFor="signin-code" className="mb-1.5 block text-[13px] font-medium text-[#C9C4BB]">
              Enter the 6-digit code sent to <span className="break-all text-[#F4E6D3]">{email.trim()}</span>
            </label>
            <input
              id="signin-code"
              ref={codeInput}
              inputMode="numeric"
              autoComplete="one-time-code"
              required
              value={code}
              onChange={(e) => {
                const digits = e.target.value.replace(/\D/g, '').slice(0, 6)
                setCode(digits)
                setError('')
                check(digits)
              }}
              placeholder="000000"
              className={`${field} tabular px-3.5 text-center text-lg tracking-[0.4em]`}
            />
          </div>
        )}

        {error && (
          <p role="alert" className="text-xs leading-relaxed text-red-300">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={busy || disabled || (step === 'code' && code.length !== 6)}
          className="liquid-glass-btn flex h-11 w-full cursor-pointer items-center justify-center gap-2 rounded-xl px-4 text-sm font-medium text-[#F4E6D3] disabled:opacity-50"
        >
          {busy && <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-[#F28C28] border-t-transparent" />}
          <span>{step === 'email' ? (busy ? 'Sending the code…' : 'Email me a code') : busy ? 'Checking…' : 'Sign in'}</span>
          {!busy && <ArrowRight size={13} className="text-[#888A90]" />}
        </button>

        {step === 'code' && (
          <div className="flex items-center justify-between text-xs text-[#C9C4BB]">
            <button type="button" onClick={() => { setStep('email'); setError('') }} className="cursor-pointer py-1 underline underline-offset-2 hover:text-[#F4E6D3]">
              Use another email
            </button>
            <button type="button" onClick={send} disabled={wait > 0 || busy} className="tabular cursor-pointer py-1 underline underline-offset-2 hover:text-[#F4E6D3] disabled:cursor-default disabled:no-underline disabled:opacity-60">
              {wait > 0 ? `Send again in ${wait}s` : 'Send again'}
            </button>
          </div>
        )}
      </form>
    </>
  )
}
