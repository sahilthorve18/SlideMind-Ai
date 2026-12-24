import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'

/* Shown while the sleeping free server starts, so a slow first request does not look like a broken page. */
export default function WakingNotice() {
  const [waking, setWaking] = useState(false)
  useEffect(() => {
    const on = () => setWaking(true)
    const off = () => setWaking(false)
    window.addEventListener('sm:waking', on)
    window.addEventListener('sm:awake', off)
    return () => {
      window.removeEventListener('sm:waking', on)
      window.removeEventListener('sm:awake', off)
    }
  }, [])
  return (
    <div role="status" className="pointer-events-none fixed inset-x-0 bottom-4 z-[80] flex justify-center px-4">
      {waking && (
        <p className="flex items-center gap-2.5 rounded-xl border border-white/[0.12] bg-[#1A1C21] px-4 py-3 text-sm text-[#F4E6D3] shadow-xl">
          <Loader2 size={15} className="shrink-0 animate-spin text-[#F28C28]" />
          Waking the server. This takes about a minute after a quiet spell.
        </p>
      )}
    </div>
  )
}
