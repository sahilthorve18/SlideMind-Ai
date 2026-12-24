import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertCircle } from 'lucide-react'
import { duration, ease, spring } from '../motion/tokens'
import { particleField } from '../motion/particleField'
import { api } from '../services/api'

/* Checkbox that draws its own tick when a step completes */
function StepBox({ status }) {
  const done = status === 'done'
  const color = done ? '#34D399' : status === 'running' ? '#F28C28' : '#6B6D73'
  return (
    <svg viewBox="0 0 14 14" className="mt-[3px] h-3.5 w-3.5 shrink-0" aria-hidden="true">
      <rect
        x="1" y="1" width="12" height="12" rx="3.5"
        fill={color} fillOpacity={done ? 0.14 : 0}
        stroke={color} strokeWidth="1.4"
        className={status === 'running' ? 'step-pulse' : undefined}
      />
      {done && (
        <path
          className="step-draw" d="M 3.5 7.5 L 6 10 L 10.5 4.5" pathLength="1" strokeDasharray="1 1"
          fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"
        />
      )}
      {status === 'skipped' && (
        <path d="M 4.5 7 L 9.5 7" fill="none" stroke={color} strokeWidth="1.6" strokeLinecap="round" />
      )}
    </svg>
  )
}

export default function JobProgress({ jobId, kind, onDone, onFailed, onCancelled, onRetry, onReview }) {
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
      if (j.status === 'review' && !doneRef.current) {
        doneRef.current = true
        if (eventSource) eventSource.close()
        return onReview?.(j)
      }
      if (j.status === 'cancelled' && !doneRef.current) {
        doneRef.current = true
        if (eventSource) eventSource.close()
        return onCancelled?.(j)
      }
      if (j.status === 'failed' && !doneRef.current) {
        doneRef.current = true
        if (eventSource) eventSource.close()
        onFailed?.(j.error, j)
      }
    }

    const startPolling = () => {
      let failCount = 0
      const poll = async () => {
        try {
          const j = await api.jobStatus(jobId)
          if (!alive) return
          handleUpdate(j)
          if (!['done', 'failed', 'cancelled', 'review'].includes(j.status)) {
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
  const inStep = (e) => e.status === 'running' || e.status === 'repair'

  // keep the growing card clear of the docked composer
  const steps = log.length
  useEffect(() => {
    cardRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [steps, failed])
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
        {running && (
          <span className="tabular text-sm text-[#9A9BA1]">
            {log.length > 0 && `${log.length} steps · `}
            {progress}%
          </span>
        )}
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

      <ul className="text-sm">
        <AnimatePresence initial={false}>
          {log.map((e, i) => {
            const ok = e.status === 'success'
            const now = running && inStep(e)
            return (
              <motion.li
                key={`${i}-${e.label}`}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: now ? 1 : ok ? 0.7 : 0.55, y: 0 }}
                transition={{ duration: duration.base, ease }}
                className="flex items-start gap-2.5 py-1"
              >
                <StepBox status={ok ? 'done' : now ? 'running' : 'skipped'} />
                <span className="min-w-0 flex-1 text-[#C9C4BB]">{e.label}</span>
                {!ok && !now && <span className="shrink-0 text-xs text-[#9A9BA1]">skipped</span>}
              </motion.li>
            )
          })}
        </AnimatePresence>
        {running && job && !log.some(inStep) && (
          <li className="relative flex items-start gap-2.5 py-1 text-[#F4E6D3]">
            <StepBox status="running" />
            <span className="min-w-0 flex-1">
              {isEdit ? 'Applying your changes' : log.length ? 'Working on the next step' : 'Starting'}
            </span>
            <span className="step-underline" aria-hidden="true" />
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
