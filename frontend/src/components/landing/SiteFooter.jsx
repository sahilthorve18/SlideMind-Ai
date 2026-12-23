import { Link } from 'react-router-dom'
import { useApp } from '../../context/AppContext'

export default function SiteFooter() {
  const { setCommandPaletteOpen } = useApp()
  const link = 'rounded transition-colors hover:text-[#F4E6D3]'
  return (
    <footer className="relative z-10 mt-20 border-t border-white/[0.07] py-7 text-[13px] text-[#9A9BA1]">
      <div className="mx-auto flex w-full max-w-7xl flex-col items-center justify-between gap-3 px-4 sm:px-6 md:flex-row md:px-12">
        <span>© {new Date().getFullYear()} SlideMind AI</span>
        <nav aria-label="Footer" className="flex items-center gap-6">
          <Link className={link} to="/privacy">Privacy</Link>
          <Link className={link} to="/terms">Terms</Link>
          <button type="button" onClick={() => setCommandPaletteOpen?.(true)} className={`${link} cursor-pointer`}>
            Shortcuts <kbd className="ml-1 font-mono text-[11px] text-[#C9C4BB]">Ctrl K</kbd>
          </button>
        </nav>
      </div>
    </footer>
  )
}
