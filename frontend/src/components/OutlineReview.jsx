import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowDown, ArrowUp, Loader2, Plus, X } from 'lucide-react'
import { duration, ease } from '../motion/tokens'
import { api } from '../services/api'

const MIN = 3
const MAX = 20
let nextId = 0
const row = (message = '', key = null) => ({ id: ++nextId, key, message })

const iconButton =
  'flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-lg text-[#9A9BA1] transition-colors hover:bg-white/[0.07] hover:text-[#F4E6D3] disabled:cursor-not-allowed disabled:opacity-30'

/* As tall as its text; runs on every render, so also while typing */
const grow = (el) => {
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${el.scrollHeight + 2}px`
}

/* The storyline, one takeaway sentence per slide, editable before any slide is written. */
export default function OutlineReview({ jobId, onBuild }) {
  const [state, setState] = useState('loading') // loading | review | used | gone
  const [title, setTitle] = useState('')
  const [rows, setRows] = useState([])
  const [working, setWorking] = useState(null) // 'build' | 'discard'
  const [error, setError] = useState(null)
  const focusRef = useRef(null)

  useEffect(() => {
    let alive = true
    api
      .jobStatus(jobId)
      .then((job) => {
        if (!alive) return
        if (job.status !== 'review' || !job.result?.outline) {
          setState(job.status === 'cancelled' ? 'gone' : 'used')
          return
        }
        setTitle(job.result.outline.deck_title)
        setRows(job.result.outline.slides.map((s) => row(s.message, s.key)))
        setState('review')
      })
      .catch(() => alive && setState('used'))
    return () => {
      alive = false
    }
  }, [jobId])

  if (state === 'loading' || state === 'used') return null
  if (state === 'gone') return <p className="mt-3 text-sm text-[#9A9BA1]">You discarded this outline.</p>

  const move = (i, by) =>
    setRows((list) => {
      const next = [...list]
      const [item] = next.splice(i, 1)
      next.splice(i + by, 0, item)
      return next
    })
  const add = () => {
    const item = row()
    focusRef.current = item.id
    // before the closing slide, which should stay last
    setRows((list) => [...list.slice(0, -1), item, ...list.slice(-1)])
  }
  const filled = rows.filter((r) => r.message.trim()).length

  const build = async () => {
    setWorking('build')
    setError(null)
    try {
      await api.buildFromOutline(jobId, {
        deck_title: title,
        slides: rows.map(({ key, message }) => ({ key, message })),
      })
      onBuild(jobId)
    } catch (e) {
      setError(e.message)
      setWorking(null)
    }
  }
  const discard = async () => {
    setWorking('discard')
    try {
      await api.cancelJob(jobId)
      setState('gone')
    } catch (e) {
      setError(e.message)
      setWorking(null)
    }
  }

  return (
    <section aria-label="Outline" className="glass-panel mt-4 w-full max-w-2xl p-4 sm:p-5">
      <label className="block">
        <span className="text-xs text-[#9A9BA1]">Deck title</span>
        <input
          value={title}
          maxLength={120}
          onChange={(e) => setTitle(e.target.value)}
          className="mt-1 w-full rounded-lg border border-white/[0.1] bg-white/[0.04] px-3 py-2 text-base font-semibold text-[#F4E6D3] focus:border-[#F28C28] focus:outline-none"
        />
      </label>

      <ol className="mt-4 space-y-1.5">
        <AnimatePresence initial={false}>
          {rows.map((r, i) => (
            <motion.li
              key={r.id}
              layout="position"
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: duration.base, ease }}
              className="flex flex-wrap items-start gap-x-2 rounded-xl border border-white/[0.07] bg-white/[0.02] p-2 sm:flex-nowrap"
            >
              <span className="tabular w-6 shrink-0 pt-2 text-right text-sm text-[#9A9BA1]">{i + 1}</span>
              <textarea
                ref={(el) => grow(el)}
                rows={1}
                value={r.message}
                maxLength={160}
                autoFocus={focusRef.current === r.id}
                aria-label={`Slide ${i + 1}: what it says`}
                placeholder="What should this slide say?"
                onChange={(e) => setRows((list) => list.map((x) => (x.id === r.id ? { ...x, message: e.target.value } : x)))}
                className="min-w-0 flex-[1_1_calc(100%-3rem)] resize-none overflow-hidden rounded-lg border border-transparent bg-transparent px-2 py-1.5 text-[15px] leading-snug text-[#F4E6D3] placeholder:text-[#9A9BA1] hover:border-white/[0.1] focus:border-[#F28C28] focus:outline-none sm:flex-1"
              />
              <span className="ml-auto flex">
                <button type="button" className={iconButton} disabled={i === 0} onClick={() => move(i, -1)} aria-label={`Move slide ${i + 1} up`}>
                  <ArrowUp size={16} />
                </button>
                <button type="button" className={iconButton} disabled={i === rows.length - 1} onClick={() => move(i, 1)} aria-label={`Move slide ${i + 1} down`}>
                  <ArrowDown size={16} />
                </button>
                <button
                  type="button"
                  className={iconButton}
                  disabled={rows.length <= MIN}
                  onClick={() => setRows((list) => list.filter((x) => x.id !== r.id))}
                  aria-label={`Remove slide ${i + 1}`}
                >
                  <X size={16} />
                </button>
              </span>
            </motion.li>
          ))}
        </AnimatePresence>
      </ol>

      {error && <p role="alert" className="mt-3 text-sm text-red-300">{error}</p>}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={build}
          disabled={Boolean(working) || filled < MIN}
          className="liquid-glass-btn-primary flex min-h-10 cursor-pointer items-center gap-2 rounded-full px-4 text-sm font-semibold text-[#101114] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {working === 'build' && <Loader2 size={14} className="animate-spin" />}
          Build {filled} slides
        </button>
        <button
          type="button"
          onClick={add}
          disabled={Boolean(working) || rows.length >= MAX}
          className="liquid-glass-btn flex min-h-10 cursor-pointer items-center gap-1.5 rounded-full px-4 text-sm font-medium text-[#F4E6D3] disabled:opacity-50"
        >
          <Plus size={15} />
          Add slide
        </button>
        <button
          type="button"
          onClick={discard}
          disabled={Boolean(working)}
          className="ml-auto min-h-10 cursor-pointer rounded-full px-3 text-sm text-[#9A9BA1] transition-colors hover:text-[#F4E6D3]"
        >
          Discard
        </button>
      </div>
    </section>
  )
}
