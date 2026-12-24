import { useEffect, useState } from 'react'

interface Scene {
  src: string
  alt: string
  zoomClass: 'tg-hero-zoom-a' | 'tg-hero-zoom-b'
}

const HERO_SCENES: Scene[] = [
  { src: '/images/hero-pizza.jpg', alt: 'Margherita pizza', zoomClass: 'tg-hero-zoom-a' },
  { src: '/images/chinese-1.jpg', alt: 'Indo-Chinese hakka noodles', zoomClass: 'tg-hero-zoom-b' },
  { src: '/images/desserts-3.jpg', alt: 'Chocolate brownie dessert', zoomClass: 'tg-hero-zoom-a' },
  { src: '/images/street-food-1.jpg', alt: 'Crispy puri street food', zoomClass: 'tg-hero-zoom-b' },
]

const SCENE_DURATION_MS = 2500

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
 * Full-screen post-login food hero replacing the earlier canvas intro.
 * - 4 short food scenes (pizza, noodles, dessert, puri), ~2.5s each with slow zoom/pan & crossfade.
 * - Shows a still photo on slow networks (saveData / 2g) or prefers-reduced-motion.
 * - Uses existing CC-licensed photos (0 MB video); "Order Now" & "Skip" work immediately.
 */
export function GenieIntro({ onDone, onOrderNow }: Props) {
  const [stillMode] = useState<boolean>(() => prefersReducedMotion() || isSlowNetwork())
  const [activeIndex, setActiveIndex] = useState(0)
  const [cycle, setCycle] = useState(0)

  // Silently preload remaining scenes in the background (never blocks buttons)
  useEffect(() => {
    if (stillMode) return
    HERO_SCENES.slice(1).forEach((s) => {
      const img = new Image()
      img.decoding = 'async'
      img.src = s.src
    })
  }, [stillMode])

  useEffect(() => {
    if (stillMode) return
    const timer = window.setInterval(() => {
      setActiveIndex((prev) => {
        const next = (prev + 1) % HERO_SCENES.length
        return next
      })
      setCycle((c) => c + 1)
    }, SCENE_DURATION_MS)
    return () => window.clearInterval(timer)
  }, [stillMode])

  const handleOrder = () => {
    if (onOrderNow) onOrderNow()
    else onDone()
  }

  return (
    <div
      id="intro"
      data-testid="genie-intro-overlay"
      data-still-mode={stillMode ? 'true' : 'false'}
      data-active-scene={activeIndex}
      className="fixed inset-0 z-[9999] flex flex-col items-center justify-center overflow-hidden bg-[#140E0A] text-white"
    >
      {/* Background Scenes */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
        {stillMode ? (
          <img
            src={HERO_SCENES[0].src}
            alt=""
            decoding="async"
            className="h-full w-full object-cover"
          />
        ) : (
          HERO_SCENES.map((scene, idx) => {
            const isActive = idx === activeIndex
            return (
              <img
                key={isActive ? `${scene.src}-${cycle}` : scene.src}
                src={scene.src}
                alt=""
                decoding="async"
                loading={idx === 0 ? 'eager' : 'lazy'}
                className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-700 ease-in-out ${
                  isActive ? `opacity-100 ${scene.zoomClass}` : 'opacity-0'
                }`}
              />
            )
          })
        )}
        {/* Dark scrim for crisp readability */}
        <div
          className="absolute inset-0"
          style={{
            background:
              'radial-gradient(circle at 50% 48%, rgba(20,14,10,0.45) 0%, rgba(20,14,10,0.74) 75%, rgba(20,14,10,0.86) 100%)',
          }}
        />
      </div>

      {/* Skip link */}
      <button
        type="button"
        onClick={onDone}
        className="absolute right-5 top-5 z-20 rounded-full px-3.5 py-1.5 text-sm font-semibold text-white/90 underline underline-offset-4 transition hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white sm:right-8 sm:top-7"
      >
        Skip
      </button>

      {/* Center Content */}
      <div className="relative z-10 mx-auto max-w-xl px-6 text-center">
        <h1 className="font-display text-5xl font-extrabold tracking-tight text-white drop-shadow sm:text-6xl md:text-7xl">
          Twiggy Genie
        </h1>
        <p className="mt-3 text-lg font-medium text-white/90 drop-shadow-sm sm:text-xl">
          Tell me what you&apos;re craving.
        </p>
        <div className="mt-8">
          <button
            type="button"
            onClick={handleOrder}
            className="inline-flex items-center justify-center rounded-full bg-molten px-9 py-3.5 text-base font-bold text-white shadow-fab transition hover:scale-[1.02] hover:bg-molten-dark focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white active:scale-[0.99]"
          >
            Order Now
          </button>
        </div>

        {/* Subtle scene indicator dots */}
        {!stillMode && (
          <div className="mt-8 flex items-center justify-center gap-2" aria-hidden="true">
            {HERO_SCENES.map((scene, idx) => (
              <span
                key={scene.src}
                className={`h-1.5 rounded-full transition-all duration-300 ${
                  idx === activeIndex ? 'w-7 bg-molten' : 'w-1.5 bg-white/45'
                }`}
              />
            ))}
          </div>
        )}
      </div>

      {/* Small illustrative attribution notice */}
      <div className="pointer-events-none absolute bottom-4 left-0 right-0 z-10 text-center text-[10px] tracking-wide text-white/55">
        Illustrative CC-licensed food photography · see ATTRIBUTION.md
      </div>
    </div>
  )
}
