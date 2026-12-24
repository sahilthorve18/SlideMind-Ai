import { useEffect, useRef } from 'react'
import { particleField } from '../motion/particleField'

/* Amber, champagne, ivory: the brand palette, weighted toward the quiet tones */
const COLORS = [
  { rgb: '242,140,40', weight: 0.34 },
  { rgb: '223,163,109', weight: 0.36 },
  { rgb: '244,230,211', weight: 0.3 },
]

function pickColor() {
  let r = Math.random()
  for (const c of COLORS) {
    if ((r -= c.weight) <= 0) return c
  }
  return COLORS[0]
}

/* A soft dot rendered once per colour, then stamped with drawImage: far cheaper than arc() + shadows per frame */
function makeSprite(rgb) {
  const size = 64
  const c = document.createElement('canvas')
  c.width = c.height = size
  const g = c.getContext('2d')
  const grad = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
  grad.addColorStop(0, `rgba(${rgb},1)`)
  grad.addColorStop(0.18, `rgba(${rgb},0.85)`)
  grad.addColorStop(0.45, `rgba(${rgb},0.16)`)
  grad.addColorStop(1, `rgba(${rgb},0)`)
  g.fillStyle = grad
  g.fillRect(0, 0, size, size)
  return c
}

/* Points spaced evenly around a rounded frame just outside the given box */
function frameOutline(count, box) {
  const pad = 18
  const x0 = box.left - pad
  const y0 = box.top - pad
  const w = box.width + pad * 2
  const h = box.height + pad * 2
  const per = 2 * (w + h)
  const points = []
  for (let i = 0; i < count; i++) {
    let d = ((i + 0.5) / count) * per
    if (d < w) points.push([x0 + d, y0])
    else if ((d -= w) < h) points.push([x0 + w, y0 + d])
    else if ((d -= h) < w) points.push([x0 + w - d, y0 + h])
    else points.push([x0, y0 + h - (d - w)])
  }
  return points
}

/**
 * Background particle field.
 *
 * Each particle is a damped spring tied to a slowly wandering home point, so the
 * field always settles instead of drifting off. The cursor pushes near particles
 * away and pulls far ones in; depth also drives size, brightness and parallax.
 * While a deck is generated they gather into a frame around the progress card.
 * Density adapts to measured frame time, the loop stops when the tab is hidden,
 * and reduced-motion users get one still frame.
 */
export default function AmbientParticles() {
  const canvasRef = useRef(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    if (!ctx) return

    const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
    const coarse = window.matchMedia?.('(pointer: coarse)').matches ?? false
    const lowPower = (navigator.hardwareConcurrency || 4) <= 4 || (navigator.deviceMemory || 4) <= 4
    const sprites = COLORS.reduce((m, c) => ((m[c.rgb] = makeSprite(c.rgb)), m), {})

    let width = 0
    let height = 0
    let dpr = 1
    let particles = []
    let targets = null
    let mode = particleField.mode
    let fade = mode === 'ambient' ? 1 : 0.5
    let raf = 0
    let last = 0
    let slowFrames = 0
    let frames = 0

    const pointer = { x: -9999, y: -9999, active: false }
    let scrolled = window.scrollY
    const parallax = { x: 0, y: 0, tx: 0, ty: 0 }

    const budget = () => {
      const byArea = Math.round((width * height) / 21000)
      const cap = coarse ? 30 : lowPower ? 54 : 84
      return Math.max(16, Math.min(cap, byArea))
    }

    const spawn = () => {
      const z = 0.25 + Math.random() * 0.75 // 0 = far, 1 = near
      const x = Math.random() * width
      const y = Math.random() * height
      return {
        hx: x, hy: y, x, y, vx: 0, vy: 0, z,
        r: 0.7 + z * z * 2.1,
        alpha: 0.16 + z * 0.42,
        color: pickColor().rgb,
        phase: Math.random() * Math.PI * 2,
        drift: 6 + Math.random() * 16,
      }
    }

    const retarget = () => {
      const box = mode === 'assemble' ? particleField.anchor?.getBoundingClientRect() : null
      // only gather when the card is actually on screen; otherwise the field just stays quiet
      if (box && box.width > 0 && box.bottom > 0 && box.top < height) {
        targets = frameOutline(particles.length, box)
      } else {
        targets = null
        particles.length = Math.min(particles.length, budget())
      }
    }

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, lowPower ? 1 : 1.5)
      const w = window.innerWidth
      const h = window.innerHeight
      const sx = width ? w / width : 1
      const sy = height ? h / height : 1
      width = w
      height = h
      canvas.width = Math.round(w * dpr)
      canvas.height = Math.round(h * dpr)
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      for (const p of particles) {
        p.hx *= sx; p.hy *= sy; p.x *= sx; p.y *= sy
      }
      const want = budget()
      while (particles.length < want) particles.push(spawn())
      particles.length = Math.min(particles.length, want)
      retarget()
      if (reduceMotion) draw(0, 0)
    }

    const draw = (t, dt) => {
      ctx.clearRect(0, 0, width, height)
      if (mode === 'assemble' && frames % 4 === 0) retarget()
      const assembling = mode === 'assemble' && targets
      const fadeTo = mode === 'ambient' ? 1 : 0.5
      fade += (fadeTo - fade) * Math.min(1, dt * 3)
      parallax.x += (parallax.tx - parallax.x) * Math.min(1, dt * 4)
      parallax.y += (parallax.ty - parallax.y) * Math.min(1, dt * 4)

      // scrolling carries the field along, near particles more than far ones; what leaves one edge returns at the other
      const by = window.scrollY - scrolled
      scrolled = window.scrollY
      const carry = !assembling && Math.abs(by) < height ? by : 0

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i]
        if (carry) {
          let dy = -carry * p.z * 0.14
          if (p.hy + dy < -30) dy += height + 60
          else if (p.hy + dy > height + 30) dy -= height + 60
          p.hy += dy
          p.y += dy
        }
        let tx, ty, k, damp
        if (assembling) {
          tx = targets[i][0]
          ty = targets[i][1]
          k = 26
          damp = 7.5
        } else {
          tx = p.hx + Math.cos(t * 0.00021 + p.phase) * p.drift
          ty = p.hy + Math.sin(t * 0.00017 + p.phase * 1.7) * p.drift
          k = 5
          damp = 3.2
        }
        let ax = (tx - p.x) * k - p.vx * damp
        let ay = (ty - p.y) * k - p.vy * damp

        if (pointer.active && !assembling) {
          const dx = p.x - pointer.x
          const dy = p.y - pointer.y
          const d2 = dx * dx + dy * dy
          const R = 170
          if (d2 < R * R && d2 > 1) {
            const d = Math.sqrt(d2)
            const fall = 1 - d / R
            // near particles are pushed away, far ones are drawn in: the field parts around the cursor with depth
            const f = (p.z > 0.55 ? 1 : -0.45) * fall * fall * 900 * p.z
            ax += (dx / d) * f
            ay += (dy / d) * f
          }
        }

        p.vx += ax * dt
        p.vy += ay * dt
        p.x += p.vx * dt
        p.y += p.vy * dt

        const a = assembling ? Math.min(0.8, p.alpha + 0.3) : p.alpha * fade
        const s = p.r * 6
        const px = p.x + parallax.x * p.z
        const py = p.y + parallax.y * p.z
        ctx.globalAlpha = a
        ctx.drawImage(sprites[p.color], px - s / 2, py - s / 2, s, s)
      }
      ctx.globalAlpha = 1
    }

    const tick = (now) => {
      const dt = Math.min((now - last) / 1000, 0.05)
      last = now
      draw(now, dt)

      // Shed particles if this device cannot hold the frame rate
      frames++
      if (dt > 0.024) slowFrames++
      if (frames >= 90) {
        if (slowFrames > 36 && particles.length > 16) {
          particles.length = Math.max(16, Math.round(particles.length * 0.75))
          retarget()
        }
        frames = slowFrames = 0
      }
      raf = requestAnimationFrame(tick)
    }

    const start = () => {
      if (raf || reduceMotion || document.hidden) return
      last = performance.now()
      raf = requestAnimationFrame(tick)
    }
    const stop = () => {
      cancelAnimationFrame(raf)
      raf = 0
    }

    const onMove = (e) => {
      if (e.pointerType === 'touch') return
      pointer.x = e.clientX
      pointer.y = e.clientY
      pointer.active = true
      parallax.tx = (e.clientX / width - 0.5) * -14
      parallax.ty = (e.clientY / height - 0.5) * -14
    }
    const onLeave = () => {
      pointer.active = false
    }
    const onVisibility = () => (document.hidden ? stop() : start())

    const unsubscribe = particleField.subscribe((next) => {
      mode = next
      retarget()
      if (reduceMotion) {
        fade = mode === 'ambient' ? 1 : 0.5
        draw(0, 0)
      }
    })

    resize()
    if (reduceMotion) draw(0, 0)
    else start()

    window.addEventListener('resize', resize)
    window.addEventListener('pointermove', onMove, { passive: true })
    document.documentElement.addEventListener('pointerleave', onLeave)
    document.addEventListener('visibilitychange', onVisibility)

    return () => {
      stop()
      unsubscribe()
      window.removeEventListener('resize', resize)
      window.removeEventListener('pointermove', onMove)
      document.documentElement.removeEventListener('pointerleave', onLeave)
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [])

  return <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 h-full w-full" />
}
