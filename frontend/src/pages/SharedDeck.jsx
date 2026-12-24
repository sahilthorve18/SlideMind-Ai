import { useCallback, useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Maximize2, Minimize2 } from 'lucide-react'
import SlideView from '../components/SlideView'
import { api } from '../services/api'

const navButton =
  'flex h-11 w-11 cursor-pointer items-center justify-center rounded-full border border-white/[0.14] bg-white/[0.06] text-[#F4E6D3] transition-colors hover:bg-white/[0.12] disabled:cursor-not-allowed disabled:opacity-30'

function Message({ title, children }) {
  return (
    <div role="status" className="flex min-h-screen flex-col items-center justify-center bg-[#0E0F12] px-6 text-center text-[#F4E6D3]">
      <p className="text-base font-medium">{title}</p>
      {children && <p className="mt-2 max-w-sm text-sm text-[#9A9BA1]">{children}</p>}
    </div>
  )
}

/* The page behind a share link: slides only. One slide at a time on wide screens, a scrolling column on upright phones. */
export default function SharedDeck({ token }) {
  const [deck, setDeck] = useState(null)
  const [error, setError] = useState(null)
  const [slow, setSlow] = useState(false)
  const [idx, setIdx] = useState(0)
  const [upright, setUpright] = useState(() => window.matchMedia('(max-width: 640px) and (orientation: portrait)').matches)
  const [full, setFull] = useState(false)
  const touch = useRef(null)

  useEffect(() => {
    let alive = true
    const timer = setTimeout(() => setSlow(true), 4000)
    api
      .publicDeck(token)
      .then((d) => {
        if (!alive) return
        setDeck(d)
        document.title = d.title
      })
      .catch((e) => alive && setError(e))
      .finally(() => clearTimeout(timer))
    // private by default: keep the page out of search results
    const meta = document.createElement('meta')
    meta.name = 'robots'
    meta.content = 'noindex, nofollow'
    document.head.appendChild(meta)
    return () => {
      alive = false
      clearTimeout(timer)
      meta.remove()
    }
  }, [token])

  const count = deck?.slides.length || 0
  const go = useCallback((by) => setIdx((i) => Math.max(0, Math.min(count - 1, i + by))), [count])

  useEffect(() => {
    const media = window.matchMedia('(max-width: 640px) and (orientation: portrait)')
    const onMedia = () => setUpright(media.matches)
    const onFull = () => setFull(Boolean(document.fullscreenElement))
    const onKey = (e) => {
      if (e.key === ' ' && e.target.closest?.('button')) return
      const by = { ArrowRight: 1, PageDown: 1, ' ': 1, ArrowLeft: -1, PageUp: -1 }[e.key]
      if (!by) return
      e.preventDefault()
      go(by)
    }
    media.addEventListener('change', onMedia)
    document.addEventListener('fullscreenchange', onFull)
    window.addEventListener('keydown', onKey)
    return () => {
      media.removeEventListener('change', onMedia)
      document.removeEventListener('fullscreenchange', onFull)
      window.removeEventListener('keydown', onKey)
    }
  }, [go])

  if (error) {
    return <Message title={error.status === 404 ? 'This link does not work' : 'The presentation could not be opened'}>{error.message}</Message>
  }
  if (!deck) {
    return <Message title="Opening the presentation">{slow && 'The server is waking up. This can take about a minute.'}</Message>
  }
  if (!count) return <Message title={deck.title}>This presentation has no slides.</Message>

  const credit = (
    <a href="/" className="text-xs text-[#9A9BA1] transition-colors hover:text-[#F4E6D3]">
      Made with SlideMind
    </a>
  )

  if (upright) {
    return (
      <main className="min-h-screen bg-[#0E0F12] px-3 py-5 text-[#F4E6D3]">
        <h1 className="px-1 text-base font-semibold">{deck.title}</h1>
        <p className="mt-0.5 px-1 text-xs text-[#9A9BA1]">{count} slides. Turn your phone to see them larger.</p>
        <ol className="mt-4 space-y-3">
          {deck.slides.map((s, i) => (
            <li key={s.position} aria-label={`Slide ${i + 1}: ${s.title}`}>
              <SlideView slide={s} first={i === 0} />
            </li>
          ))}
        </ol>
        <footer className="mt-6 text-center">{credit}</footer>
      </main>
    )
  }

  const slide = deck.slides[idx]
  return (
    <main
      className="flex h-dvh flex-col bg-[#0E0F12] text-[#F4E6D3]"
      onTouchStart={(e) => {
        touch.current = e.touches[0].clientX
      }}
      onTouchEnd={(e) => {
        const moved = e.changedTouches[0].clientX - (touch.current ?? 0)
        if (touch.current !== null && Math.abs(moved) > 50) go(moved < 0 ? 1 : -1)
        touch.current = null
      }}
    >
      <h1 className="sr-only">{deck.title}</h1>
      <div className="flex min-h-0 flex-1 items-center justify-center p-3 sm:p-6">
        <div aria-live="polite" aria-label={`Slide ${idx + 1} of ${count}: ${slide.title}`} style={{ width: 'min(100%, calc((100dvh - 7.5rem) * 16 / 9))' }}>
          <SlideView key={slide.position} slide={slide} first={idx === 0} />
        </div>
      </div>
      <footer className="flex h-16 shrink-0 items-center justify-between gap-3 px-4 sm:px-6">
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{deck.title}</p>
          {credit}
        </div>
        <div className="flex items-center gap-2">
          <button type="button" className={navButton} disabled={idx === 0} onClick={() => go(-1)} aria-label="Previous slide">
            <ChevronLeft size={18} />
          </button>
          <span className="tabular min-w-14 text-center text-sm text-[#C9C4BB]">
            {idx + 1} / {count}
          </span>
          <button type="button" className={navButton} disabled={idx === count - 1} onClick={() => go(1)} aria-label="Next slide">
            <ChevronRight size={18} />
          </button>
        </div>
        <div className="flex flex-1 justify-end">
          {document.fullscreenEnabled && (
            <button
              type="button"
              className={navButton}
              aria-label={full ? 'Leave full screen' : 'Full screen'}
              onClick={() => (full ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => {})}
            >
              {full ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
            </button>
          )}
        </div>
      </footer>
    </main>
  )
}
