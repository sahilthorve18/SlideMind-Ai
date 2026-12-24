import { useEffect } from 'react'
import { Link } from 'react-router-dom'

export default function NotFound() {
  useEffect(() => {
    const title = document.title
    document.title = 'Page not found · SlideMind AI'
    return () => {
      document.title = title
    }
  }, [])
  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-6 text-center">
      <h1 className="display-title !text-[clamp(2.25rem,6vw,4rem)]">This page does not exist.</h1>
      <p className="mt-4 max-w-md text-base leading-relaxed text-[#C9C4BB]">
        The address may have a typo, or the page has moved.
      </p>
      <Link to="/" className="liquid-glass-btn-primary mt-8 rounded-full px-6 py-3 text-sm font-semibold text-[#14100A]">
        Go to the start page
      </Link>
    </div>
  )
}
