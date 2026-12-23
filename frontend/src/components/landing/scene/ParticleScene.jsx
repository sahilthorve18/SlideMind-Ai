import { useEffect, useRef } from 'react'
import { FRAG, VERT } from './shaders'
import { deck, globe, orbit, slide, words } from './shapes'

const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v))
const HOLD = 0.45 // share of each step during which the finished shape rests

function compile(gl, type, src) {
  const s = gl.createShader(type)
  gl.shaderSource(s, src)
  gl.compileShader(s)
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || 'shader failed')
  return s
}

export function canPlayScene() {
  if (typeof window === 'undefined') return false
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return false
  try {
    const gl = document.createElement('canvas').getContext('webgl')
    const ok = Boolean(gl) && gl.getParameter(gl.MAX_VERTEX_ATTRIBS) >= 6
    gl?.getExtension('WEBGL_lose_context')?.loseContext()
    return ok
  } catch {
    return false
  }
}

/**
 * The landing page's one continuous animation. The same particles orbit the hero,
 * then gather into each step of the film as `filmRef` scrolls through the viewport.
 * All motion runs in the vertex shader; JavaScript only updates a few uniforms.
 *
 * strength  overall brightness; turn it down behind text people are reading
 * busy      keeps the particles moving fast, for while a reply is on its way
 * insetLeft pixels covered on the left (the chat sidebar), so the scene centres on what is left
 */
export default function ParticleScene({ filmRef, onFail, strength = 1, busy = false, insetLeft = 0 }) {
  const canvasRef = useRef(null)
  const live = useRef(null)
  live.current = { strength, busy, insetLeft }
  const failRef = useRef(onFail)
  failRef.current = onFail

  useEffect(() => {
    const canvas = canvasRef.current
    const gl = canvas.getContext('webgl', { alpha: true, antialias: false, depth: false, powerPreference: 'high-performance' })
    if (!gl) {
      failRef.current?.()
      return undefined
    }

    const coarse = window.matchMedia('(pointer: coarse)').matches
    const lowPower = (navigator.hardwareConcurrency || 4) <= 4
    const count = coarse ? 7000 : lowPower ? 12000 : 20000
    let drawCount = count
    let prog
    try {
      prog = gl.createProgram()
      gl.attachShader(prog, compile(gl, gl.VERTEX_SHADER, VERT))
      gl.attachShader(prog, compile(gl, gl.FRAGMENT_SHADER, FRAG))
      gl.linkProgram(prog)
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog))
    } catch (err) {
      console.error('Landing scene could not start:', err)
      failRef.current?.()
      return undefined
    }
    gl.useProgram(prog)
    gl.disable(gl.DEPTH_TEST)
    gl.enable(gl.BLEND)
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)

    const buffers = {}
    const upload = (name, data) => {
      buffers[name] ||= gl.createBuffer()
      gl.bindBuffer(gl.ARRAY_BUFFER, buffers[name])
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW)
      const loc = gl.getAttribLocation(prog, name)
      gl.enableVertexAttribArray(loc)
      gl.vertexAttribPointer(loc, 4, gl.FLOAT, false, 0, 0)
    }
    const seeds = new Float32Array(count * 4)
    for (let i = 0; i < seeds.length; i++) seeds[i] = Math.random()
    upload('seed', seeds)
    upload('a0', orbit(count))
    upload('a1', words(count, 'your idea'))
    upload('a2', globe(count))
    upload('a3', slide(count))
    upload('a4', deck(count))

    let alive = true
    // the headline font may arrive after the first frame; redraw the words with it
    document.fonts?.load('italic 600 270px "Bodoni Moda"', 'your idea').then(() => {
      if (alive) upload('a1', words(count, 'your idea'))
    }).catch(() => {})

    const uniforms = {}
    const u = (name) => (uniforms[name] ??= gl.getUniformLocation(prog, name))

    let w = 1
    let h = 1
    let dpr = 1
    const resize = () => {
      w = canvas.clientWidth || 1
      h = canvas.clientHeight || 1
      dpr = Math.min(window.devicePixelRatio || 1, coarse || lowPower ? 1.5 : 1.75)
      canvas.width = Math.round(w * dpr)
      canvas.height = Math.round(h * dpr)
      gl.viewport(0, 0, canvas.width, canvas.height)
    }
    const ro = new ResizeObserver(resize)
    ro.observe(canvas)
    resize()

    const mouse = { x: 0, y: 0, tx: 0, ty: 0, on: 0, onTo: 0 }
    const wave = { x: 0, y: 0, at: -10 }
    let energy = 0
    let spin = 0
    let step = 0
    let raf = 0
    let last = 0
    let time = 0
    let intro = 0
    let glow = live.current.strength
    let inset = live.current.insetLeft
    let blank = false
    let frames = 0
    let slow = 0

    const toWorld = (e) => [((e.clientX / w) * 2 - 1) * 4 * (w / h), (1 - (e.clientY / h) * 2) * 4]

    const frame = (now) => {
      raf = requestAnimationFrame(frame)
      const raw = (now - last) / 1000
      const dt = Math.min(raw, 0.05)
      last = now
      time += dt
      const aspect = w / h
      const wide = aspect > 1

      // where the film is on screen decides which shape we are between
      const rect = filmRef.current?.getBoundingClientRect()
      let target = 0
      let exit = 0
      if (rect) {
        if (rect.top > 0) target = clamp(1 - rect.top / h)
        else {
          const along = clamp(-rect.top / Math.max(1, rect.height - h)) * 3.999
          const k = Math.floor(along)
          target = 1 + k + clamp((along - k - HOLD) / (1 - HOLD)) * (k < 3 ? 1 : 0)
        }
        exit = clamp((h - rect.bottom) / h)
      }
      step += (target - step) * (1 - Math.exp(-dt * 7))
      if (exit >= 1) {
        if (!blank) gl.clear(gl.COLOR_BUFFER_BIT)
        blank = true
        return
      }
      blank = false

      const damp = 1 - Math.exp(-dt * 9)
      mouse.x += (mouse.tx - mouse.x) * damp
      mouse.y += (mouse.ty - mouse.y) * damp
      mouse.on += (mouse.onTo - mouse.on) * damp
      energy *= Math.exp(-dt * 1.6)
      if (live.current.busy) energy = Math.max(energy, 0.7)
      glow += (live.current.strength - glow) * (1 - Math.exp(-dt * 3))
      inset += (live.current.insetLeft - inset) * (1 - Math.exp(-dt * 7))
      spin += dt * (0.1 + energy * 0.55)
      intro += (1 - intro) * (1 - Math.exp(-dt * 1.9))

      const inFilm = clamp(step)
      const ease = inFilm * inFilm * (3 - 2 * inFilm)
      const room = (w - inset) / h // width to height of the part nothing covers
      const shift = (inset / h) * 4
      const fit = wide ? Math.min((8 * room * 0.54) / 9.4, 1.12) : (8 * aspect * 0.94) / 9.4
      gl.uniform1f(u('uStep'), clamp(step, 0, 4))
      gl.uniform1f(u('uTime'), time)
      gl.uniform1f(u('uSpin'), spin)
      gl.uniform1f(u('uAspect'), aspect)
      gl.uniform1f(u('uDpr'), dpr)
      gl.uniform1f(u('uIntro'), intro)
      gl.uniform1f(u('uFit'), fit)
      gl.uniform1f(u('uEnergy'), energy)
      // a phone sees the ring more from above so it still wraps the headline
      gl.uniform2f(u('uRing'), wide ? Math.min(room * 3.1, 7.4) : 3.1, wide ? 0.5 : 1.12)
      gl.uniform2f(u('uOffset'), shift + (wide ? room * 4 * 0.4 * ease : 0), (wide ? 0 : -1.35 * ease) + exit * 8)
      gl.uniform2f(u('uTilt'), (mouse.x / (4 * aspect)) * 0.22 * mouse.on, (-mouse.y / 4) * 0.14 * mouse.on)
      gl.uniform3f(u('uMouse'), mouse.x, mouse.y, mouse.on)
      gl.uniform3f(u('uWave'), wave.x, wave.y, 1)
      gl.uniform1f(u('uWaveAge'), Math.min(time - wave.at, 10))
      gl.uniform1f(u('uAlpha'), intro * glow * (1 - exit * 0.7))
      gl.clear(gl.COLOR_BUFFER_BIT)
      gl.drawArrays(gl.POINTS, 0, drawCount)

      // shed particles on devices that cannot hold the frame rate
      frames++
      if (raw > 0.024 && raw < 0.5) slow++
      if (frames >= 90) {
        if (slow > 36) drawCount = Math.max(2500, Math.round(drawCount * 0.7))
        frames = slow = 0
      }
    }

    const start = () => {
      if (raf || document.hidden) return
      last = performance.now()
      raf = requestAnimationFrame(frame)
    }
    const stop = () => {
      cancelAnimationFrame(raf)
      raf = 0
    }
    const onMove = (e) => {
      ;[mouse.tx, mouse.ty] = toWorld(e)
      mouse.onTo = 1
    }
    const onDown = (e) => {
      ;[wave.x, wave.y] = toWorld(e)
      wave.at = time
      onMove(e)
    }
    const release = (e) => {
      if (e.type !== 'pointerup' || e.pointerType === 'touch') mouse.onTo = 0
    }
    const onInput = () => {
      energy = Math.min(1, energy + 0.16)
    }
    const onVisibility = () => (document.hidden ? stop() : start())
    const onLost = (e) => {
      e.preventDefault()
      stop()
      failRef.current?.()
    }

    window.addEventListener('pointermove', onMove, { passive: true })
    window.addEventListener('pointerdown', onDown, { passive: true })
    window.addEventListener('pointerup', release, { passive: true })
    window.addEventListener('pointercancel', release, { passive: true })
    document.documentElement.addEventListener('pointerleave', release)
    document.addEventListener('input', onInput)
    document.addEventListener('visibilitychange', onVisibility)
    canvas.addEventListener('webglcontextlost', onLost)
    start()

    return () => {
      alive = false
      stop()
      ro.disconnect()
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerdown', onDown)
      window.removeEventListener('pointerup', release)
      window.removeEventListener('pointercancel', release)
      document.documentElement.removeEventListener('pointerleave', release)
      document.removeEventListener('input', onInput)
      document.removeEventListener('visibilitychange', onVisibility)
      canvas.removeEventListener('webglcontextlost', onLost)
      Object.values(buffers).forEach((b) => gl.deleteBuffer(b))
      gl.deleteProgram(prog)
    }
  }, [filmRef])

  return <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 h-full w-full" />
}
