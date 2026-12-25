import BrandLogo from './BrandLogo'

/* The logo with the name next to it. Pass `slide` from useLogoSlide to make it react. */
export default function Wordmark({ size = 22, className = 'text-[19px]', slide }) {
  return (
    <span className={`inline-flex items-center gap-[0.5em] font-semibold leading-none tracking-[-0.045em] text-[#F4E6D3] ${className}`}>
      <BrandLogo size={size} slide={slide} />
      <span>slidemind</span>
    </span>
  )
}
