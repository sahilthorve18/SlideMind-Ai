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

      // 0d. Organic Botanical: Sage Paper, Forest Serif, Terracotta Accent & Pebble Mask
      case 'organic_botanical':
        return (
          <div className="relative aspect-video w-full rounded-xl overflow-hidden select-none border border-[#cdd9c8] bg-[#eef2ec]">
            <svg viewBox="0 0 320 180" className="w-full h-full block" xmlns="http://www.w3.org/2000/svg">
              <defs>
                <linearGradient id="ob-pebble" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="#1d3b2a" />
                  <stop offset="60%" stopColor="#2f5a42" />
                  <stop offset="100%" stopColor="#6a8d73" />
                </linearGradient>
              </defs>
              <rect width="320" height="180" fill="#eef2ec" />
              <circle cx="290" cy="24" r="56" fill="#e1e9de" />
              <path d="M 218 20 C 258 16 298 44 302 90 C 306 136 274 164 234 160 C 198 156 184 122 188 82 C 192 44 196 23 218 20 Z" fill="url(#ob-pebble)" />
              <path d="M 214 142 Q 242 98 278 62" fill="none" stroke="#c86d4b" strokeWidth="2.4" strokeLinecap="round" />
              <path d="M 244 100 Q 260 94 270 104" fill="none" stroke="#dce6d8" strokeWidth="1.5" strokeLinecap="round" strokeOpacity="0.65" />
              <path d="M 232 118 Q 218 106 218 92" fill="none" stroke="#dce6d8" strokeWidth="1.5" strokeLinecap="round" strokeOpacity="0.65" />
              <rect x="20" y="22" width="64" height="17" rx="8.5" fill="#d9e4d5" />
              <text x="52" y="33.5" textAnchor="middle" fontSize="8.5" fontWeight="700" letterSpacing="1.2" fill="#1d3b2a" fontFamily="'DM Sans', sans-serif">ESG 2026</text>
              <text x="20" y="68" fontSize="24" fontWeight="700" fill="#1d3b2a" fontFamily="'Playfair Display', Georgia, serif">Organic</text>
              <text x="20" y="95" fontSize="24" fontWeight="700" fill="#1d3b2a" fontFamily="'Playfair Display', Georgia, serif">Botanical</text>
              <rect x="20" y="106" width="38" height="2.5" rx="1.25" fill="#c86d4b" />
              <text x="20" y="124" fontSize="9.5" fill="#466050" fontFamily="'DM Sans', sans-serif">Nature-positive strategy &amp;</text>
              <text x="20" y="137" fontSize="9.5" fill="#466050" fontFamily="'DM Sans', sans-serif">calm editorial storytelling</text>
              <circle cx="26" cy="158" r="5" fill="#1d3b2a" />
              <circle cx="42" cy="158" r="5" fill="#c86d4b" />
              <circle cx="58" cy="158" r="5" fill="#7c9a82" />
            </svg>
          </div>
        )

      // 0e. Pastel Bento: Crisp Modular Bento Tiles with Cobalt, Coral & Butter
      case 'pastel_bento':
        return (
          <div className="relative aspect-video w-full rounded-xl overflow-hidden select-none border border-[#dbe4ff] bg-[#fafbff]">
            <svg viewBox="0 0 320 180" className="w-full h-full block" xmlns="http://www.w3.org/2000/svg">
              <rect width="320" height="180" fill="#fafbff" />
              <rect x="16" y="16" width="168" height="96" rx="14" fill="#e8eeff" />
              <rect x="194" y="16" width="110" height="96" rx="18" fill="#ffe6e2" />
              <rect x="16" y="122" width="192" height="42" rx="12" fill="#fff3d6" />
              <rect x="218" y="122" width="86" height="42" rx="12" fill="#e6f7f1" />
              <rect x="28" y="28" width="52" height="15" rx="7.5" fill="#ffffff" />
              <text x="54" y="38" textAnchor="middle" fontSize="7.5" fontWeight="700" letterSpacing="1" fill="#3b5bdb" fontFamily="'DM Sans', sans-serif">STUDIO</text>
              <text x="28" y="69" fontSize="22" fontWeight="800" fill="#1e2959" fontFamily="'Plus Jakarta Sans', 'DM Sans', sans-serif">Pastel</text>
              <text x="28" y="94" fontSize="22" fontWeight="800" fill="#3b5bdb" fontFamily="'Plus Jakarta Sans', 'DM Sans', sans-serif">Bento</text>
              <circle cx="249" cy="66" r="26" fill="#ff6b6b" />
              <circle cx="266" cy="48" r="10" fill="#ffd166" />
              <circle cx="232" cy="82" r="7" fill="#ffffff" fillOpacity="0.45" />
              <text x="28" y="140" fontSize="8.5" fontWeight="700" fill="#8a5a00" fontFamily="'DM Sans', sans-serif">MODULAR LEARNING</text>
              <rect x="28" y="148" width="112" height="5" rx="2.5" fill="#3b5bdb" fillOpacity="0.32" />
              <text x="261" y="141" textAnchor="middle" fontSize="13" fontWeight="800" fill="#0f6b52" fontFamily="'Plus Jakarta Sans', sans-serif">4.9★</text>
              <text x="261" y="154" textAnchor="middle" fontSize="7.5" fontWeight="600" fill="#2c8a6e" fontFamily="'DM Sans', sans-serif">ENGAGEMENT</text>
            </svg>
          </div>
        )

      // 0f. Aurora SaaS: Light-Mode Iridescent Indigo-Cyan Product Launch
      case 'aurora_saas':
        return (
          <div className="relative aspect-video w-full rounded-xl overflow-hidden select-none border border-[#e0e7ff] bg-[#f9fafb]">
            <svg viewBox="0 0 320 180" className="w-full h-full block" xmlns="http://www.w3.org/2000/svg">
              <defs>
                <linearGradient id="au-grad" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="#4f46e5" />
                  <stop offset="100%" stopColor="#06b6d4" />
                </linearGradient>
                <radialGradient id="au-glow" cx="76%" cy="34%" r="48%">
                  <stop offset="0%" stopColor="#6366f1" stopOpacity="0.28" />
                  <stop offset="55%" stopColor="#06b6d4" stopOpacity="0.14" />
                  <stop offset="100%" stopColor="#f9fafb" stopOpacity="0" />
                </radialGradient>
              </defs>
              <rect width="320" height="180" fill="#f9fafb" />
              <rect width="320" height="180" fill="url(#au-glow)" />
              <rect x="20" y="22" width="68" height="18" rx="9" fill="url(#au-grad)" />
              <text x="54" y="34" textAnchor="middle" fontSize="8" fontWeight="700" letterSpacing="1" fill="#ffffff" fontFamily="'Inter', sans-serif">AI LAUNCH</text>
              <text x="20" y="68" fontSize="24" fontWeight="800" fill="#0f172a" fontFamily="'Space Grotesk', Inter, sans-serif">Aurora</text>
              <text x="20" y="94" fontSize="24" fontWeight="800" fill="#4f46e5" fontFamily="'Space Grotesk', Inter, sans-serif">SaaS Light</text>
              <text x="20" y="114" fontSize="9.5" fill="#475569" fontFamily="'Inter', sans-serif">Next-gen product launches</text>
              <text x="20" y="127" fontSize="9.5" fill="#475569" fontFamily="'Inter', sans-serif">&amp; Series A pitch clarity</text>
              <rect x="176" y="22" width="124" height="136" rx="14" fill="#ffffff" stroke="#c7d2fe" strokeWidth="1.5" />
              <rect x="188" y="34" width="100" height="46" rx="9" fill="url(#au-grad)" />
              <text x="200" y="55" fontSize="13" fontWeight="800" fill="#ffffff" fontFamily="'Space Grotesk', sans-serif">10x Faster</text>
              <text x="200" y="69" fontSize="8.5" fill="#e0e7ff" fontFamily="'Inter', sans-serif">Automated AI Pipeline</text>
              <rect x="188" y="92" width="68" height="7" rx="3.5" fill="#cbd5e1" />
              <rect x="188" y="106" width="96" height="6" rx="3" fill="#e2e8f0" />
              <rect x="188" y="124" width="46" height="22" rx="6" fill="#eef2ff" />
              <text x="211" y="138" textAnchor="middle" fontSize="9" fontWeight="700" fill="#4f46e5" fontFamily="'Inter', sans-serif">$14M</text>
              <rect x="242" y="124" width="46" height="22" rx="6" fill="#ecfeff" />
              <text x="265" y="138" textAnchor="middle" fontSize="9" fontWeight="700" fill="#0891b2" fontFamily="'Inter', sans-serif">99.9%</text>
              <circle cx="26" cy="156" r="5" fill="#4f46e5" />
              <circle cx="42" cy="156" r="5" fill="#06b6d4" />
              <circle cx="58" cy="156" r="5" fill="#0f172a" />
            </svg>
          </div>
        )

      // 0g. Broadsheet Press: Newsprint Masthead, Double Rule & Editorial Columns
      case 'broadsheet_press':
        return (
          <div className="relative aspect-video w-full rounded-xl overflow-hidden select-none border border-[#d6cfc0] bg-[#f5f2ea]">
            <svg viewBox="0 0 320 180" className="w-full h-full block" xmlns="http://www.w3.org/2000/svg">
              <rect width="320" height="180" fill="#f5f2ea" />
              <line x1="18" y1="18" x2="302" y2="18" stroke="#141414" strokeWidth="2.4" />
              <line x1="18" y1="23" x2="302" y2="23" stroke="#141414" strokeWidth="0.9" />
              <text x="18" y="37" fontSize="8.5" fontWeight="700" letterSpacing="1.2" fill="#b91c1c" fontFamily="'JetBrains Mono', monospace">SPECIAL REPORT · NO. 04</text>
              <text x="302" y="37" textAnchor="end" fontSize="8" fill="#57534e" fontFamily="'JetBrains Mono', monospace">VOL. XII</text>
              <text x="18" y="67" fontSize="24" fontWeight="700" fill="#141414" fontFamily="'Playfair Display', Georgia, serif">Broadsheet Press</text>
              <line x1="18" y1="78" x2="302" y2="78" stroke="#cfc8b8" strokeWidth="1.2" />
              <rect x="18" y="88" width="124" height="72" fill="#e6dfd0" stroke="#cbc2af" strokeWidth="1" />
              <rect x="30" y="102" width="100" height="24" fill="#d5cbb6" />
              <rect x="30" y="134" width="64" height="6" fill="#141414" fillOpacity="0.65" />
              <rect x="30" y="145" width="82" height="4" fill="#78716c" fillOpacity="0.6" />
              <text x="156" y="100" fontSize="11" fontWeight="700" fill="#141414" fontFamily="'Playfair Display', Georgia, serif">Investigative Brief</text>
              <rect x="156" y="109" width="144" height="5" rx="1" fill="#292524" />
              <rect x="156" y="119" width="132" height="4.5" rx="1" fill="#78716c" />
              <rect x="156" y="128" width="138" height="4.5" rx="1" fill="#78716c" />
              <rect x="156" y="137" width="104" height="4.5" rx="1" fill="#78716c" />
              <rect x="156" y="150" width="54" height="10" rx="2" fill="#b91c1c" />
              <text x="183" y="157.5" textAnchor="middle" fontSize="6.5" fontWeight="700" fill="#ffffff" fontFamily="'Inter', sans-serif">READ BRIEF</text>
            </svg>
          </div>
        )

      // 0h. Espresso & Chrome: Dark Roasted Espresso, Caramel & Brushed Cream Hairlines
      case 'espresso_chrome':
        return (
          <div className="relative aspect-video w-full rounded-xl overflow-hidden select-none border border-[#42352e] bg-[#1c1613]">
            <svg viewBox="0 0 320 180" className="w-full h-full block" xmlns="http://www.w3.org/2000/svg">
              <defs>
                <radialGradient id="ec-glow" cx="76%" cy="52%" r="45%">
                  <stop offset="0%" stopColor="#c87d4b" stopOpacity="0.28" />
                  <stop offset="100%" stopColor="#1c1613" stopOpacity="0" />
                </radialGradient>
              </defs>
              <rect width="320" height="180" fill="#1c1613" />
              <rect width="320" height="180" fill="url(#ec-glow)" />
              <line x1="20" y1="30" x2="300" y2="30" stroke="#e6dfd8" strokeWidth="0.9" strokeOpacity="0.38" />
              <line x1="20" y1="150" x2="300" y2="150" stroke="#e6dfd8" strokeWidth="0.9" strokeOpacity="0.38" />
              <text x="20" y="23" fontSize="8.5" fontWeight="600" letterSpacing="2" fill="#c87d4b" fontFamily="'JetBrains Mono', monospace">ATELIER NO. 09</text>
              <text x="300" y="23" textAnchor="end" fontSize="8" fill="#b8aba0" fontFamily="'JetBrains Mono', monospace">2026</text>
              <text x="20" y="74" fontSize="23" fontWeight="700" fill="#f2ece6" fontFamily="'Playfair Display', Georgia, serif">Espresso &amp;</text>
              <text x="20" y="101" fontSize="23" fontWeight="700" fill="#c87d4b" fontFamily="'Playfair Display', Georgia, serif">Chrome</text>
              <text x="20" y="121" fontSize="9.5" fill="#b8aba0" fontFamily="'Manrope', Inter, sans-serif">Boutique dark hospitality</text>
              <text x="20" y="134" fontSize="9.5" fill="#b8aba0" fontFamily="'Manrope', Inter, sans-serif">&amp; executive brand craft</text>
              <rect x="188" y="44" width="112" height="92" rx="22" fill="#29201c" stroke="#c87d4b" strokeWidth="1.4" />
              <circle cx="244" cy="90" r="24" fill="#c87d4b" fillOpacity="0.82" />
              <circle cx="244" cy="90" r="34" fill="none" stroke="#e6dfd8" strokeWidth="0.8" strokeOpacity="0.35" />
              <circle cx="26" cy="164" r="4.5" fill="#f2ece6" />
              <circle cx="40" cy="164" r="4.5" fill="#c87d4b" />
              <circle cx="54" cy="164" r="4.5" fill="#6b594e" />
              <text x="300" y="167" textAnchor="end" fontSize="8" fill="#9b8d82" fontFamily="'Manrope', sans-serif">09 FLAGSHIPS · 94% LOYALTY</text>
            </svg>
          </div>
        )

      // 0i. Kyoto Matcha: Wabi-Sabi Rice Paper, Oat Rail & Ceremonial Matcha Arch
      case 'kyoto_matcha':
        return (
          <div className="relative aspect-video w-full rounded-xl overflow-hidden select-none border border-[#d8cfc1] bg-[#f4f1ea]">
            <svg viewBox="0 0 320 180" className="w-full h-full block" xmlns="http://www.w3.org/2000/svg">
              <defs>
                <linearGradient id="km-arch" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#4a6b4e" />
                  <stop offset="100%" stopColor="#2c4630" />
                </linearGradient>
              </defs>
              <rect width="320" height="180" fill="#f4f1ea" />
              <rect x="184" y="0" width="136" height="180" fill="#e6dfd3" />
              <line x1="184" y1="14" x2="184" y2="166" stroke="#4a6b4e" strokeWidth="1.1" strokeOpacity="0.45" />
              <path d="M 206 164 V 68 A 46 46 0 0 1 298 68 V 164 Z" fill="url(#km-arch)" />
              <circle cx="252" cy="76" r="18" fill="#d9e2d2" fillOpacity="0.32" />
              <path d="M 218 148 Q 252 126 286 144 V 164 H 218 Z" fill="#1e3221" fillOpacity="0.45" />
              <text x="20" y="34" fontSize="8.5" fontWeight="600" letterSpacing="1.6" fill="#4a6b4e" fontFamily="'JetBrains Mono', monospace">01 / STILLNESS</text>
              <text x="20" y="72" fontSize="25" fontWeight="700" fill="#2f2924" fontFamily="'Fraunces', Georgia, serif">Kyoto</text>
              <text x="20" y="100" fontSize="25" fontWeight="700" fill="#4a6b4e" fontFamily="'Fraunces', Georgia, serif">Matcha</text>
              <text x="20" y="122" fontSize="9.5" fill="#6b6258" fontFamily="'DM Sans', sans-serif">Wabi-sabi rice paper &amp;</text>
              <text x="20" y="135" fontSize="9.5" fill="#6b6258" fontFamily="'DM Sans', sans-serif">calm editorial balance</text>
              <circle cx="26" cy="158" r="5" fill="#4a6b4e" />
              <circle cx="42" cy="158" r="5" fill="#2f2924" />
              <circle cx="58" cy="158" r="5" fill="#d5cbb8" />
            </svg>
          </div>
        )

      // 0j. Cloud Lilac: Dreamy Lavender Aura, Periwinkle & Tall Studio Pill
      case 'cloud_lilac':
        return (
          <div className="relative aspect-video w-full rounded-xl overflow-hidden select-none border border-[#ddd6fe] bg-[#f5f2fc]">
            <svg viewBox="0 0 320 180" className="w-full h-full block" xmlns="http://www.w3.org/2000/svg">
              <defs>
                <radialGradient id="cl-aura" cx="72%" cy="38%" r="54%">
                  <stop offset="0%" stopColor="#a78bfa" stopOpacity="0.38" />
                  <stop offset="55%" stopColor="#f7b2a6" stopOpacity="0.24" />
                  <stop offset="100%" stopColor="#f5f2fc" stopOpacity="0" />
                </radialGradient>
                <linearGradient id="cl-pill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#6d5dfc" />
                  <stop offset="100%" stopColor="#9370ff" />
                </linearGradient>
              </defs>
              <rect width="320" height="180" fill="#f5f2fc" />
              <rect width="320" height="180" fill="url(#cl-aura)" />
              <rect x="208" y="20" width="90" height="140" rx="45" fill="url(#cl-pill)" />
              <circle cx="253" cy="64" r="22" fill="#f7b2a6" />
              <circle cx="253" cy="122" r="14" fill="#ffffff" fillOpacity="0.22" />
              <rect x="20" y="22" width="70" height="18" rx="9" fill="#e4ddfb" />
              <text x="55" y="34" textAnchor="middle" fontSize="8" fontWeight="700" letterSpacing="1.2" fill="#5b46e8" fontFamily="'DM Sans', sans-serif">STUDIO 26</text>
              <text x="20" y="70" fontSize="25" fontWeight="800" fill="#1e1b4b" fontFamily="'Syne', 'Space Grotesk', sans-serif">Cloud</text>
              <text x="20" y="98" fontSize="25" fontWeight="800" fill="#6d5dfc" fontFamily="'Syne', 'Space Grotesk', sans-serif">Lilac</text>
              <text x="20" y="119" fontSize="9.5" fill="#4f4982" fontFamily="'DM Sans', sans-serif">Dreamy creator decks &amp;</text>
              <text x="20" y="132" fontSize="9.5" fill="#4f4982" fontFamily="'DM Sans', sans-serif">modern brand identity</text>
              <circle cx="26" cy="158" r="5" fill="#6d5dfc" />
              <circle cx="42" cy="158" r="5" fill="#f7b2a6" />
              <circle cx="58" cy="158" r="5" fill="#c4b5fd" />
            </svg>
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
