import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertCircle, CheckCircle2, Loader2, XCircle } from 'lucide-react'
import { duration, ease, spring } from '../motion/tokens'
import { particleField } from '../motion/particleField'
import { api } from '../services/api'

export default function JobProgress({ jobId, kind, onDone, onFailed, onCancelled, onRetry }) {
  const [job, setJob] = useState(null)
  const [netError, setNetError] = useState(false)
  const doneRef = useRef(false)
  const cardRef = useRef(null)

  // the background particles gather around this card while the job runs
  useEffect(() => {
    particleField.setAnchor(cardRef.current)
    return () => {
      if (particleField.anchor === cardRef.current) particleField.setAnchor(null)
    }
  }, [])

  useEffect(() => {
    let alive = true
    let eventSource = null
    let pollTimer = null

    const token = localStorage.getItem('sm_token') || ''
    const apiBase = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')
    const streamUrl = `${apiBase}/api/presentation/status/stream?job_id=${encodeURIComponent(jobId)}&token=${encodeURIComponent(token)}`

    const handleUpdate = (j) => {
      if (!alive || !j) return
      setJob(j)
      setNetError(false)
      if (j.status === 'done' && !doneRef.current) {
        doneRef.current = true
        if (eventSource) eventSource.close()
        return onDone?.(j.result)
      }
      if (j.status === 'cancelled' && !doneRef.current) {
        doneRef.current = true
        if (eventSource) eventSource.close()
        return onCancelled?.(j)
      }
      if (j.status === 'failed' && !doneRef.current) {
        doneRef.current = true
        if (eventSource) eventSource.close()
        onFailed?.(j.error)
      }
    }

    const startPolling = () => {
      let failCount = 0
      const poll = async () => {
        try {
          const j = await api.jobStatus(jobId)
          if (!alive) return
          handleUpdate(j)
          if (j.status !== 'done' && j.status !== 'failed' && j.status !== 'cancelled') {
            pollTimer = setTimeout(poll, 1500)
          }
        } catch (err) {
          if (!alive) return
          failCount++
          if (err?.status === 404 || failCount > 24) {
            doneRef.current = true
            onFailed?.('Job completed or unavailable.')
            return
          }
          setNetError(true)
          pollTimer = setTimeout(poll, 2500)
        }
      }
      poll()
    }

    // Try Server-Sent Events (SSE) for instantaneous progress updates (credentials included for cookie auth)
    if (typeof EventSource !== 'undefined' && token) {
      try {
        eventSource = new EventSource(streamUrl, { withCredentials: true })
        eventSource.onmessage = (e) => {
          try {
            const data = JSON.parse(e.data)
            handleUpdate(data)
          } catch (err) {
            console.error('SSE parse error:', err)
          }
        }
        eventSource.onerror = () => {
          if (eventSource) {
            eventSource.close()
            eventSource = null
          }
          if (alive && !doneRef.current) {
            startPolling()
          }
        }
      } catch {
        startPolling()
      }
    } else {
      startPolling()
    }

    return () => {
      alive = false
      if (eventSource) eventSource.close()
      if (pollTimer) clearTimeout(pollTimer)
    }
  }, [jobId])

  const failed = job?.status === 'failed'
  const cancelled = job?.status === 'cancelled'
  const isEdit = (job?.kind || kind) === 'edit_presentation'
  const progress = Math.round(job?.progress ?? (isEdit ? 15 : 2))
  const running = !failed && !cancelled
  const log = job?.log || []

  // keep the growing card clear of the docked composer
  const steps = log.length
  useEffect(() => {
    cardRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [steps])
  return (
    <div ref={cardRef} className="glass-panel w-full max-w-xl scroll-mb-52 scroll-mt-28 space-y-4 p-5" role="status" aria-live="polite">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="text-base font-semibold text-[#F4E6D3]">
          {failed
            ? (isEdit ? 'The changes could not be applied' : 'The presentation could not be created')
            : cancelled
              ? (isEdit ? 'Editing cancelled' : 'Generation cancelled')
              : (isEdit ? 'Updating your presentation' : 'Creating your presentation')}
        </h2>
        {running && <span className="tabular text-sm text-[#9A9BA1]">{progress}%</span>}
      </div>

      <div
        className="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.08]"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress}
      >
        <motion.div
          className={`relative h-full rounded-full ${failed ? 'bg-red-500' : cancelled ? 'bg-white/30' : 'bg-[#F28C28]'}`}
          initial={false}
          animate={{ width: `${progress}%` }}
          transition={spring.gentle}
        >
          {running && <span className="progress-sheen absolute inset-0 rounded-full" />}
        </motion.div>
      </div>

      {netError && <p className="text-[13px] text-[#9A9BA1]">Connection problem. Retrying…</p>}

      <ul className="space-y-2 text-sm">
        <AnimatePresence initial={false}>
          {log.map((e, i) => (
            <motion.li
              key={`${i}-${e.label}`}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: duration.base, ease }}
              className="flex items-start gap-2.5"
            >
              {e.status === 'success' ? (
                <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-400" />
              ) : (
                <XCircle size={16} className="mt-0.5 shrink-0 text-[#9A9BA1]" />
              )}
              <span className={e.status === 'success' ? 'text-[#C9C4BB]' : 'text-[#9A9BA1]'}>
                {e.label}
                {e.status !== 'success' && ' (skipped)'}
              </span>
            </motion.li>
          ))}
        </AnimatePresence>
        {running && job && (
          <li className="flex items-center gap-2.5 text-[#F4E6D3]">
            <Loader2 size={16} className="shrink-0 animate-spin text-[#F28C28]" />
            <span>{isEdit ? 'Applying your changes' : log.length ? 'Working on the next step' : 'Starting'}</span>
          </li>
        )}
      </ul>
      {cancelled && (
        <div className="space-y-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-200">
          <div className="flex items-start gap-2">
            <AlertCircle size={16} className="mt-0.5 shrink-0 text-amber-400" />
            <span>{job?.result?.summary || job?.error || 'You stopped this.'}</span>
          </div>
          {onRetry && (
            <button
              onClick={onRetry}
              className="liquid-glass-btn cursor-pointer rounded-lg px-3 py-1.5 text-[13px] font-medium"
            >
              Retry
            </button>
          )}
        </div>
      )}
      {failed && (
        <div className="space-y-3 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">
          <div className="flex items-start gap-2">
            <AlertCircle size={16} className="mt-0.5 shrink-0 text-red-400" />
            <span>{job.error || 'Something went wrong.'}</span>
          </div>
          {onRetry && (
            <button
              onClick={onRetry}
              className="liquid-glass-btn cursor-pointer rounded-lg px-3 py-1.5 text-[13px] font-medium"
            >
              Retry
            </button>
          )}
        </div>
      )}
    </div>
  )
}
