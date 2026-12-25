import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AppProvider } from './context/AppContext'
import { MotionConfig } from 'framer-motion'
import { initPointerGlow } from './motion/pointerGlow'
import './styles/index.css'

initPointerGlow()

// Only the style previews use these fonts, so they are added after the page has started (and without a script inside the HTML)
const previewFonts = document.createElement('link')
previewFonts.rel = 'stylesheet'
previewFonts.href =
  'https://fonts.googleapis.com/css2?family=Caveat:wght@600;700&family=DM+Sans:wght@400;500;700&family=Fraunces:opsz,wght@9..144,700;9..144,900&family=Manrope:wght@400;500;600;700&family=Playfair+Display:ital,wght@0,600;0,700;1,600;1,700&family=Syne:wght@700;800&display=swap'
document.head.appendChild(previewFonts)

// After an update, a tab opened earlier asks for page files that no longer exist: load the new version, once
window.addEventListener('vite:preloadError', (e) => {
  const last = Number(sessionStorage.getItem('sm_reloaded_at') || 0)
  if (Date.now() - last < 60000) return
  e.preventDefault()
  sessionStorage.setItem('sm_reloaded_at', String(Date.now()))
  window.location.reload()
})

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <MotionConfig reducedMotion="user">
        <AppProvider>
          <App />
        </AppProvider>
      </MotionConfig>
    </BrowserRouter>
  </React.StrictMode>,
)
