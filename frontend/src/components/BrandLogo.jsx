// The same two shapes are in public/favicon.svg: change both together
export default function BrandLogo({ size = 18, className = 'text-[#FF8033]' }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 1024 1024"
      fill="currentColor"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
    >
      <path d="M1016 41C1016 172 955.5 264.5 822 326L252 594C177 553 140 467.5 140 390C140 195 298 41 495 41Z" />
      <path d="M776 417C887 464 946 545 946 661C946 841 765 983 538 983H8C8 863 84 756 209.5 694Z" />
    </svg>
  )
}
