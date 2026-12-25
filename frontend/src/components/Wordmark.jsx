import BrandLogo from './BrandLogo'

/* The logo with the name next to it. Put it in a `group` link or button, with `slide` from useLogoSlide, to make it react. */
export default function Wordmark({ size = 22, className = 'text-[19px]', slide }) {
  return (
    <span className={`inline-flex items-center gap-[0.5em] font-semibold leading-none tracking-[-0.045em] text-[#F4E6D3] ${className}`}>
      <BrandLogo size={size} slide={slide} />
      <span>
        slidemind
        <span className="font-normal text-[#9A9BA1] transition-colors duration-200 group-hover:text-[#F4E6D3]">.ai</span>
      </span>
    </span>
  )
}
