import { useState, useRef } from 'react'
import { Eye, Zap, ArrowRight, Sparkles } from 'lucide-react'

/**
 * ModernTemplateCard: Renders an authentically distinct, highly polished 16:9 visual preview
 * for each individual design system. Includes a luxury 3D interactive spotlight, ambient halo bloom,
 * specular gleam sweep, and floating frosted action capsule on hover.
 */
export default function ModernTemplateCard({ tmpl, onInspect, onUse }) {
  const [mousePos, setMousePos] = useState({ x: 0, y: 0, tiltX: 0, tiltY: 0, isHovered: false })
  const cardRef = useRef(null)

  const handleMouseMove = (e) => {
    if (!cardRef.current) return
    const rect = cardRef.current.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top
    const centerX = rect.width / 2
    const centerY = rect.height / 2
    // Smooth micro tilt: max 3.5 degrees
    const tiltX = Math.max(-3.5, Math.min(3.5, ((y - centerY) / centerY) * -3.5))
    const tiltY = Math.max(-3.5, Math.min(3.5, ((x - centerX) / centerX) * 3.5))
    setMousePos({ x, y, tiltX, tiltY, isHovered: true })
  }

  const handleMouseLeave = () => {
    setMousePos({ x: 0, y: 0, tiltX: 0, tiltY: 0, isHovered: false })
  }
  // Render bespoke 16:9 canvas per design system
  const renderBespokeCanvas = () => {
    switch (tmpl.id) {
      // 0a. Editorial Luxury: Warm Cream Paper, Italic Terracotta Pill & Arch Window
      case 'editorial_luxury':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3.5 select-none grid grid-cols-12 gap-2.5 items-center overflow-hidden bg-[#faf6f0] border border-[#e5d7c6] text-[#143a2f]">
            <div className="col-span-7 flex flex-col justify-center space-y-1.5">
              <span className="text-[7px] font-bold tracking-[0.2em] uppercase text-[#c4623c]">
                BRAND STRATEGY
              </span>
              <h4
                className="text-sm font-semibold leading-[1.08] tracking-tight text-[#143a2f]"
                style={{ fontFamily: "'Playfair Display', Georgia, serif" }}
              >
                Design That
                <br />
                <span className="inline-block italic bg-[#e6af8b] px-1.5 py-0.5 rounded-full mr-1">
                  Moves
                </span>
                People
              </h4>
              <div className="space-y-0.5 text-[7px] text-[#2c3e35] pt-0.5" style={{ fontFamily: "'DM Sans', sans-serif" }}>
                <div>• Crafting stories that resonate emotionally</div>
                <div>• Purposeful design with calm whitespace</div>
              </div>
            </div>
            <div className="col-span-5 relative h-full flex items-center justify-center">
              <div className="w-[82%] h-[92%] rounded-t-full overflow-hidden shadow-md bg-gradient-to-b from-[#d9c3a8] via-[#b89a78] to-[#8c6e4e] relative">
                <div className="absolute inset-x-3 bottom-0 h-[72%] rounded-t-full bg-[#efe4d4]/45 border-t border-white/40" />
              </div>
              <span className="absolute bottom-0 right-0 px-2 py-0.5 rounded-full bg-[#c4623c] text-[#fffdf9] text-[6.5px] font-bold tracking-wider shadow">
                01 / VISION
              </span>
            </div>
          </div>
        )

      // 0b. Bold Dark Tech: Midnight Navy Mesh, Gradient Headline, Frosted KPIs & Diagonal Frame
      case 'bold_dark_tech':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3 select-none grid grid-cols-12 gap-2 items-center overflow-hidden bg-[#080d1f] border border-[#23335c]">
            <div className="pointer-events-none absolute -top-8 -right-6 w-28 h-28 rounded-full bg-gradient-to-br from-[#22f2ff]/40 to-[#a855f7]/40 blur-2xl" />
            <span
              className="pointer-events-none absolute top-0 left-2 text-3xl font-extrabold leading-none text-transparent"
              style={{ WebkitTextStroke: '1px rgba(56,189,248,0.28)', fontFamily: "'Syne', sans-serif" }}
            >
              03
            </span>
            <div className="col-span-7 relative z-10 space-y-1.5">
              <h4
                className="text-xs font-extrabold leading-[1.08] text-white"
                style={{ fontFamily: "'Syne', sans-serif" }}
              >
                Scale Without
                <br />
                <span className="bg-gradient-to-r from-[#22f2ff] to-[#a855f7] bg-clip-text text-transparent">
                  Limits
                </span>
              </h4>
              <div className="grid grid-cols-3 gap-1 pt-0.5">
                {[
                  ['3.8x', 'Velocity'],
                  ['94%', 'Auto'],
                  ['12s', 'Sync'],
                ].map(([v, l]) => (
                  <div
                    key={v}
                    className="rounded-md bg-white/[0.06] border border-cyan-400/30 p-1 text-center backdrop-blur-sm"
                  >
                    <div className="text-[9px] font-extrabold text-[#22f2ff]">{v}</div>
                    <div className="text-[6px] text-slate-300">{l}</div>
                  </div>
                ))}
              </div>
            </div>
            <div className="col-span-5 relative z-10 h-[88%] flex items-center justify-end">
              <div
                className="w-full h-full p-[1.5px] bg-gradient-to-br from-[#22f2ff] to-[#a855f7]"
                style={{ clipPath: 'polygon(34% 0%, 100% 0%, 100% 76%, 68% 100%, 0% 100%, 0% 24%)' }}
              >
                <div
                  className="w-full h-full bg-gradient-to-br from-[#162344] via-[#1f2950] to-[#0b132b] flex items-center justify-center"
                  style={{ clipPath: 'polygon(34% 0%, 100% 0%, 100% 76%, 68% 100%, 0% 100%, 0% 24%)' }}
                >
                  <div className="w-10 h-6 rounded border border-cyan-300/40 bg-cyan-400/10" />
                </div>
              </div>
            </div>
          </div>
        )

      // 0c. Vibrant Retro-Modern: Coral/Cream Split, Fraunces Serif, Script Note, Blob & Polaroid
      case 'vibrant_retro_modern':
        return (
          <div className="relative aspect-video w-full rounded-xl select-none grid grid-cols-2 overflow-hidden border border-[#ebd9c3]">
            <div className="bg-[#ce5a3c] p-3 flex flex-col justify-center relative">
              <h4
                className="text-sm font-black leading-[0.98] text-[#fdf8ec]"
                style={{ fontFamily: "'Fraunces', Georgia, serif" }}
              >
                Tell
                <br />
                Stories
                <br />
                That Stick
              </h4>
              <span
                className="mt-1 text-[10px] text-[#ebb63e] -rotate-6 inline-block"
                style={{ fontFamily: "'Caveat', cursive" }}
              >
                Built for Creators ↗
              </span>
            </div>
            <div className="bg-[#faf5e8] relative flex items-center justify-center p-2">
              <div className="w-20 h-20 rounded-[44%_56%_58%_42%/46%_42%_58%_54%] bg-gradient-to-br from-[#d98a5f] to-[#7a523c] -translate-x-2 -translate-y-1 shadow-inner" />
              <div className="absolute right-2.5 bottom-2.5 w-14 bg-white p-1 pb-3 rotate-6 shadow-md">
                <div className="w-full h-10 bg-gradient-to-tr from-[#3b2f2f] to-[#a87c5c]" />
                <span className="absolute -top-2 -right-2 px-1.5 py-0.5 rounded-full bg-[#e4a832] text-white text-[5.5px] font-extrabold">
                  ● LIVE
                </span>
              </div>
            </div>
          </div>
        )

      // 0d. Organic Botanical: Sage Paper, Terracotta Accent & Organic Pebble
      case 'organic_botanical':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3.5 select-none grid grid-cols-12 gap-2.5 items-center overflow-hidden bg-[#eef2ec] border border-[#cdd9c8] text-[#1d3b2a]">
            <div className="col-span-7 flex flex-col justify-center space-y-1.5">
              <span className="inline-block w-fit px-1.5 py-0.5 rounded-full bg-[#dce6d8] text-[6.5px] font-bold tracking-[0.16em] uppercase text-[#1d3b2a]">
                ESG 2026
              </span>
              <h4
                className="text-sm font-semibold leading-[1.08] tracking-tight text-[#1d3b2a]"
                style={{ fontFamily: "'Playfair Display', Georgia, serif" }}
              >
                Organic
                <br />
                Botanical
              </h4>
              <div className="h-[1.5px] w-8 bg-[#c86d4b]" />
              <div className="flex items-center gap-1 pt-0.5">
                <span className="w-2 h-2 rounded-full bg-[#1d3b2a]" />
                <span className="w-2 h-2 rounded-full bg-[#c86d4b]" />
                <span className="w-2 h-2 rounded-full bg-[#7c9a82]" />
              </div>
            </div>
            <div className="col-span-5 h-full flex items-center justify-center">
              <div className="w-20 h-20 rounded-[46%_54%_52%_48%/42%_48%_52%_58%] bg-gradient-to-br from-[#1d3b2a] via-[#345c44] to-[#7c9a82] relative overflow-hidden shadow-inner">
                <div className="absolute inset-0 border-r-2 border-[#c86d4b]/60 translate-x-4 rotate-12" />
              </div>
            </div>
          </div>
        )

      // 0e. Pastel Bento: Soft Tinted Bento Tiles with Cobalt & Coral
      case 'pastel_bento':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3 select-none flex flex-col gap-1.5 overflow-hidden bg-[#fafbff] border border-[#dbe4ff] text-[#1e2959]">
            <div className="grid grid-cols-12 gap-1.5 flex-1">
              <div className="col-span-7 rounded-lg bg-[#e8eeff] p-2.5 flex flex-col justify-between">
                <span className="text-[6px] font-bold uppercase tracking-wider text-[#3b5bdb]">STUDIO</span>
                <h4
                  className="text-[13px] font-extrabold leading-[1.05] text-[#1e2959]"
                  style={{ fontFamily: "'Plus Jakarta Sans', 'DM Sans', sans-serif" }}
                >
                  Pastel
                  <br />
                  <span className="text-[#3b5bdb]">Bento</span>
                </h4>
              </div>
              <div className="col-span-5 rounded-xl bg-[#ffe6e2] flex items-center justify-center relative">
                <div className="w-8 h-8 rounded-full bg-[#ff6b6b]" />
                <div className="w-3.5 h-3.5 rounded-full bg-[#ffd166] -ml-2 -mt-5" />
              </div>
            </div>
            <div className="h-5 rounded-lg bg-[#fff3d6] px-2.5 flex items-center justify-between">
              <div className="h-1.5 w-16 rounded-full bg-[#3b5bdb]/35" />
              <div className="flex gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-[#3b5bdb]" />
                <span className="w-1.5 h-1.5 rounded-full bg-[#ff6b6b]" />
              </div>
            </div>
          </div>
        )

      // 0f. Aurora SaaS: Crisp Light-Mode Indigo-Cyan Product Launch
      case 'aurora_saas':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3.5 select-none grid grid-cols-12 gap-2.5 items-center overflow-hidden bg-[#f9fafb] border border-[#e0e7ff] text-[#0f172a]">
            <div className="pointer-events-none absolute -top-8 -right-8 w-28 h-28 rounded-full bg-[#6366f1]/20 blur-xl" />
            <div className="col-span-7 flex flex-col justify-center space-y-1.5 relative z-10">
              <span className="inline-block w-fit px-1.5 py-0.5 rounded-full text-[6px] font-bold tracking-wider uppercase text-white bg-gradient-to-r from-[#4f46e5] to-[#06b6d4]">
                AI LAUNCH
              </span>
              <h4
                className="text-sm font-bold leading-[1.08] tracking-tight text-[#0f172a]"
                style={{ fontFamily: "'Space Grotesk', Inter, sans-serif" }}
              >
                Aurora
                <br />
                <span className="text-[#4f46e5]">SaaS Light</span>
              </h4>
              <div className="flex items-center gap-1 pt-0.5">
                <span className="w-2 h-2 rounded-full bg-[#4f46e5]" />
                <span className="w-2 h-2 rounded-full bg-[#06b6d4]" />
                <span className="w-2 h-2 rounded-full bg-[#0f172a]" />
              </div>
            </div>
            <div className="col-span-5 relative z-10 rounded-xl bg-white border border-[#c7d2fe] p-2 shadow-sm space-y-1.5">
              <div className="h-7 rounded-md bg-gradient-to-br from-[#4f46e5] to-[#06b6d4]" />
              <div className="h-1.5 w-3/4 rounded-full bg-[#cbd5e1]" />
              <div className="h-1.5 w-full rounded-full bg-[#e2e8f0]" />
            </div>
          </div>
        )

      // 0g. Broadsheet Press: Newsprint Masthead & Crimson Editorial Accent
      case 'broadsheet_press':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3.5 select-none flex flex-col justify-between overflow-hidden bg-[#f5f2ea] border border-[#d6cfc0] text-[#141414]">
            <div>
              <div className="border-t-2 border-[#141414] pt-[2px] border-b border-[#141414]/60 pb-1 flex items-center justify-between">
                <span className="text-[6px] font-mono font-bold tracking-widest uppercase text-[#b91c1c]">
                  SPECIAL REPORT · NO. 04
                </span>
              </div>
              <h4
                className="mt-1.5 text-sm font-bold leading-tight text-[#141414]"
                style={{ fontFamily: "'Playfair Display', Georgia, serif" }}
              >
                Broadsheet Press
              </h4>
            </div>
            <div className="grid grid-cols-12 gap-2 items-center pt-1 border-t border-[#d6cfc0]">
              <div className="col-span-5 h-10 bg-[#e5decb] border border-[#cfc6b2]" />
              <div className="col-span-7 space-y-1">
                <div className="h-1.5 w-full bg-[#141414]" />
                <div className="h-1 w-5/6 bg-[#6b665c]" />
                <div className="h-1 w-4/6 bg-[#b91c1c]" />
              </div>
            </div>
          </div>
        )

      // 0h. Espresso & Chrome: Dark Roasted Espresso, Caramel & Hairlines
      case 'espresso_chrome':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3.5 select-none flex flex-col justify-between overflow-hidden bg-[#1c1613] border border-[#42352e] text-[#f2ece6]">
            <div className="flex items-center justify-between border-b border-[#e6dfd8]/25 pb-1">
              <span className="text-[6px] font-mono tracking-[0.2em] uppercase text-[#c87d4b]">
                ATELIER NO. 09
              </span>
              <span className="w-1.5 h-1.5 rounded-full bg-[#c87d4b]" />
            </div>
            <div className="grid grid-cols-12 gap-2 items-center my-1">
              <div className="col-span-7">
                <h4
                  className="text-sm font-semibold leading-[1.08] text-[#f2ece6]"
                  style={{ fontFamily: "'Playfair Display', Georgia, serif" }}
                >
                  Espresso &amp;
                  <br />
                  <span className="text-[#c87d4b]">Chrome</span>
                </h4>
              </div>
              <div className="col-span-5 h-12 rounded-xl bg-[#29201c] border border-[#c87d4b]/60 flex items-center justify-center">
                <div className="w-6 h-6 rounded-full bg-[#c87d4b]/80" />
              </div>
            </div>
            <div className="border-t border-[#e6dfd8]/25 pt-1 flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-[#e6dfd8]" />
              <span className="w-1.5 h-1.5 rounded-full bg-[#c87d4b]" />
              <span className="w-1.5 h-1.5 rounded-full bg-[#6b594e]" />
            </div>
          </div>
        )

      // 0i. Kyoto Matcha: Wabi-Sabi Rice Paper, Oat Rail & Matcha Arch
      case 'kyoto_matcha':
        return (
          <div className="relative aspect-video w-full rounded-xl select-none grid grid-cols-12 overflow-hidden bg-[#f4f1ea] border border-[#d8cfc1] text-[#2f2924]">
            <div className="col-span-7 p-3.5 flex flex-col justify-between">
              <span className="text-[6px] font-mono tracking-[0.18em] uppercase text-[#4a6b4e]">
                01 / STILLNESS
              </span>
              <h4
                className="text-sm font-semibold leading-[1.08] text-[#2f2924]"
                style={{ fontFamily: "'Fraunces', Georgia, serif" }}
              >
                Kyoto
                <br />
                <span className="text-[#4a6b4e]">Matcha</span>
              </h4>
              <div className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-[#4a6b4e]" />
                <span className="w-2 h-2 rounded-full bg-[#2f2924]" />
                <span className="w-2 h-2 rounded-full bg-[#d5cbb8]" />
              </div>
            </div>
            <div className="col-span-5 bg-[#e6dfd3] border-l border-[#4a6b4e]/30 flex items-end justify-center pt-3 px-2.5">
              <div className="w-full h-full rounded-t-full bg-gradient-to-b from-[#4a6b4e] to-[#2e4732] flex items-start justify-center pt-3">
                <div className="w-4 h-4 rounded-full bg-[#d9e2d2]/35" />
              </div>
            </div>
          </div>
        )

      // 0j. Cloud Lilac: Dreamy Lavender Aura & Tall Studio Pill
      case 'cloud_lilac':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3.5 select-none grid grid-cols-12 gap-2 items-center overflow-hidden bg-[#f5f2fc] border border-[#ddd6fe] text-[#1e1b4b]">
            <div className="pointer-events-none absolute -top-6 right-2 w-24 h-24 rounded-full bg-[#a78bfa]/30 blur-xl" />
            <div className="col-span-7 flex flex-col justify-center space-y-1.5 relative z-10">
              <span className="inline-block w-fit px-1.5 py-0.5 rounded-full bg-[#e4ddfb] text-[6px] font-bold tracking-wider uppercase text-[#5b46e8]">
                STUDIO 26
              </span>
              <h4
                className="text-sm font-bold leading-[1.08] text-[#1e1b4b]"
                style={{ fontFamily: "'Syne', 'Space Grotesk', sans-serif" }}
              >
                Cloud
                <br />
                <span className="text-[#6d5dfc]">Lilac</span>
              </h4>
              <div className="flex items-center gap-1 pt-0.5">
                <span className="w-2 h-2 rounded-full bg-[#6d5dfc]" />
                <span className="w-2 h-2 rounded-full bg-[#f7b2a6]" />
                <span className="w-2 h-2 rounded-full bg-[#c4b5fd]" />
              </div>
            </div>
            <div className="col-span-5 h-full flex items-center justify-center relative z-10">
              <div className="w-12 h-20 rounded-full bg-gradient-to-b from-[#6d5dfc] to-[#8b5cf6] flex items-start justify-center pt-3 shadow-sm">
                <div className="w-5 h-5 rounded-full bg-[#f7b2a6]" />
              </div>
            </div>
          </div>
        )

      // 1. Linear Precision: Dark Software IDE Split-Screen
      case 'linear_dark':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3 select-none flex flex-col justify-between overflow-hidden bg-[#09090b] border border-[#27272a] font-sans">
            {/* Top Bar with Status Tag */}
            <div className="flex items-center justify-between border-b border-[#27272a] pb-2">
              <div className="flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-sky-500 animate-pulse" />
                <span className="text-[9px] font-mono font-medium text-zinc-400">CORE // ENG-2026</span>
              </div>
              <span className="text-[8px] font-mono px-1.5 py-0.5 rounded bg-sky-950/60 border border-sky-500/30 text-sky-400">
                &lt;12ms P99
              </span>
            </div>

            {/* Split Screen Layout */}
            <div className="grid grid-cols-12 gap-2 my-auto items-center">
              <div className="col-span-7 space-y-1">
                <h4 className="text-xs font-bold text-white tracking-tight leading-tight">
                  Next-Gen Neural Execution Engine
                </h4>
                <p className="text-[8px] text-zinc-400 line-clamp-1">
                  Sub-second latency across distributed edge nodes
                </p>
              </div>
              <div className="col-span-5 rounded-md border border-[#27272a] bg-[#121217] p-1.5 space-y-1">
                <div className="flex justify-between text-[7px] font-mono text-zinc-400">
                  <span>THROUGHPUT</span>
                  <span className="text-sky-400 font-bold">4.8X</span>
                </div>
                <div className="w-full bg-zinc-800 h-1 rounded-full overflow-hidden">
                  <div className="bg-sky-500 h-full w-[85%]" />
                </div>
              </div>
            </div>

            {/* Bottom Spec Footer */}
            <div className="flex items-center justify-between text-[8px] font-mono text-zinc-500 pt-1 border-t border-[#27272a]">
              <span>[01/SPEC]</span>
              <span className="text-zinc-400">99.99% UPTIME</span>
            </div>
          </div>
        )

      // 2. Apple Keynote: OLED Pitch-Black with Radiant Azure Glow
      case 'apple_keynote':
        return (
          <div className="relative aspect-video w-full rounded-xl p-4 select-none flex flex-col justify-between items-center text-center overflow-hidden bg-black border border-[#222227]">
            {/* Ambient Optical Azure Radial Glow */}
            <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-32 h-32 rounded-full bg-sky-500/20 blur-2xl pointer-events-none" />

            <span className="relative z-10 text-[8px] font-semibold tracking-widest text-sky-400 uppercase">
              SPECIAL KEYNOTE BRIEFING
            </span>

            <div className="relative z-10 space-y-1 my-auto">
              <h4 className="text-sm font-extrabold text-white tracking-tight leading-tight">
                Pro Performance. Engineered.
              </h4>
              <p className="text-[9px] text-zinc-400 max-w-[220px] mx-auto opacity-80">
                Zero compromise on speed, fidelity, and silicon efficiency.
              </p>
            </div>

            <div className="relative z-10 flex items-center gap-2 text-[8px] text-zinc-500">
              <span className="w-1.5 h-1.5 rounded-full bg-sky-400" />
              <span className="tracking-wider uppercase">M-SERIES COMPUTE</span>
            </div>
          </div>
        )

      // 3. Editorial Monocle: Warm Oat Paper with Serif Italics & Drop-Cap
      case 'editorial_monocle':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3.5 select-none flex flex-col justify-between overflow-hidden bg-[#faf7f2] border border-[#e7ded5] text-[#1c1917]">
            {/* Header Serif Kicker */}
            <div className="flex items-center justify-between border-b border-[#e7ded5] pb-1.5">
              <span className="font-serif italic text-[10px] text-[#c2410c]">
                A Monograph on Strategic Craft —
              </span>
              <span className="font-mono text-[8px] text-[#78716c]">VOL. 08</span>
            </div>

            {/* Editorial Spread */}
            <div className="my-auto space-y-1">
              <h4 className="font-serif font-bold text-xs text-[#1c1917] leading-snug">
                The Architecture of Quiet Thought & Autonomy
              </h4>
              <p className="font-serif italic text-[9px] text-[#57534e] line-clamp-2">
                “Essays on creative autonomy, intellectual rigor, and humane technology.”
              </p>
            </div>

            {/* Terracotta Hairline & Footer */}
            <div className="flex items-center justify-between border-t border-[#c2410c]/30 pt-1 text-[8px] text-[#78716c]">
              <span>ESSAY NO. 04</span>
              <span className="font-serif italic text-[#c2410c]">Monocle Direction</span>
            </div>
          </div>
        )

      // 4. Neo-Brutalist Raw: 2px Borders, 0px Radius, Safety Orange
      case 'brutalist_raw':
        return (
          <div className="relative aspect-video w-full p-2.5 select-none flex flex-col justify-between overflow-hidden bg-white border-2 border-black font-mono">
            {/* Inverted Black Header */}
            <div className="bg-black text-white p-1 flex justify-between items-center">
              <span className="bg-[#f97316] text-black font-black text-[8px] px-1">
                // SPEC_01
              </span>
              <span className="text-[8px] font-bold">RAW_ARCH</span>
            </div>

            {/* Massive Aggressive Title */}
            <div className="my-auto py-1">
              <h4 className="text-xs font-black uppercase text-black tracking-tight leading-none">
                SYSTEM ARCHITECTURE // V4.0
              </h4>
              <p className="text-[8px] text-zinc-600 mt-1 uppercase font-bold">
                0PX RADIUS. PURE MONOSPACE SPECS.
              </p>
            </div>

            {/* Brutalist Grid Boxes */}
            <div className="grid grid-cols-2 gap-1.5 border-t-2 border-black pt-1 text-[7px] font-black">
              <div className="border border-black p-0.5 text-center bg-[#f4f4f5]">
                [01] ZERO FLUFF
              </div>
              <div className="border border-black p-0.5 text-center bg-[#f97316] text-black">
                [02] 100% DISCIPLINE
              </div>
            </div>
          </div>
        )

      // 5. Stripe FinTech: Clean Architectural Slate & Cobalt Metric Cards
      case 'stripe_scale':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3 select-none flex flex-col justify-between overflow-hidden bg-[#f8fafc] border border-[#e2e8f0] font-sans">
            {/* Top Bar with Cobalt Brand Pill */}
            <div className="flex items-center justify-between">
              <span className="px-2 py-0.5 rounded-full bg-sky-50 border border-sky-200 text-sky-700 text-[8px] font-bold uppercase tracking-wider">
                FinTech Scale
              </span>
              <span className="text-[8px] font-mono text-slate-400">USD // GLOBAL</span>
            </div>

            {/* Headline */}
            <div className="my-auto">
              <h4 className="text-xs font-bold text-slate-900 tracking-tight leading-tight">
                Unified Payment Infrastructure
              </h4>
              <div className="mt-1.5 grid grid-cols-2 gap-1.5">
                <div className="rounded-lg bg-white p-1.5 border border-slate-200 shadow-xs">
                  <div className="text-[7px] text-slate-400 uppercase font-semibold">ARR Volume</div>
                  <div className="text-xs font-black text-slate-900">$4.2B</div>
                </div>
                <div className="rounded-lg bg-white p-1.5 border border-slate-200 shadow-xs">
                  <div className="text-[7px] text-slate-400 uppercase font-semibold">Net Surge</div>
                  <div className="text-xs font-black text-emerald-600">+142% YoY</div>
                </div>
              </div>
            </div>

            {/* Footer */}
            <div className="flex items-center justify-between text-[7px] text-slate-400 pt-1 border-t border-slate-200">
              <span>135+ Currencies</span>
              <span className="text-sky-600 font-semibold">Verified Liquidity</span>
            </div>
          </div>
        )

      // 6. Cyber Terminal: Dark CRT Hacker Window with Code Prompts
      case 'cyber_terminal':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3 select-none flex flex-col justify-between overflow-hidden bg-[#050908] border border-[#143026] font-mono">
            {/* MacOS Style Window Control Dots */}
            <div className="flex items-center justify-between border-b border-[#143026] pb-1.5">
              <div className="flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-red-500/80" />
                <span className="w-1.5 h-1.5 rounded-full bg-amber-500/80" />
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500/80" />
                <span className="text-[8px] text-emerald-400/70 ml-1">root@neural:~$</span>
              </div>
              <span className="text-[7px] text-cyan-400">140M T/S</span>
            </div>

            {/* Terminal Code Execution */}
            <div className="my-auto space-y-1">
              <div className="text-[8px] text-emerald-300">
                &gt; neural_engine.deploy(mesh=distributed)
              </div>
              <h4 className="text-xs font-bold text-white tracking-tight leading-tight">
                Autonomous Reasoning & Mesh
              </h4>
              <div className="text-[8px] text-emerald-400/90 font-semibold">
                [OK] LATENCY 0.42S • ACCURACY 99.8%
              </div>
            </div>

            {/* Telemetry Footer */}
            <div className="flex items-center justify-between text-[7px] text-emerald-600 border-t border-[#143026] pt-1">
              <span>PORT // 8080</span>
              <span className="text-cyan-400 animate-pulse">● STREAMING</span>
            </div>
          </div>
        )

      // 7. Bauhaus 12-Column: Swiss Grid with Giant Red 01 Numeral Anchor
      case 'swiss_bauhaus':
        return (
          <div className="relative aspect-video w-full p-3 select-none flex flex-col justify-between overflow-hidden bg-[#f4f3ef] border border-[#d8d6cc] text-[#09090b] font-sans">
            {/* Top Vermillion Line */}
            <div className="w-full h-1 bg-[#eb3324] mb-1" />

            {/* Asymmetrical Swiss Grid */}
            <div className="grid grid-cols-12 gap-2 my-auto items-center">
              <div className="col-span-4 text-center border-r border-[#d8d6cc] pr-2">
                <span className="text-2xl font-black text-[#eb3324] leading-none block">
                  01
                </span>
                <span className="text-[7px] font-mono text-zinc-500 uppercase tracking-widest">
                  SYSTEM
                </span>
              </div>
              <div className="col-span-8 space-y-1 pl-1">
                <h4 className="text-xs font-black text-[#09090b] tracking-tight leading-tight uppercase">
                  Modernist Systems & Order
                </h4>
                <p className="text-[8px] text-zinc-600 leading-tight">
                  Mathematical grid discipline and objective clarity.
                </p>
              </div>
            </div>

            {/* Swiss Mathematical Footer */}
            <div className="flex items-center justify-between text-[8px] font-mono text-zinc-500 pt-1 border-t border-[#d8d6cc]">
              <span>ZÜRICH 1957</span>
              <span className="text-[#eb3324] font-bold">12-COL MODULAR</span>
            </div>
          </div>
        )

      // 8. Pitch Venture: Deep Graphite with Radioactive Lime Traction
      case 'pitch_venture':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3 select-none flex flex-col justify-between overflow-hidden bg-[#0a0b0e] border border-[#1f2433] font-sans">
            {/* Top Series A Tag */}
            <div className="flex items-center justify-between">
              <span className="px-2 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-[8px] font-bold uppercase tracking-wider">
                Series A Pitch
              </span>
              <span className="text-[8px] font-mono text-emerald-400 font-bold">+310% NDR</span>
            </div>

            {/* Executive Pitch Hook */}
            <div className="my-auto space-y-1">
              <h4 className="text-xs font-extrabold text-white tracking-tight leading-tight">
                The Operating System for Modern Teams
              </h4>
              <p className="text-[8px] text-zinc-400 line-clamp-1">
                Eliminating enterprise communication friction at scale
              </p>
            </div>

            {/* 3 Metric Pills */}
            <div className="grid grid-cols-3 gap-1 pt-1.5 border-t border-[#1f2433] text-center">
              <div className="rounded bg-white/5 p-1">
                <div className="text-[9px] font-extrabold text-white">$12.4M</div>
                <div className="text-[6px] text-zinc-400">ARR</div>
              </div>
              <div className="rounded bg-white/5 p-1">
                <div className="text-[9px] font-extrabold text-emerald-400">310%</div>
                <div className="text-[6px] text-zinc-400">RETENTION</div>
              </div>
              <div className="rounded bg-white/5 p-1">
                <div className="text-[9px] font-extrabold text-amber-400">18 Mo.</div>
                <div className="text-[6px] text-zinc-400">RUNWAY</div>
              </div>
            </div>
          </div>
        )

      // 9. Luxury Maison: Velvet Noir with Champagne Gold Emblem & Didot
      case 'luxury_maison':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3.5 select-none flex flex-col justify-between items-center text-center overflow-hidden bg-[#0c0c0e] border border-[#2c271b]">
            {/* Gold Emblem */}
            <div className="flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#d4af37]" />
              <span className="text-[8px] tracking-[0.25em] text-[#d4af37] uppercase font-serif">
                MAISON NOIR
              </span>
              <span className="w-1.5 h-1.5 rounded-full bg-[#d4af37]" />
            </div>

            {/* Refined Serif Title */}
            <div className="my-auto space-y-1">
              <h4 className="font-serif text-xs font-normal text-white tracking-[0.08em] uppercase leading-relaxed">
                The Mastery of Mechanical Heritage
              </h4>
              <div className="w-8 h-[1px] bg-[#d4af37]/60 mx-auto my-1" />
              <p className="font-serif italic text-[8px] text-zinc-400">
                Crafting timeless horological complications since 1892
              </p>
            </div>

            {/* Minimal Gold Hairline Footer */}
            <div className="flex items-center justify-between w-full text-[7px] text-zinc-500 font-serif border-t border-[#2c271b] pt-1">
              <span>EDITION NO. 01</span>
              <span className="text-[#d4af37]">0.001MM TOLERANCE</span>
            </div>
          </div>
        )

      // 10. Nordic Frost: Architectural Minimalist Glacier Grid
      case 'nordic_frost':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3 select-none flex flex-col justify-between overflow-hidden bg-[#f2f5f9] border border-[#d5e0ec] font-sans">
            <div className="flex items-center justify-between border-b border-[#d5e0ec] pb-1.5">
              <div className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#0284c7]" />
                <span className="text-[9px] font-mono font-semibold tracking-wider text-[#0b1a2e]">
                  OSLO // ARCH-01
                </span>
              </div>
              <span className="text-[8px] font-mono px-1.5 py-0.5 rounded bg-sky-100 text-[#0284c7] font-bold">
                0.4MM TOLERANCE
              </span>
            </div>
            <div className="grid grid-cols-12 gap-2 my-auto items-center">
              <div className="col-span-8 space-y-1">
                <h4 className="text-xs font-bold text-[#0b1a2e] tracking-tight leading-tight">
                  Architectural Precision &amp; Nordic Order
                </h4>
                <p className="text-[8px] text-[#64748b] line-clamp-1">
                  Human-centered spaces designed with deliberate restraint
                </p>
              </div>
              <div className="col-span-4 bg-white border border-[#d5e0ec] rounded p-1.5 text-center shadow-xs">
                <div className="text-[11px] font-extrabold text-[#0284c7]">A++</div>
                <div className="text-[7px] text-[#64748b] uppercase">Efficiency</div>
              </div>
            </div>
            <div className="flex items-center justify-between text-[7px] text-[#64748b] border-t border-[#d5e0ec] pt-1">
              <span>CIRCULAR SPRUCE</span>
              <span className="font-mono text-[#0284c7]">100% TIMBER</span>
            </div>
          </div>
        )

      // 11. Tokyo Neon: Cyberpunk Void with Electric Violet Glow
      case 'tokyo_neon':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3 select-none flex flex-col justify-between overflow-hidden bg-[#080811] border border-[#232042] font-sans">
            <div className="absolute top-0 right-0 w-24 h-24 bg-purple-600/15 rounded-full blur-2xl pointer-events-none" />
            <div className="flex items-center justify-between border-b border-[#232042] pb-1.5 relative z-10">
              <div className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-[#a855f7] shadow-[0_0_8px_#a855f7]" />
                <span className="text-[9px] font-mono font-bold text-white tracking-widest">
                  NEO-TOKYO // HUD
                </span>
              </div>
              <span className="text-[8px] font-mono px-1.5 py-0.5 rounded bg-purple-950/80 border border-purple-500/40 text-[#c084fc] font-bold">
                2.4M TPS
              </span>
            </div>
            <div className="grid grid-cols-12 gap-2 my-auto items-center relative z-10">
              <div className="col-span-7 space-y-1">
                <h4 className="text-xs font-bold text-white tracking-tight leading-tight">
                  Neural Mesh Telemetry &amp; Frontier Models
                </h4>
                <p className="text-[8px] text-zinc-400 line-clamp-1">
                  Sub-second tensor streaming across distributed clusters
                </p>
              </div>
              <div className="col-span-5 bg-[#10101f] border border-[#3b2d66] rounded-lg p-1.5 space-y-0.5">
                <div className="flex justify-between text-[7px] font-mono text-zinc-400">
                  <span>P99</span>
                  <span className="text-[#a855f7]">4.2ms</span>
                </div>
                <div className="w-full bg-[#1e1b38] h-1 rounded-full overflow-hidden">
                  <div className="bg-gradient-to-r from-purple-500 to-pink-500 h-full w-[88%]" />
                </div>
              </div>
            </div>
            <div className="flex items-center justify-between text-[7px] text-zinc-500 font-mono border-t border-[#232042] pt-1 relative z-10">
              <span>DECENTRALIZED NODE</span>
              <span className="text-[#ec4899]">99.98% VERIFIED</span>
            </div>
          </div>
        )

      // 12. California Warmth: Sun-Drenched Oat & Sunset Terracotta
      case 'california_warmth':
        return (
          <div className="relative aspect-video w-full rounded-xl p-3 select-none flex flex-col justify-between overflow-hidden bg-[#fbf8f3] border border-[#eedfcb] font-sans">
            <div className="flex items-center justify-between border-b border-[#eedfcb] pb-1.5">
              <span className="px-2 py-0.5 rounded-full bg-[#d9532f]/10 border border-[#d9532f]/30 text-[#d9532f] text-[8px] font-bold tracking-wider uppercase">
                PACIFIC STUDIO
              </span>
              <span className="text-[8px] font-bold text-[#d9532f]">
                $18.6M ARR
              </span>
            </div>
            <div className="my-auto space-y-1">
              <h4 className="text-xs font-extrabold text-[#261c14] tracking-tight leading-tight">
                The Next Generation of Sustainable Commerce
              </h4>
              <p className="text-[8px] text-[#5c4d40] line-clamp-1">
                Zero-waste regenerative goods crafted for conscious communities
              </p>
            </div>
            <div className="grid grid-cols-3 gap-1.5 bg-white border border-[#eedfcb] rounded-xl p-1 text-center shadow-xs">
              <div>
                <div className="text-[9px] font-extrabold text-[#d9532f]">185%</div>
                <div className="text-[6px] text-[#8c7b6d] uppercase">YoY Growth</div>
              </div>
              <div className="border-x border-[#eedfcb]">
                <div className="text-[9px] font-extrabold text-[#261c14]">72%</div>
                <div className="text-[6px] text-[#8c7b6d] uppercase">Repeat</div>
              </div>
              <div>
                <div className="text-[9px] font-extrabold text-[#f59e0b]">Zero</div>
                <div className="text-[6px] text-[#8c7b6d] uppercase">Plastic</div>
              </div>
            </div>
          </div>
        )

      // 13. Monochrome Monument: Stark High-Fashion Obsidian & Pure White
      case 'monochrome_monument':
      default:
        return (
          <div className="relative aspect-video w-full rounded-xl p-3.5 select-none flex flex-col justify-between overflow-hidden bg-[#050505] border border-[#222222] font-sans">
            <div className="flex items-center justify-between border-b border-[#222222] pb-1.5">
              <span className="text-[9px] font-mono tracking-[0.2em] text-white font-bold uppercase">
                MONUMENT // EXEC
              </span>
              <span className="text-[8px] font-mono text-zinc-400">
                $85B AUM
              </span>
            </div>
            <div className="my-auto space-y-1">
              <div className="text-[8px] tracking-[0.25em] text-zinc-400 uppercase font-mono">
                SOVEREIGN CAPITAL MANDATE
              </div>
              <h4 className="text-xs font-black text-white tracking-tight uppercase leading-tight">
                Strategic Capital &amp; Sovereign Execution
              </h4>
              <div className="w-10 h-[1.5px] bg-white my-1" />
            </div>
            <div className="flex items-center justify-between text-[7px] text-zinc-400 font-mono border-t border-[#222222] pt-1">
              <span>DECIL-ONE COMPOUND</span>
              <span className="text-white font-bold">34.2% NET IRR</span>
            </div>
          </div>
        )
    }
  }

  return (
    <article
      ref={cardRef}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      style={{
        transform: mousePos.isHovered
          ? `perspective(1000px) rotateX(${mousePos.tiltX.toFixed(2)}deg) rotateY(${mousePos.tiltY.toFixed(2)}deg) translateY(-8px)`
          : 'perspective(1000px) rotateX(0deg) rotateY(0deg) translateY(0px)',
        transition: mousePos.isHovered
          ? 'transform 0.15s ease-out, box-shadow 0.3s ease, border-color 0.3s ease'
          : 'transform 0.5s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.5s ease, border-color 0.5s ease',
      }}
      className="group relative flex flex-col justify-between overflow-hidden liquid-glass-card rounded-2xl p-4 sm:p-5 select-none transition-all duration-300 hover:shadow-[0_24px_50px_-12px_rgba(0,0,0,0.85),0_0_40px_-10px_rgba(242,140,40,0.18)] hover:border-[#F28C28]/40"
    >
      {/* 1. Ambient Accent Bloom behind/around the card */}
      <div
        className="pointer-events-none absolute -inset-2 rounded-3xl opacity-0 group-hover:opacity-100 transition-opacity duration-700 blur-2xl z-0"
        style={{
          background: `radial-gradient(circle at 50% 25%, ${tmpl.accent || '#F28C28'}22 0%, transparent 70%)`,
        }}
      />

      {/* 2. Interactive Radial Cursor Spotlight across glass surface */}
      {mousePos.isHovered && (
        <div
          className="pointer-events-none absolute -inset-px rounded-2xl z-10 transition-opacity duration-200"
          style={{
            background: `radial-gradient(360px circle at ${mousePos.x}px ${mousePos.y}px, rgba(255, 255, 255, 0.08), transparent 70%)`,
          }}
        />
      )}

      {/* 3. Razor-thin Border Spotlight Highlight */}
      {mousePos.isHovered && (
        <div
          className="pointer-events-none absolute -inset-px rounded-2xl z-10"
          style={{
            background: `radial-gradient(220px circle at ${mousePos.x}px ${mousePos.y}px, ${tmpl.accent || '#F28C28'}70, transparent 70%)`,
            mask: 'linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)',
            WebkitMask: 'linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)',
            WebkitMaskComposite: 'xor',
            maskComposite: 'exclude',
            padding: '1px',
          }}
        />
      )}

      {/* 4. Top Rim Specular Line */}
      <div className="pointer-events-none absolute top-0 left-0 right-0 h-[1px] bg-gradient-to-r from-transparent via-white/20 group-hover:via-[#F28C28]/90 to-transparent transition-all duration-500 z-20" />

      {/* Main Content Area */}
      <div className="relative z-10">
        {/* Top: Bespoke 16:9 Canvas */}
        <div
          onClick={() => onInspect?.(tmpl)}
          className="relative mb-4 cursor-pointer overflow-hidden rounded-xl shadow-md border border-white/[0.08] group-hover:border-white/[0.22] transition-all duration-500 group-hover:shadow-[0_12px_36px_rgba(0,0,0,0.65)]"
        >
          {/* Canvas container with micro scale */}
          <div className="transition-transform duration-500 ease-out group-hover:scale-[1.025]">
            {renderBespokeCanvas()}
          </div>

          {/* Diagonal Light Gleam Sweep on Hover */}
          <div className="pointer-events-none absolute inset-0 z-10 opacity-0 group-hover:opacity-100 transition-opacity duration-300 overflow-hidden rounded-xl">
            <div className="absolute -inset-full top-0 block -skew-x-12 bg-gradient-to-r from-transparent via-white/[0.12] to-transparent group-hover:animate-card-gleam" />
          </div>

          {/* Quick 16:9 Studio Tag in Top Right */}
          <div className="pointer-events-none absolute top-2.5 right-2.5 z-20 opacity-0 group-hover:opacity-100 transition-all duration-300 scale-90 group-hover:scale-100 bg-[#101114]/85 backdrop-blur-md border border-white/20 text-[#F4E6D3] px-2 py-0.5 rounded-full text-[9px] font-mono tracking-wider uppercase flex items-center gap-1 shadow-lg">
            <span className="w-1.5 h-1.5 rounded-full bg-[#F28C28] animate-pulse" />
            <span>16:9 Studio</span>
          </div>

          {/* Subtle bottom gradient vignette for button contrast (keeps design fully visible!) */}
          <div className="pointer-events-none absolute inset-0 z-15 bg-gradient-to-t from-[#101114]/85 via-[#101114]/25 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300 rounded-xl" />

          {/* Floating Glass Action Capsule */}
          <div className="absolute inset-x-0 bottom-2.5 z-20 flex items-center justify-center p-1 pointer-events-none">
            <div className="flex items-center gap-2 bg-[#17191E]/95 border border-white/[0.18] p-1.5 rounded-full shadow-[0_12px_32px_rgba(0,0,0,0.6)] backdrop-blur-xl translate-y-3 opacity-0 group-hover:translate-y-0 group-hover:opacity-100 group-hover:pointer-events-auto transition-all duration-300 ease-out">
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation()
                  onInspect?.(tmpl)
                }}
                className="flex items-center gap-1.5 rounded-full bg-white/[0.08] hover:bg-white/[0.18] border border-white/[0.12] px-3.5 py-1.5 text-xs font-semibold text-[#F4E6D3] transition-all hover:scale-105 active:scale-95 cursor-pointer shadow-xs"
              >
                <Eye size={13} className="text-[#DFA36D]" />
                <span>Inspect</span>
              </button>

              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation()
                  onUse?.(tmpl)
                }}
                className="flex items-center gap-1.5 rounded-full bg-[#F28C28] hover:bg-[#ff9a3c] px-3.5 py-1.5 text-xs font-bold text-[#101114] shadow-[0_0_16px_rgba(242,140,40,0.45)] hover:shadow-[0_0_24px_rgba(242,140,40,0.7)] transition-all hover:scale-105 active:scale-95 cursor-pointer"
              >
                <Zap size={13} />
                <span>Use System</span>
              </button>
            </div>
          </div>
        </div>

        {/* Metadata Details */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm sm:text-base font-bold text-[#F4E6D3] group-hover:text-white transition-colors tracking-tight">
              {tmpl.name}
            </h3>
            <span className="text-[10px] font-mono uppercase tracking-wider text-[#DFA36D] px-2 py-0.5 rounded-md border border-white/[0.08] bg-white/[0.03] group-hover:border-[#F28C28]/35 group-hover:text-[#F28C28] transition-colors">
              {tmpl.category}
            </span>
          </div>

          <p className="line-clamp-2 text-xs text-[#888A90] group-hover:text-[#C5C0B8] transition-colors leading-relaxed">
            {tmpl.tagline}
          </p>

          {/* Feature Badges */}
          <div className="mt-3 flex flex-wrap gap-1.5 pt-1">
            {tmpl.features.slice(0, 3).map((f, i) => (
              <span
                key={i}
                className="rounded-md border border-white/[0.08] group-hover:border-white/[0.18] bg-white/[0.03] group-hover:bg-white/[0.06] px-2 py-0.5 text-[10px] font-medium text-[#C5C0B8] group-hover:text-[#F4E6D3] transition-all"
              >
                {f}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Footer Swatches & Actions */}
      <div className="relative z-10 mt-4 flex items-center justify-between border-t border-white/[0.08] group-hover:border-white/[0.16] transition-colors pt-3">
        {/* Color Palette Swatches */}
        <div className="flex items-center gap-1.5">
          {[tmpl.bg, tmpl.cardBg, tmpl.accent].map((c, i) => (
            <div
              key={i}
              className="h-4 w-4 rounded-full border border-white/20 shadow-xs transition-all duration-200 group-hover:scale-110 hover:scale-135 hover:ring-2 hover:ring-white/50 cursor-pointer"
              style={{ backgroundColor: c }}
              title={`Palette hex: ${c}`}
            />
          ))}
          <span className="text-[10px] font-mono text-[#888A90] ml-1.5 opacity-60 group-hover:opacity-100 transition-opacity">
            Palette
          </span>
        </div>

        {/* Quick Footer Links */}
        <div className="flex items-center gap-3">
          <button
            onClick={() => onInspect?.(tmpl)}
            className="text-xs font-medium text-[#C5C0B8] hover:text-[#F4E6D3] transition-colors cursor-pointer"
          >
            Inspect
          </button>
          <button
            onClick={() => onUse?.(tmpl)}
            className="group/btn flex items-center gap-1 text-xs font-semibold text-[#F28C28] hover:text-[#ff9a3c] transition-colors cursor-pointer"
          >
            <span>Use</span>
            <ArrowRight size={13} className="transition-transform duration-200 group-hover/btn:translate-x-1" />
          </button>
        </div>
      </div>
    </article>
  )
}
