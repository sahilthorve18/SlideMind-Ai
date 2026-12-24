import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import Magnetic from '../motion/Magnetic'
import { pop, spring } from '../motion/tokens'
import { Menu, X, Sparkles, Layers, FileText, Settings, FolderOpen } from 'lucide-react'
import { useApp } from '../context/AppContext'

export default function FloatingNavigation({
  onNavigate,
  currentView = 'home',
  onOpenDocuments,
  onOpenSettings,
  onOpenLogin,
}) {
  const { user, isPresenting } = useApp()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [hoveredTab, setHoveredTab] = useState(null)

  if (isPresenting) return null

  const handleNav = (view) => {
    setMobileMenuOpen(false)
    onNavigate?.(view)
  }

  const navItems = [
    {
      id: 'chat',
      label: 'Studio',
      icon: Sparkles,
      active: currentView === 'chat',
      onClick: () => handleNav('chat'),
    },
    {
      id: 'templates',
      label: 'Explore',
      icon: Layers,
      active: currentView === 'templates',
      onClick: () => handleNav('templates'),
    },
    {
      id: 'presentations',
      label: 'My Work',
      icon: FileText,
      active: currentView === 'presentations',
      onClick: () => handleNav('presentations'),
    },
    {
      id: 'resources',
      label: 'Resources',
      icon: FolderOpen,
      active: false,
      onClick: () => {
        if (onOpenDocuments) onOpenDocuments()
        else handleNav('home')
      },
    },
  ]

  return (
    <header className="fixed top-4 sm:top-6 left-1/2 -translate-x-1/2 w-[94%] max-w-6xl z-50 transition duration-300">
      {/* Obsidian Orange Liquid Glass Capsule */}
      <div className="liquid-glass-nav px-4 sm:px-6 py-2 sm:py-2.5 flex justify-between items-center w-full">
        {/* Brand Logotype */}
        <button
          onClick={() => handleNav('home')}
          className="flex items-center gap-2.5 group text-left cursor-pointer"
        >
          <div className="flex h-7 w-7 items-center justify-center rounded-full border border-white/[0.14] bg-white/[0.05] sm:h-8 sm:w-8">
            <span className="material-symbols-outlined text-[#F4E6D3] text-sm sm:text-base" data-icon="deployed_code">
              deployed_code
            </span>
          </div>
          <span className="text-sm sm:text-base text-[#F4E6D3] tracking-tight font-semibold">
            SlideMind<span className="text-[#F28C28] font-normal">.ai</span>
          </span>
        </button>

        {/* Desktop Middle Navigation Cluster with Luxury Spring Sliding Capsule */}
        <nav
          onMouseLeave={() => setHoveredTab(null)}
          aria-label="Main"
          className="relative hidden items-center gap-0.5 md:flex"
        >
          {navItems.map((item) => {
            const Icon = item.icon
            const isHovered = hoveredTab === item.id
            const isActive = item.active

            return (
              <button
                key={item.id}
                onClick={item.onClick}
                onMouseEnter={() => setHoveredTab(item.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`group relative z-10 flex cursor-pointer select-none items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[13px] font-medium transition-colors duration-150 ${
                  isActive
                    ? 'text-[#F4E6D3] font-semibold'
                    : isHovered
                    ? 'text-white'
                    : 'text-[#C5C0B8] hover:text-white'
                }`}
              >
                {/* Active Animated Background Pill */}
                {isActive && (
                  <motion.div
                    layoutId="nav-active-capsule"
                    className="absolute inset-0 z-[-1] rounded-full border border-white/[0.12] bg-white/[0.09] shadow-[inset_0_1px_0_rgba(255,255,255,0.14)]"
                    transition={spring.snappy}
                  />
                )}

                {/* Hover Animated Glow Pill */}
                <AnimatePresence>
                {isHovered && !isActive && (
                  <motion.div
                    layoutId="nav-hover-capsule"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="absolute inset-0 z-[-1] rounded-full bg-white/[0.05]"
                    transition={{ ...spring.snappy, opacity: { duration: 0.16 } }}
                  />
                )}
                </AnimatePresence>

                {/* Micro Icon with Dynamic Hover Physics */}
                <Icon
                  size={13}
                  className={isActive ? 'text-[#F28C28]' : 'text-[#9A9BA1] transition-colors group-hover:text-[#C9C4BB]'}
                />

                <span className="relative tracking-tight font-medium">
                  {item.label}
                </span>

              </button>
            )
          })}
        </nav>

        {/* Trailing Controls */}
        <div className="flex items-center gap-2 sm:gap-3">
          {user ? (
            <>
              {user?.google_connected && (
                <div className="hidden items-center gap-2 text-xs text-[#9A9BA1] lg:flex">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  <span>Google Slides connected</span>
                </div>
              )}

              {/* Guest Upgrade / Sign In CTA */}
              {user?.email?.startsWith('guest_') && (
                <button
                  onClick={() => onOpenLogin?.()}
                  className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold text-[#101114] bg-[#F28C28] hover:bg-[#F28C28]/90 transition cursor-pointer shadow-xs"
                >
                  Sign In
                </button>
              )}

              <button
                onClick={onOpenSettings}
                aria-label="Settings"
                className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-full text-[#C9C4BB] transition-colors hover:bg-white/[0.08] hover:text-[#F4E6D3]"
              >
                <span className="material-symbols-outlined text-base sm:text-lg" data-icon="tune">
                  tune
                </span>
              </button>

              {/* User Avatar */}
              <div
                onClick={onOpenSettings}
                className="relative cursor-pointer"
                title={user?.email || 'Profile'}
              >
                <div className="flex h-7 w-7 items-center justify-center overflow-hidden rounded-full border border-white/[0.16] bg-white/[0.08] text-xs font-medium text-[#F4E6D3] sm:h-8 sm:w-8">
                  {(user?.name || user?.email || 'U')[0].toUpperCase()}
                </div>
              </div>
            </>
          ) : (
            <div className="flex items-center gap-1.5 sm:gap-2">
              <button
                onClick={() => onOpenLogin?.()}
                className="whitespace-nowrap px-2 sm:px-3.5 py-1.5 rounded-full text-xs sm:text-sm font-medium text-[#C5C0B8] hover:text-[#F4E6D3] hover:bg-white/[0.08] transition cursor-pointer"
              >
                Sign In
              </button>
              <Magnetic>
                <button
                  onClick={() => onOpenLogin?.()}
                  className="liquid-glass-btn-primary whitespace-nowrap px-3 sm:px-4 py-1.5 rounded-full text-xs sm:text-sm font-semibold cursor-pointer"
                >
                  Get Started
                </button>
              </Magnetic>
            </div>
          )}

          {/* Mobile Hamburger Button */}
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            aria-label="Toggle Navigation Menu"
            className="md:hidden w-8 h-8 rounded-full flex items-center justify-center border border-white/[0.12] bg-white/[0.05] text-[#F4E6D3] hover:bg-white/10 transition-colors cursor-pointer"
          >
            {mobileMenuOpen ? <X size={16} /> : <Menu size={16} />}
          </button>
        </div>
      </div>

      {/* Mobile menu */}
      <AnimatePresence>
      {mobileMenuOpen && (
        <motion.div {...pop} style={{ transformOrigin: 'top right' }} className="liquid-glass-popover mt-2 p-2 md:hidden">
          <nav aria-label="Main" className="flex flex-col gap-0.5">
            {navItems.map((item) => {
              const Icon = item.icon
              return (
                <button
                  key={item.id}
                  aria-current={item.active ? 'page' : undefined}
                  onClick={() => {
                    setMobileMenuOpen(false)
                    item.onClick()
                  }}
                  className={`flex h-11 cursor-pointer items-center gap-3 rounded-lg px-3 text-[15px] font-medium transition-colors ${
                    item.active ? 'bg-white/[0.08] text-[#F4E6D3]' : 'text-[#C9C4BB] hover:bg-white/[0.05] hover:text-[#F4E6D3]'
                  }`}
                >
                  <Icon size={16} className={item.active ? 'text-[#F28C28]' : 'text-[#9A9BA1]'} />
                  <span>{item.label}</span>
                </button>
              )
            })}
            <button
              onClick={() => {
                setMobileMenuOpen(false)
                onOpenSettings?.()
              }}
              className="mt-1 flex h-11 cursor-pointer items-center gap-3 rounded-lg border-t border-white/[0.07] px-3 text-[15px] font-medium text-[#C9C4BB] transition-colors hover:bg-white/[0.05] hover:text-[#F4E6D3]"
            >
              <Settings size={16} className="text-[#9A9BA1]" />
              <span>Settings</span>
            </button>
          </nav>
        </motion.div>
      )}
      </AnimatePresence>
    </header>
  )
}
