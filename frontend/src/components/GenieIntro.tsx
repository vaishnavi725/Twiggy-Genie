import { useEffect, useState } from 'react'

const HERO_SCENES = [
  { src: '/images/hero-pizza.jpg', delay: '0.0s' },
  { src: '/images/chinese-1.jpg', delay: '2.5s' },
  { src: '/images/desserts-3.jpg', delay: '5.0s' },
  { src: '/images/street-food-1.jpg', delay: '7.5s' },
]

function isSlowNetwork(): boolean {
  if (typeof navigator === 'undefined') return false
  const conn = (navigator as Navigator & {
    connection?: { saveData?: boolean; effectiveType?: string }
  }).connection
  if (!conn) return false
  if (conn.saveData) return true
  return conn.effectiveType === 'slow-2g' || conn.effectiveType === '2g'
}

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

interface Props {
  imageSrc?: string
  onDone: () => void
  onOrderNow?: () => void
}

/**
 * Full-screen post-login Twiggy Genie Hero:
 * - 10s crossfading 4-scene food slideshow (pizza, noodles, dessert, puri; 0 MB video)
 * - Original stovetop SVG cooking animation (knob -> gas flame -> oil pour -> drop -> spin -> steam)
 * - 4-step rotating status captions, italic "Twiggy Genie", "Tell me what you're craving.",
 *   immediate "Order Now" button (opens Genie chat), and once-per-session "Skip" link.
 * - Falls back to still photo & final caption on slow networks or prefers-reduced-motion.
 */
export function GenieIntro({ onDone, onOrderNow }: Props) {
  const [stillMode] = useState<boolean>(() => prefersReducedMotion() || isSlowNetwork())
  const [activeIndex, setActiveIndex] = useState(0)

  // Silently preload background slides without blocking controls
  useEffect(() => {
    if (stillMode) return
    HERO_SCENES.slice(1).forEach((s) => {
      const img = new Image()
      img.decoding = 'async'
      img.src = s.src
    })
  }, [stillMode])

  // Track active slide index for accessibility / tests
  useEffect(() => {
    if (stillMode) return
    const timer = window.setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % HERO_SCENES.length)
    }, 2500)
    return () => window.clearInterval(timer)
  }, [stillMode])

  const handleOrder = () => {
    if (onOrderNow) onOrderNow()
    else onDone()
  }

  return (
    <main
      id="hero"
      data-testid="genie-intro-overlay"
      data-still-mode={stillMode ? 'true' : 'false'}
      data-active-scene={activeIndex}
      className="fixed inset-0 z-[9999] overflow-hidden bg-[#111] text-white"
    >
      {/* 4-scene 10s crossfade background */}
      {HERO_SCENES.map((scene, idx) => (
        <div
          key={scene.src}
          aria-hidden="true"
          className={`absolute inset-0 bg-cover bg-center ${
            stillMode
              ? idx === 0
                ? 'opacity-100'
                : 'opacity-0'
              : `opacity-0 tg-hero-slide ${idx === 0 ? 'tg-hero-slide-first' : ''}`
          }`}
          style={{
            backgroundImage: `url(${scene.src})`,
            animationDelay: scene.delay,
          }}
        />
      ))}

      {/* Dark scrim */}
      <div
        aria-hidden="true"
        className="absolute inset-0"
        style={{ background: 'linear-gradient(#0006, #000a)' }}
      />

      {/* Centered content */}
      <div className="relative flex h-full flex-col items-center justify-center px-5 text-center">
        {/* Original stovetop SVG cooking sequence */}
        <svg
          className="tg-cook"
          viewBox="0 0 300 225"
          role="img"
          aria-label="Animated stovetop cooking sequence"
        >
          {/* Rising steam */}
          <g className={stillMode ? 'opacity-100' : 'tg-steam-grp'}>
            <path
              className={stillMode ? 'opacity-40' : 'tg-st'}
              d="M124 102 C118 86, 130 70, 124 54"
              fill="none"
              stroke="#fff"
              strokeWidth="4"
              strokeLinecap="round"
            />
            <path
              className={stillMode ? 'opacity-40' : 'tg-st tg-st-2'}
              d="M150 96 C144 78, 156 62, 150 44"
              fill="none"
              stroke="#fff"
              strokeWidth="4"
              strokeLinecap="round"
            />
            <path
              className={stillMode ? 'opacity-40' : 'tg-st tg-st-3'}
              d="M176 102 C170 86, 182 70, 176 54"
              fill="none"
              stroke="#fff"
              strokeWidth="4"
              strokeLinecap="round"
            />
          </g>

          {/* Oil bottle tipping + pouring */}
          <g className={stillMode ? '' : 'tg-bottle'}>
            <rect x="46" y="42" width="28" height="44" rx="7" fill="#facc15" stroke="#fff" strokeWidth="2.5" />
            <rect x="54" y="28" width="12" height="16" rx="3" fill="#fde047" stroke="#fff" strokeWidth="2" />
            <rect x="56" y="22" width="8" height="6" rx="1.5" fill="#ff5a1f" />
          </g>
          <path
            className={stillMode ? 'opacity-0' : 'tg-pour'}
            pathLength="1"
            d="M104 68 Q128 96 146 130"
            fill="none"
            stroke="#facc15"
            strokeWidth="4"
            strokeLinecap="round"
          />

          {/* Stove base + rotating knob */}
          <rect x="74" y="176" width="152" height="42" rx="10" fill="#222" stroke="#555" strokeWidth="2.5" />
          <g className={stillMode ? '' : 'tg-knob'}>
            <circle cx="150" cy="198" r="14" fill="#3a3a3a" stroke="#fff" strokeWidth="2" />
            <line x1="150" y1="198" x2="150" y2="186" stroke="#ff5a1f" strokeWidth="3.5" strokeLinecap="round" />
          </g>
          <rect x="92" y="168" width="116" height="8" rx="4" fill="#444" />

          {/* Gas burner flames */}
          <g className={stillMode ? '' : 'tg-gas'}>
            <path d="M108 168 Q114 146 121 168" fill="#38bdf8" />
            <path d="M124 168 Q132 140 140 168" fill="#ff5a1f" />
            <path d="M142 168 Q150 136 158 168" fill="#facc15" />
            <path d="M160 168 Q168 140 176 168" fill="#ff5a1f" />
            <path d="M179 168 Q186 146 192 168" fill="#38bdf8" />
          </g>

          {/* Pan + shimmering oil + dropping/spinning ingredients */}
          <line x1="198" y1="132" x2="262" y2="116" stroke="#181818" strokeWidth="10" strokeLinecap="round" />
          <line x1="198" y1="132" x2="262" y2="116" stroke="#555" strokeWidth="2.5" strokeLinecap="round" />
          <ellipse cx="150" cy="134" rx="56" ry="15" fill="#181818" stroke="#666" strokeWidth="2.5" />
          <path d="M94 134 C94 164, 206 164, 206 134 Z" fill="#2a2a2a" stroke="#666" strokeWidth="2.5" />
          <ellipse
            className={stillMode ? 'opacity-80' : 'tg-oil'}
            cx="150"
            cy="134"
            rx="44"
            ry="8"
            fill="#facc15"
          />

          <g className={stillMode ? '' : 'tg-food'}>
            <g className={stillMode ? '' : 'tg-bit-0'}>
              <circle cx="132" cy="130" r="8" fill="#ef4444" stroke="#fff" strokeWidth="1.5" />
            </g>
            <g className={stillMode ? '' : 'tg-bit-1'}>
              <circle cx="152" cy="126" r="8.5" fill="#22c55e" stroke="#fff" strokeWidth="1.5" />
            </g>
            <g className={stillMode ? '' : 'tg-bit-2'}>
              <circle cx="169" cy="132" r="7.5" fill="#fb923c" stroke="#fff" strokeWidth="1.5" />
            </g>
          </g>
        </svg>

        {/* 4-stage rotating cooking status */}
        <p className="tg-hero-status font-medium text-white/90" aria-live="polite">
          <span>Turning on the burner...</span>
          <span>Pouring golden oil...</span>
          <span>Tossing fresh ingredients...</span>
          <span>Sizzling up your craving!</span>
        </p>

        <h1 className="m-0 font-display text-[clamp(34px,6vw,56px)] font-extrabold italic leading-tight text-white">
          Twiggy Genie
        </h1>
        <p className="mb-4 mt-2 text-[clamp(18px,3vw,30px)] font-medium text-white/95">
          Tell me what you&apos;re craving.
        </p>
        <button
          type="button"
          onClick={handleOrder}
          className="cursor-pointer rounded-[10px] border-0 bg-[#ff5a1f] px-[30px] py-[14px] text-[18px] font-bold text-white transition hover:-translate-y-0.5 hover:bg-[#e54b14] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
        >
          Order Now
        </button>
        <button
          type="button"
          onClick={onDone}
          className="mt-[18px] cursor-pointer border-0 bg-transparent text-[14px] font-medium text-white/90 underline underline-offset-4 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
        >
          Skip
        </button>

        <small className="absolute bottom-[10px] text-[11px] opacity-70">
          Illustrative CC-licensed food photography · see ATTRIBUTION.md
        </small>
      </div>
    </main>
  )
}
