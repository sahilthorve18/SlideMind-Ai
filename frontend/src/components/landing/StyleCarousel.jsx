import { useEffect, useMemo, useRef, useState } from 'react'
import { useReducedMotion } from 'framer-motion'
import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react'
import ModernTemplateCard from '../ModernTemplateCard'
import Magnetic from '../../motion/Magnetic'

const TURN = Math.PI * 2
const CRUISE = TURN / 75 // one revolution every 75 seconds
const HOVER = 0.12 // share of that speed while the cursor rests on the ring
const MAX_FLING = 2.6 // radians per second

const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v))
const wrap = (a) => a - TURN * Math.round(a / TURN) // into -180..180 degrees

/**
 * A ring of deck styles that orbits a shared vertical axis. It turns on its own, can be dragged and flung,
 * and a click brings a card to the front.
 *
 * One time-based loop owns the angle and writes transform and opacity straight to the elements. React only
 * renders when a different card reaches the front. The loop stops off screen and in hidden tabs.
 */
export default function StyleCarousel({ items, onUse, onInspect }) {
  const reduced = useReducedMotion()
  const stageRef = useRef(null)
  const ring = useRef(null) // what the buttons and keys can ask of the loop
  const [front, setFront] = useState(0)
  const [paused, setPaused] = useState(false)
  const [auto, setAuto] = useState(true) // false once the visitor steers: then the name of the card is announced
  const actions = useRef({})
  actions.current = { onUse, onInspect }

  const cards = useMemo(
    () =>
      items.map((tmpl, i) => (
        <li key={tmpl.id} data-index={i} className="flow-card absolute left-1/2 top-0 h-full">
          <div className="flex h-full">
            <ModernTemplateCard tmpl={tmpl} onInspect={(t) => actions.current.onInspect?.(t)} onUse={(t) => actions.current.onUse?.(t)} />
          </div>
          <div data-shade className="pointer-events-none absolute inset-0 rounded-[1.25rem] bg-[#0E0F12]" />
        </li>
      )),
    [items],
  )

  useEffect(() => {
    const stage = stageRef.current
    const count = items.length
    const gap = TURN / count
    const els = [...stage.children].map((li) => ({
      li,
      inner: li.firstElementChild,
      shade: li.querySelector('[data-shade]'),
      shown: null,
      z: null,
      live: null,
    }))

    let angle = 0
    let speed = 0
    let goal = null // angle to glide to, or null while turning freely
    let radius = 1200
    let nearest = -1
    let raf = 0
    let last = 0
    let onScreen = false
    let holdUntil = 0
    let horizon = 0.4 // cosine of the angle where a card disappears round the side
    let horizonTo = horizon
    let frames = 0
    let slow = 0
    const is = { paused: false, hover: false, focus: false, press: false, drag: false, chosen: false }

    const measure = () => {
      // neighbours tuck slightly behind the front card, and the whole ring fits a laptop screen
      radius = (els[0].li.offsetWidth * (window.innerWidth < 640 ? 0.36 : 0.42)) / Math.sin(Math.PI / count)
    }

    const paint = () => {
      // the ring opens and rises as it scrolls in, and closes again on the way back
      const box = stage.parentElement.getBoundingClientRect()
      const seen = reduced ? 1 : clamp((window.innerHeight - box.top) / (window.innerHeight * 0.8))
      const open = 1 - (1 - seen) ** 3
      stage.style.transform = `translate3d(0, ${((1 - open) * 70).toFixed(2)}px, 0) scale(${(0.94 + open * 0.06).toFixed(4)})`
      stage.style.opacity = clamp(open * 1.25).toFixed(3)
      const r = radius * (0.74 + open * 0.26)

      let best = 0
      let bestCos = -2
      for (let i = 0; i < count; i++) {
        const el = els[i]
        const a = wrap(i * gap - angle)
        const cos = Math.cos(a)
        if (cos > bestCos) {
          bestCos = cos
          best = i
        }
        // Cards past the side of the ring sit behind the front ones, so they fade out and are not drawn until they
        // come round again. Drawing all of them took built-in laptop graphics from 60 down to 25 frames per second
        const shown = cos > horizon
        if (shown !== el.shown) el.li.style.visibility = (el.shown = shown) ? 'visible' : 'hidden'
        if (!shown) continue
        el.li.style.transform = `translate3d(${(Math.sin(a) * r).toFixed(2)}px, 0, ${((cos - 1) * r).toFixed(2)}px) rotateY(${a.toFixed(4)}rad)`
        el.li.style.opacity = clamp((cos - horizon) / 0.22).toFixed(3)
        const dim = clamp((1 - cos) * 1.25 - 0.015, 0, 0.74)
        el.shade.style.opacity = dim.toFixed(3)
        el.shade.style.visibility = dim ? 'inherit' : 'hidden'
        const z = Math.round(cos * 100) + 100
        if (z !== el.z) el.li.style.zIndex = el.z = z
      }
      if (best !== nearest) {
        nearest = best
        els.forEach((el, i) => {
          const live = i === best
          if (live === el.live) return
          el.live = live
          el.inner.inert = !live // only the front card can be used; the others are brought forward first
          el.li.toggleAttribute('data-front', live)
          if (live) el.li.removeAttribute('aria-hidden')
          else el.li.setAttribute('aria-hidden', 'true')
        })
        setFront(best)
      }
    }

    const frame = (now) => {
      raf = 0
      const raw = (now - last) / 1000
      const dt = Math.min(raw, 0.05)
      last = now
      // a device that cannot keep up gets a narrower ring: fewer cards, same motion
      frames++
      if (raw > 0.024 && raw < 0.5) slow++
      if (frames >= 90) {
        if (slow > 4) horizonTo = Math.min(0.66, horizonTo + 0.13)
        frames = slow = 0
      }
      horizon += (horizonTo - horizon) * (1 - Math.exp(-dt * 2))
      if (goal !== null) {
        // a critically damped spring: quick to leave, no overshoot
        speed += (-(angle - goal) * 42 - 13 * speed) * dt
        angle += speed * dt
        if (Math.abs(angle - goal) < 0.0006 && Math.abs(speed) < 0.004) {
          angle = goal
          goal = null
          speed = 0
        }
      } else if (!is.drag) {
        const still = is.paused || is.focus || is.press || is.chosen || now < holdUntil || reduced
        const target = still ? 0 : CRUISE * (is.hover ? HOVER : 1)
        const rate = is.press ? 14 : Math.abs(speed) > CRUISE * 2 ? 1.9 : 2.6 // flung: coast. Otherwise: ease to the new speed
        speed += (target - speed) * (1 - Math.exp(-dt * rate))
        angle += speed * dt
      }
      if (goal === null) angle %= TURN
      paint()
      // with reduced motion nothing moves on its own, so the loop only runs while something is settling
      if (!reduced || goal !== null || is.drag || Math.abs(speed) > 0.002) run()
    }
    const run = () => {
      if (!raf && onScreen && !document.hidden) raf = requestAnimationFrame(frame)
    }
    const wake = () => {
      if (raf) return
      last = performance.now()
      run()
    }
    const sleep = () => {
      cancelAnimationFrame(raf)
      raf = 0
    }

    const bring = (i, hold = 4000) => {
      const to = angle + wrap(i * gap - angle) // the short way round
      holdUntil = performance.now() + hold
      if (reduced) {
        angle = to
        speed = 0
        paint()
        return
      }
      goal = to
      wake()
    }
    let queued = null
    ring.current = {
      step(by) {
        const from = goal !== null && queued !== null ? queued : nearest
        queued = (from + by + count) % count
        setAuto(false)
        bring(queued)
      },
      pause(on) {
        is.paused = on
        if (!on) {
          holdUntil = 0
          is.chosen = false
        }
        wake()
      },
    }

    // --- dragging -------------------------------------------------------------------------------------------
    const pull = { id: null, x: 0, y: 0, angle: 0, trail: [], moved: false }
    const onDown = (e) => {
      if (e.button !== 0 || pull.id !== null) return
      goal = null
      Object.assign(pull, { id: e.pointerId, x: e.clientX, y: e.clientY, angle, trail: [[e.timeStamp, e.clientX]], moved: false })
      is.press = true
      wake()
    }
    const onMove = (e) => {
      if (e.pointerType !== 'touch') is.hover = true // the page can also scroll the ring under a resting cursor
      if (e.pointerId !== pull.id) return
      const dx = e.clientX - pull.x
      if (!is.drag) {
        if (Math.abs(dx) < 6 || Math.abs(dx) < Math.abs(e.clientY - pull.y)) return
        is.drag = pull.moved = true
        pull.x = e.clientX // start from here, so the ring does not jump by the threshold
        pull.angle = angle
        stage.setPointerCapture(e.pointerId)
        stage.setAttribute('data-dragging', '')
        setAuto(false)
        return
      }
      angle = pull.angle - dx / radius
      pull.trail.push([e.timeStamp, e.clientX])
      while (pull.trail.length > 2 && e.timeStamp - pull.trail[0][0] > 90) pull.trail.shift()
    }
    const onUp = (e) => {
      if (e.pointerId !== pull.id) return
      if (is.drag) {
        const [t0, x0] = pull.trail[0]
        const [t1, x1] = pull.trail[pull.trail.length - 1]
        // a hand that stopped before letting go does not throw
        const thrown = e.timeStamp - t1 < 60 && t1 > t0 ? (-(x1 - x0) / (t1 - t0)) * (1000 / radius) : 0
        speed = clamp(thrown, -MAX_FLING, MAX_FLING)
        if (reduced) speed = 0
        is.chosen = false
        holdUntil = 0
      }
      is.press = is.drag = false
      pull.id = null
      stage.removeAttribute('data-dragging')
      setTimeout(() => (pull.moved = false), 0)
      wake()
    }
    const onClick = (e) => {
      if (pull.moved) {
        // letting go after a drag must not press what is under the cursor
        e.preventDefault()
        e.stopPropagation()
        return
      }
      const li = e.target.closest?.('[data-index]')
      if (!li || Number(li.dataset.index) === nearest) return
      queued = Number(li.dataset.index)
      setAuto(false)
      is.chosen = is.hover // stays in front until the cursor leaves; on touch it waits a few seconds
      bring(queued)
    }

    const onEnter = (e) => {
      if (e.pointerType !== 'touch') is.hover = true
    }
    const onLeave = () => {
      is.hover = is.chosen = false
    }
    const onFocusIn = (e) => {
      is.focus = e.target.matches?.(':focus-visible') ?? false
    }
    const onFocusOut = () => {
      is.focus = false
      wake()
    }
    const noDrag = (e) => e.preventDefault()
    const onVisibility = () => (document.hidden ? sleep() : wake())

    const io = new IntersectionObserver(
      ([entry]) => {
        onScreen = entry.isIntersecting
        stage.toggleAttribute('data-live', onScreen)
        if (onScreen) wake()
        else sleep()
      },
      { rootMargin: '400px 0px' },
    )
    const ro = new ResizeObserver(() => {
      measure()
      paint()
    })
    measure()
    paint()
    io.observe(stage.parentElement)
    ro.observe(stage)

    const on = [
      ['pointerdown', onDown],
      ['pointermove', onMove],
      ['pointerup', onUp],
      ['pointercancel', onUp],
      ['pointerenter', onEnter],
      ['pointerleave', onLeave],
      ['focusin', onFocusIn],
      ['focusout', onFocusOut],
      ['dragstart', noDrag],
    ]
    on.forEach(([type, fn]) => stage.addEventListener(type, fn))
    stage.addEventListener('click', onClick, true)
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      sleep()
      io.disconnect()
      ro.disconnect()
      on.forEach(([type, fn]) => stage.removeEventListener(type, fn))
      stage.removeEventListener('click', onClick, true)
      document.removeEventListener('visibilitychange', onVisibility)
      ring.current = null
    }
  }, [items, reduced])

  const togglePause = () => {
    ring.current?.pause(!paused)
    setPaused(!paused)
  }
  const onKeyDown = (e) => {
    const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key]
    if (by) {
      // the card that has focus is about to move away: keep focus on the ring
      if (stageRef.current.contains(document.activeElement)) stageRef.current.focus({ preventScroll: true })
      ring.current?.step(by)
    } else if (e.key === ' ' && e.target === stageRef.current) togglePause()
    else return
    e.preventDefault()
  }

  const round = 'liquid-glass-pill grid h-11 w-11 cursor-pointer place-items-center rounded-full'

  return (
    <div role="group" aria-roledescription="carousel" aria-label="Deck styles" onKeyDown={onKeyDown}>
      <div className="relative h-[400px] sm:h-[440px]">
        <ul
          ref={stageRef}
          tabIndex={0}
          aria-label="Deck styles. Use the left and right arrow keys to turn the ring, and space to pause it."
          className="flow-ring absolute inset-0 select-none"
        >
          {cards}
        </ul>
      </div>
      <div className="relative mt-6 flex items-center justify-center gap-1.5 sm:gap-4">
        <Magnetic strength={0.2}>
          <button type="button" className={round} aria-label="Previous style" onClick={() => ring.current?.step(-1)}>
            <ChevronLeft size={18} aria-hidden="true" />
          </button>
        </Magnetic>
        <p className="tabular w-[12.25rem] whitespace-nowrap text-center text-[13px] sm:w-[13rem] sm:text-sm text-[#C9C4BB]" aria-live={auto ? 'off' : 'polite'}>
          {items[front].name}
          <span className="ml-2 text-[#9A9BA1]">{front + 1} / {items.length}</span>
        </p>
        <Magnetic strength={0.2}>
          <button type="button" className={round} aria-label="Next style" onClick={() => ring.current?.step(1)}>
            <ChevronRight size={18} aria-hidden="true" />
          </button>
        </Magnetic>
        {!reduced && (
          <button
            type="button"
            onClick={togglePause}
            aria-label={paused ? 'Resume the rotation' : 'Pause the rotation'}
            className="grid h-11 w-11 cursor-pointer place-items-center rounded-full text-[#9A9BA1] transition-colors hover:bg-white/[0.06] hover:text-[#F4E6D3]"
          >
            {paused ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}
          </button>
        )}
      </div>
    </div>
  )
}
