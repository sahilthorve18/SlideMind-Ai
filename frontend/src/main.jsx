import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AppProvider } from './context/AppContext'
import { MotionConfig } from 'framer-motion'
import { initPointerGlow } from './motion/pointerGlow'
import './styles/index.css'

initPointerGlow()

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
