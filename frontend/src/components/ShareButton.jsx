import { useRef, useState } from 'react'
import { Check, Copy, Link2, Loader2 } from 'lucide-react'
import DropdownPopover from './DropdownPopover'
import { api } from '../services/api'
import { useApp } from '../context/AppContext'

/* A public read-only link to the deck. Off until the owner turns it on, and it can be turned off again. */
export default function ShareButton({ presentationId, className }) {
  const { toast } = useApp() || {}
  const triggerRef = useRef(null)
  const [open, setOpen] = useState(false)
  const [token, setToken] = useState(undefined) // undefined: not loaded yet, null: off
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState(false)
  const url = token ? `${window.location.origin}/share/${token}` : ''

  const call = async (request) => {
    setBusy(true)
    try {
      const res = await request(presentationId)
      setToken(res.token)
      return res.token
    } catch (e) {
      toast?.(e.message, 'error')
      setToken((t) => t ?? null)
      return null
    } finally {
      setBusy(false)
    }
  }
  const toggle = () => {
    if (!open) call(api.getShareLink)
    setOpen(!open)
  }
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      toast?.('Copy did not work. Select the link and copy it yourself.', 'error')
    }
  }

  return (
    <>
      <button ref={triggerRef} type="button" aria-haspopup="dialog" aria-expanded={open} onClick={toggle} className={className}>
        <Link2 size={13} />
        <span>Share</span>
      </button>
      <DropdownPopover triggerRef={triggerRef} isOpen={open} onClose={() => setOpen(false)} widthClass="w-80 sm:w-96">
        {() => (
          <div role="dialog" aria-label="Share this deck" className="p-3">
            {token === undefined ? (
              <p className="flex items-center gap-2 text-sm text-[#9A9BA1]">
                <Loader2 size={14} className="animate-spin" /> Checking
              </p>
            ) : token ? (
              <>
                <p className="text-sm font-medium text-[#F4E6D3]">Anyone with this link can view the slides</p>
                <p className="mt-1 text-xs text-[#9A9BA1]">They cannot edit, and they do not see your speaker notes. Later changes to the deck show up too.</p>
                <div className="mt-3 flex gap-2">
                  <input
                    readOnly
                    value={url}
                    aria-label="Share link"
                    onFocus={(e) => e.target.select()}
                    className="min-w-0 flex-1 rounded-lg border border-white/[0.12] bg-white/[0.04] px-3 py-2 text-[13px] text-[#F4E6D3] focus:border-[#F28C28] focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={copy}
                    className="liquid-glass-btn-primary flex cursor-pointer items-center gap-1.5 rounded-lg px-3 text-[13px] font-semibold text-[#101114]"
                  >
                    {copied ? <Check size={14} /> : <Copy size={14} />}
                    {copied ? 'Copied' : 'Copy'}
                  </button>
                </div>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => call(api.removeShareLink)}
                  className="mt-3 cursor-pointer text-[13px] text-red-300 transition-colors hover:text-red-200 disabled:opacity-50"
                >
                  Turn off this link
                </button>
              </>
            ) : (
              <>
                <p className="text-sm font-medium text-[#F4E6D3]">Only you can see this deck</p>
                <p className="mt-1 text-xs text-[#9A9BA1]">Create a link to let anyone view the slides, without an account. You can turn it off at any time.</p>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => call(api.createShareLink)}
                  className="liquid-glass-btn-primary mt-3 flex cursor-pointer items-center gap-2 rounded-lg px-3.5 py-2 text-[13px] font-semibold text-[#101114] disabled:opacity-60"
                >
                  {busy && <Loader2 size={14} className="animate-spin" />}
                  Create link
                </button>
              </>
            )}
          </div>
        )}
      </DropdownPopover>
    </>
  )
}
