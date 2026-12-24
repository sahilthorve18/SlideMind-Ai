import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { duration, ease } from '../motion/tokens'
import ChatInput from '../components/ChatInput'
import LandingHero from '../components/landing/LandingHero'
import TemplateShowcase from '../components/landing/TemplateShowcase'
import HowItWorks from '../components/landing/HowItWorks'
import ScrollFilm from '../components/landing/ScrollFilm'
import ParticleScene, { canPlayScene } from '../components/landing/scene/ParticleScene'
import { particleField } from '../motion/particleField'
import SiteFooter from '../components/landing/SiteFooter'
import { api } from '../services/api'
import { useApp } from '../context/AppContext'

const SUGGESTIONS = [
  'Investor pitch for a seed-stage fintech',
  'Quarterly business review for a sales team',
  'A lecture on the causes of the 2008 financial crisis',
  'Turn my research paper into a ten-slide talk',
]

export default function Home({ onNavigate, onStartWithPrompt, onRequireLogin }) {
  const { toast, user } = useApp()
  const [draft, setDraft] = useState(null)
  const filmRef = useRef(null)
  // without WebGL, or with reduced motion, the page shows the simpler step-by-step section instead
  const [scene, setScene] = useState(canPlayScene)

  useEffect(() => {
    particleField.setMode(scene ? 'quiet' : 'ambient')
    return () => particleField.setMode('ambient')
  }, [scene])

  // The chat page picks these up on mount and sends the prompt
  const startChat = (text, options = {}) => {
    sessionStorage.setItem('initialPrompt', text)
    if (options.style) sessionStorage.setItem('initialStyle', options.style)
    sessionStorage.setItem('initialDeepResearch', options.deepResearch === false ? '0' : '1')
    if (options.density) sessionStorage.setItem('initialDensity', options.density)
    sessionStorage.setItem('initialOutline', options.reviewOutline ? '1' : '0')
    if (onStartWithPrompt) onStartWithPrompt(text)
    else onNavigate?.('chat')
  }

  const handleFileUpload = async (files) => {
    if (!user) {
      onRequireLogin?.()
      toast('Sign in before uploading a document.', 'info')
      return
    }
    for (const f of files) {
      try {
        await api.upload(f)
        toast(`${f.name} uploaded successfully.`, 'success')
      } catch (e) {
        toast(`${f.name}: ${e.message}`, 'error')
      }
    }
  }

  return (
    <div className="home-shell relative min-h-screen text-[#F4E6D3] antialiased">
      {scene && <ParticleScene filmRef={filmRef} onFail={() => setScene(false)} />}
      <main className="relative z-10 mx-auto max-w-7xl px-4 pt-24 pb-4 sm:px-6 sm:pt-28 md:px-12">
        <LandingHero />

        <motion.section
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: duration.slow, ease, delay: 0.18 }}
          className="mx-auto max-w-3xl"
        >
          <ChatInput onSend={startChat} onFiles={handleFileUpload} draft={draft} inConversation={false} />
          <ul className="no-scrollbar -mx-4 mt-4 flex items-center gap-x-1 overflow-x-auto px-4 sm:mx-0 sm:flex-wrap sm:justify-center sm:gap-y-1 sm:overflow-visible sm:px-0">
            {SUGGESTIONS.map((s) => (
              <li key={s}>
                <button
                  type="button"
                  onClick={() => setDraft({ text: s, nonce: Date.now() })}
                  className="cursor-pointer whitespace-nowrap rounded-lg border border-white/[0.08] px-3 py-2 text-[13px] text-[#9A9BA1] sm:border-transparent sm:px-2.5 sm:py-1.5 transition-colors hover:bg-white/[0.06] hover:text-[#F4E6D3]"
                >
                  {s}
                </button>
              </li>
            ))}
          </ul>
        </motion.section>

        {scene ? <ScrollFilm ref={filmRef} /> : <HowItWorks />}

        <TemplateShowcase
          onOpenAll={() => onNavigate?.('templates')}
          onUse={(tmpl) =>
            startChat(`Create a presentation about ${tmpl.sampleTitle || tmpl.tagline}`, { style: tmpl.id })
          }
        />
      </main>
      <SiteFooter />
    </div>
  )
}
