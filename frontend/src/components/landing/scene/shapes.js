/*
 * Point clouds for the landing scene. Every builder fills a Float32Array with
 * [x, y, z, accent] per particle, where accent (0..1) is how amber the point is.
 * Points are sampled at random so any prefix of the array is still the whole shape,
 * which lets the renderer draw fewer particles on slow devices.
 */
const rand = (a = 1, b) => (b === undefined ? Math.random() * a : a + Math.random() * (b - a))
const gauss = () => (Math.random() + Math.random() + Math.random() - 1.5) / 1.5

function fill(count, sample) {
  const out = new Float32Array(count * 4)
  for (let i = 0; i < count; i++) out.set(sample(i), i * 4)
  return out
}

/* Loose thoughts: a wide orbiting ring, dense inside and frayed at the rim. Unit radius ~1. */
export const orbit = (count) =>
  fill(count, () => {
    const a = rand(Math.PI * 2)
    const r = 0.84 + Math.pow(Math.random(), 2.2) * 0.75
    const arm = Math.sin(a * 2 + r * 5)
    return [Math.cos(a) * r, gauss() * (0.05 + (r - 0.8) * 0.16) + arm * 0.02, Math.sin(a) * r, Math.random() < 0.3 + arm * 0.18 ? 1 : 0]
  })

/* Words, sampled from text drawn on an offscreen canvas */
export function words(count, text) {
  const w = 1200
  const h = 420
  const c = document.createElement('canvas')
  c.width = w
  c.height = h
  const g = c.getContext('2d', { willReadFrequently: true })
  g.font = 'italic 600 270px "Bodoni Moda", Georgia, serif'
  g.textAlign = 'center'
  g.textBaseline = 'middle'
  g.fillText(text, w / 2, h / 2, w - 40)
  const data = g.getImageData(0, 0, w, h).data
  const hits = []
  for (let y = 0; y < h; y += 2) for (let x = 0; x < w; x += 2) if (data[(y * w + x) * 4 + 3] > 120) hits.push(x, y)
  if (!hits.length) return orbit(count)
  return fill(count, () => {
    const k = Math.floor(rand(hits.length / 2)) * 2
    const x = (hits[k] + rand(2)) / w - 0.5
    const y = 0.5 - (hits[k + 1] + rand(2)) / h
    return [x * 9.6, y * 3.36, gauss() * 0.12, x > 0.02 && Math.random() < 0.75 ? 1 : 0]
  })
}

/* Sources: a globe of nodes joined by arcs that lift off its surface */
export function globe(count) {
  const R = 2.5
  const nodes = Array.from({ length: 30 }, (_, i) => {
    const y = 1 - (2 * (i + 0.5)) / 30
    const a = i * 2.39996
    const r = Math.sqrt(1 - y * y)
    return [Math.cos(a) * r, y, Math.sin(a) * r]
  })
  const links = nodes.map((n, i) => [n, nodes[(i + 5) % 30]]).concat(nodes.map((n, i) => [n, nodes[(i + 8) % 30]]))
  return fill(count, () => {
    const pick = Math.random()
    if (pick < 0.32) {
      const y = rand(-1, 1)
      const a = rand(Math.PI * 2)
      const r = Math.sqrt(1 - y * y)
      return [Math.cos(a) * r * R, y * R, Math.sin(a) * r * R, 0]
    }
    if (pick < 0.52) {
      const n = nodes[Math.floor(rand(30))]
      return [n[0] * R + gauss() * 0.13, n[1] * R + gauss() * 0.13, n[2] * R + gauss() * 0.13, 1]
    }
    const [a, b] = links[Math.floor(rand(links.length))]
    const t = Math.random()
    const v = [0, 1, 2].map((k) => a[k] * (1 - t) + b[k] * t)
    const len = Math.hypot(...v) || 1
    const lift = R * (1 + Math.sin(t * Math.PI) * 0.22)
    return [(v[0] / len) * lift, (v[1] / len) * lift, (v[2] / len) * lift, t < 0.5 ? 0.7 : 0]
  })
}

/* Slide layouts as weighted boxes: [x, y, w, h, accent, weight] on an 8 x 4.5 slide */
const LAYOUTS = {
  chart: [
    [-3.4, 1.45, 0.9, 0.12, 1, 3], [-3.4, 0.85, 3.6, 0.34, 0, 11], [-3.4, 0.4, 2.4, 0.16, 0, 5],
    [-3.4, -0.35, 2.3, 0.1, 0, 3], [-3.4, -0.75, 2.6, 0.1, 0, 3], [-3.4, -1.15, 1.9, 0.1, 0, 3],
    [0.75, -1.6, 0.5, 0.95, 0, 7], [1.5, -1.6, 0.5, 1.55, 0, 10], [2.25, -1.6, 0.5, 1.2, 0, 8], [3.0, -1.6, 0.5, 2.7, 1, 19],
  ],
  title: [[-3.4, 0.9, 0.9, 0.12, 1, 3], [-3.4, 0, 5.4, 0.55, 0, 22], [-3.4, -0.8, 3.8, 0.55, 0, 16], [-3.4, -1.5, 2.2, 0.12, 0, 4]],
  split: [[-3.4, 1.1, 2.8, 0.3, 0, 8], [-3.4, 0.4, 2.6, 0.1, 0, 3], [-3.4, 0, 2.9, 0.1, 0, 3], [-3.4, -0.4, 2.2, 0.1, 0, 3], [0.4, -1.7, 3.1, 3.3, 0.35, 24]],
  cards: [[-3.4, 1.2, 3, 0.3, 0, 8], [-3.4, -1.6, 2.1, 2.2, 0, 14], [-1.05, -1.6, 2.1, 2.2, 1, 14], [1.3, -1.6, 2.1, 2.2, 0, 14]],
  stat: [[-3.4, 1.2, 2, 0.25, 0, 6], [-3.4, -0.7, 1.1, 1.4, 1, 14], [-2, -0.7, 1.1, 1.4, 1, 14], [0.4, 0.4, 3, 0.12, 0, 4], [0.4, 0, 2.6, 0.12, 0, 4], [0.4, -0.4, 2.9, 0.12, 0, 4]],
}

function slidePoint(boxes) {
  if (Math.random() < 0.3) {
    // rim
    const d = rand(25)
    const j = gauss() * 0.02
    if (d < 8) return [d - 4, 2.25 + j, 0, 0.6]
    if (d < 16) return [d - 12, -2.25 + j, 0, 0.6]
    if (d < 20.5) return [-4 + j, d - 18.25, 0, 0.6]
    return [4 + j, d - 22.75, 0, 0.6]
  }
  const total = boxes.reduce((s, b) => s + b[5], 0)
  let r = rand(total)
  const b = boxes.find((x) => (r -= x[5]) <= 0) || boxes[0]
  return [b[0] + rand(b[2]), b[1] + rand(b[3]), 0.05, b[4]]
}

/* One designed slide, with its content floating slightly above the page */
export const slide = (count) =>
  fill(count, () => {
    const p = slidePoint(LAYOUTS.chart)
    return [p[0], p[1], p[2] * 7 + gauss() * 0.03, p[3]]
  })

/* Where a point on fan slide `off` (-2..2) ends up in space */
function fan(off, px, py, pz) {
  const k = off === 0 ? 0.62 : 0.5
  const roll = -off * 0.12
  const yaw = -off * 0.26
  const rx = px * k * Math.cos(roll) - py * k * Math.sin(roll)
  const ry = px * k * Math.sin(roll) + py * k * Math.cos(roll)
  return [
    rx * Math.cos(yaw) + off * 1.75,
    ry - off * off * 0.17,
    -rx * Math.sin(yaw) - Math.abs(off) * 1.1 + pz * 2,
  ]
}

/* True when a slide nearer the viewer covers this point, judged on the fan's projected corners */
function covered(off, [x, y, z]) {
  const see = (p) => [(p[0] * 12) / (12 - p[2]), (p[1] * 12) / (12 - p[2])]
  const [sx, sy] = see([x, y, z])
  for (let o = off - Math.sign(off); ; o -= Math.sign(off)) {
    const c = [[-4, -2.25], [4, -2.25], [4, 2.25], [-4, 2.25]].map(([a, b]) => see(fan(o, a, b, 0)))
    if (c.every((p, i) => {
      const n = c[(i + 1) % 4]
      return (n[0] - p[0]) * (sy - p[1]) - (n[1] - p[1]) * (sx - p[0]) > 0
    })) return true
    if (o === 0) return false
  }
}

/* The finished deck: five slides fanned out in depth */
export function deck(count) {
  const order = ['cards', 'split', 'chart', 'stat', 'title']
  return fill(count, () => {
    for (;;) {
      const off = Math.random() < 0.3 ? 0 : Math.floor(rand(5)) - 2
      const [px, py, pz, accent] = slidePoint(LAYOUTS[order[off + 2]])
      const p = fan(off, px, py, pz)
      if (off !== 0 && covered(off, p)) continue
      return [p[0], p[1], p[2] + gauss() * 0.02, off === 0 ? accent : accent * 0.55]
    }
  })
}
