import { useEffect, useRef, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { ArrowRight, MessageSquare, ShieldCheck, Sparkles } from 'lucide-react'
import { api } from '../lib/api'
import { buildFoodSvgFallback, getCuisineImage, getDishImage } from '../lib/foodImages'
import { ChefRobotSvg } from './ChefRobotSvg'
import type { Profile } from '../types'

export interface OrbitDishItem {
  dishId: string
  dishName: string
  restaurantId: string
  restaurantName: string
  city: string
  cuisine: string
  price: number
  image: string
  allergensKnown: boolean
  jainFriendly: boolean
  isOpenNow: boolean
}

interface Props {
  profile: Profile
  playIntroSequence: boolean
  onSequenceComplete: () => void
  onSelectDish: (item: OrbitDishItem) => void
  onAskGenie: () => void
  onSkip: () => void
}

const TARGET_MIN = 6
const TARGET_MAX = 8

/**
 * Animated circular home screen shown after login:
 * 1. One project restaurant image zooms into center (~1.1s)
 * 2. Fades into the original waving/blinking AI Chef Robot greeting the user (~2.2s)
 * 3. 6-8 strictly safe dishes (loaded via existing backend diet/allergen filter)
 *    fly out from the chef into a slowly rotating upright circular gallery (~4.0s).
 */
export function ChefOrbitHome({
  profile,
  playIntroSequence,
  onSequenceComplete,
  onSelectDish,
  onAskGenie,
  onSkip,
}: Props) {
  const prefersReduced = useReducedMotion()
  const animateIntro = playIntroSequence && !prefersReduced

  const [stage, setStage] = useState<'zoom' | 'chef' | 'orbit'>(
    animateIntro ? 'zoom' : 'orbit',
  )
  const [items, setItems] = useState<OrbitDishItem[]>([])
  const [showingAfterHoursPreview, setShowingAfterHoursPreview] = useState(false)
  const [loading, setLoading] = useState(true)
  const [angleDeg, setAngleDeg] = useState(0)
  const [isPaused, setIsPaused] = useState(false)
  const [hoveredItem, setHoveredItem] = useState<OrbitDishItem | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const lastFrameRef = useRef<number | null>(null)

  const displayName = (profile.full_name || '').trim() || profile.email.split('@')[0]
  const hasAllergies = profile.allergens.length > 0

  // Fetch 6-8 strictly SAFE dishes using the existing backend filtering logic
  useEffect(() => {
    let cancelled = false
    const loadSafeDishes = async () => {
      setLoading(true)
      try {
        const restResp = await api.searchRestaurants({
          city: profile.city,
          open_only: 'true',
          page_size: '20',
        })
        const picked: OrbitDishItem[] = []
        const seenNames = new Set<string>()
        const seenDishIds = new Set<string>()
        let usedAfterHoursFallback = false

        const collectFromRestaurants = async (
          rests: typeof restResp.items,
          requireUniqueBaseName: boolean,
        ) => {
          const candidates = rests.filter((r) => r.is_open).slice(0, 4)
          if (candidates.length === 0) return
          // Fetch top candidate menus in parallel (avoids sequential RTT waterfall)
          const menuResults = await Promise.all(
            candidates.map((r) => api.getMenu(r.id, false).then((m) => ({ r, m })).catch(() => null)),
          )
          for (const entry of menuResults) {
            if (!entry || picked.length >= TARGET_MAX) break
            const { r, m: menuResp } = entry
            for (const d of menuResp.dishes) {
              if (picked.length >= TARGET_MAX) break
              // Defense-in-depth: never display anything unconfirmed or disallowed
              if (!d.allowed_for_user) continue
              if (hasAllergies && !d.allergens_known) continue
              if (seenDishIds.has(d.id)) continue
              const baseKey = d.name.replace(/\s*\([^)]*\)\s*/g, '').trim().toLowerCase()
              if (requireUniqueBaseName && seenNames.has(baseKey) && rests.length > 3) continue
              seenDishIds.add(d.id)
              seenNames.add(baseKey)
              picked.push({
                dishId: d.id,
                dishName: d.name,
                restaurantId: r.id,
                restaurantName: r.name,
                city: r.city,
                cuisine: r.cuisine,
                price: d.price,
                image: getDishImage(d.name, r.cuisine, r.id),
                allergensKnown: d.allergens_known,
                jainFriendly: d.jain_friendly,
                isOpenNow: r.is_orderable_now,
              })
            }
          }
          if (requireUniqueBaseName && picked.length < TARGET_MIN) {
            for (const entry of menuResults) {
              if (!entry || picked.length >= TARGET_MAX) break
              const { r, m: menuResp } = entry
              for (const d of menuResp.dishes) {
                if (picked.length >= TARGET_MAX) break
                if (!d.allowed_for_user) continue
                if (hasAllergies && !d.allergens_known) continue
                if (seenDishIds.has(d.id)) continue
                seenDishIds.add(d.id)
                picked.push({
                  dishId: d.id,
                  dishName: d.name,
                  restaurantId: r.id,
                  restaurantName: r.name,
                  city: r.city,
                  cuisine: r.cuisine,
                  price: d.price,
                  image: getDishImage(d.name, r.cuisine, r.id),
                  allergensKnown: d.allergens_known,
                  jainFriendly: d.jain_friendly,
                  isOpenNow: r.is_orderable_now,
                })
              }
            }
          }
        }

        if (restResp.items.length > 0) {
          await collectFromRestaurants(restResp.items, true)
        }

        // Honest late-night fallback (e.g. after 23:00 IST in Bengaluru/Delhi/Pune):
        // show strictly diet/allergen-safe menu items marked with their real open/closed status.
        if (picked.length < TARGET_MIN) {
          const allResp = await api.searchRestaurants({
            city: profile.city,
            open_only: 'false',
            page_size: '20',
          })
          await collectFromRestaurants(allResp.items, true)
          if (picked.length > 0) usedAfterHoursFallback = true
        }

        if (!cancelled) {
          setItems(picked)
          setShowingAfterHoursPreview(usedAfterHoursFallback)
        }
      } catch {
        if (!cancelled) setItems([])
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void loadSafeDishes()
    return () => {
      cancelled = true
    }
  }, [profile.city, profile.diet, profile.allergens.join(',')])

  // ~4-second cinematic intro sequence (zoom -> chef -> orbit)
  useEffect(() => {
    if (!animateIntro) {
      setStage('orbit')
      onSequenceComplete()
      return
    }
    const t1 = window.setTimeout(() => setStage('chef'), 1150)
    const t2 = window.setTimeout(() => setStage('orbit'), 2350)
    const t3 = window.setTimeout(() => onSequenceComplete(), 4000)
    return () => {
      window.clearTimeout(t1)
      window.clearTimeout(t2)
      window.clearTimeout(t3)
    }
  }, [animateIntro, onSequenceComplete])

  // Slow continuous rotation via requestAnimationFrame; pauses on hover, focus, selection, or reduced motion
  useEffect(() => {
    if (prefersReduced || stage !== 'orbit' || isPaused || selectedId) {
      lastFrameRef.current = null
      return
    }
    let raf = 0
    const tick = (ts: number) => {
      if (lastFrameRef.current !== null) {
        const dt = Math.min(ts - lastFrameRef.current, 100)
        // ~9.5 deg/sec => ~38s per full smooth revolution
        setAngleDeg((prev) => (prev + (dt / 1000) * 9.5) % 360)
      }
      lastFrameRef.current = ts
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [prefersReduced, stage, isPaused, selectedId])

  // Escape key skips directly to chat
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onSkip()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onSkip])

  const handleDishClick = (item: OrbitDishItem) => {
    if (selectedId) return
    if (prefersReduced) {
      onSelectDish(item)
      return
    }
    setSelectedId(item.dishId)
    setIsPaused(true)
    window.setTimeout(() => onSelectDish(item), 380)
  }

  const heroIntroImage = items[0]?.image || getCuisineImage('North Indian')

  return (
    <section
      data-testid="chef-orbit-home"
      className="relative flex min-h-[calc(100vh-56px)] flex-col items-center justify-center overflow-hidden bg-canvas px-4 py-6 text-bone"
    >
      {/* Ambient saffron & emerald radial wash */}
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_50%_46%,rgba(255,92,26,0.16),transparent_42%),radial-gradient(circle_at_25%_20%,rgba(0,208,132,0.08),transparent_45%)]" />

      {/* Top safety & Skip strip */}
      <div className="absolute inset-x-0 top-3 z-30 flex items-center justify-between px-4 md:px-8">
        <div className="tabular-mono inline-flex items-center gap-1.5 rounded-full border border-emeraldv/40 bg-surface/90 px-3 py-1 text-[10px] font-semibold text-emeraldv backdrop-blur">
          <ShieldCheck className="h-3.5 w-3.5" />
          Safe for {profile.diet}
          {hasAllergies ? ` • no ${profile.allergens.join(', ')}` : ''}
          {!loading ? ` • ${items.length} verified` : ''}
          {showingAfterHoursPreview ? ' • after-hours preview' : ''}
        </div>
        <button
          type="button"
          onClick={onSkip}
          className="rounded-lg border border-steel bg-surface/90 px-3.5 py-1.5 text-xs font-semibold uppercase tracking-[0.06em] text-bone transition hover:border-molten hover:text-molten focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-molten"
        >
          Skip
        </button>
      </div>

      {/* Stage 1: Restaurant image zooms into center */}
      {stage === 'zoom' && (
        <motion.div
          data-testid="chef-intro-zoom"
          initial={{ opacity: 0, scale: 0.35 }}
          animate={{ opacity: 1, scale: 1.05 }}
          exit={{ opacity: 0, scale: 1.15 }}
          transition={{ duration: 1.05, ease: [0.22, 1, 0.36, 1] }}
          className="relative z-20 h-64 w-80 overflow-hidden rounded-3xl border border-molten/60 shadow-core md:h-72 md:w-96"
        >
          <img
            src={heroIntroImage}
            alt="Featured kitchen dish"
            onError={(e) => {
              e.currentTarget.src = buildFoodSvgFallback('TWIGGY GENIE')
            }}
            className="h-full w-full object-cover"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-canvas/85 via-transparent to-transparent" />
          <div className="tabular-mono absolute bottom-3 left-4 text-[11px] uppercase tracking-[0.12em] text-molten">
            Entering {profile.city} Kitchen...
          </div>
        </motion.div>
      )}

      {/* Stage 2 & 3: Chef Center + Upright Rotating Orbit (Desktop) */}
      {stage !== 'zoom' && (
        <div className="relative flex w-full max-w-5xl flex-1 flex-col items-center justify-center pt-10">
          {/* Desktop circular orbit container */}
          <div
            className="relative hidden md:flex md:h-[580px] md:w-[580px] md:items-center md:justify-center"
            onMouseEnter={() => setIsPaused(true)}
            onMouseLeave={() => {
              setIsPaused(false)
              setHoveredItem(null)
            }}
          >
            {/* Orbit track rings */}
            <div className="pointer-events-none absolute h-[452px] w-[452px] rounded-full border border-dashed border-steel/90" />
            <div className="pointer-events-none absolute h-[320px] w-[320px] rounded-full border border-steel/45" />

            {/* Explicit loading indicator while safe dishes fetch */}
            {stage === 'orbit' && loading && items.length === 0 && (
              <div
                role="status"
                aria-live="polite"
                data-testid="orbit-loading-state"
                className="pointer-events-none absolute top-4 z-30 inline-flex items-center gap-2 rounded-full border border-molten/50 bg-surface/95 px-4 py-1.5 text-[11px] font-medium text-bone shadow-panel backdrop-blur"
              >
                <span className="h-3 w-3 animate-spin rounded-full border-2 border-molten border-t-transparent" />
                Loading verified safe dishes for {profile.city}...
              </div>
            )}

            {/* Orbiting dishes — positioned via sin/cos so every image & label stays UPRIGHT */}
            {stage === 'orbit' &&
              items.map((item, idx) => {
                const count = Math.max(items.length, 1)
                const baseAngle = (idx / count) * 360 - 90
                const thetaRad = ((baseAngle + angleDeg) * Math.PI) / 180
                const radius = 264
                const isSelected = selectedId === item.dishId
                const isHovered = hoveredItem?.dishId === item.dishId
                const x = isSelected ? 0 : Math.cos(thetaRad) * radius
                const y = isSelected ? 0 : Math.sin(thetaRad) * radius

                return (
                  <motion.button
                    key={item.dishId}
                    type="button"
                    data-testid={`orbit-item-${idx}`}
                    data-dish-id={item.dishId}
                    aria-label={`${item.dishName} from ${item.restaurantName}, ₹${item.price}. Click to draft in chat.`}
                    onClick={() => handleDishClick(item)}
                    onMouseEnter={() => {
                      setIsPaused(true)
                      setHoveredItem(item)
                    }}
                    onMouseLeave={() => {
                      setIsPaused(false)
                      setHoveredItem(null)
                    }}
                    onFocus={() => {
                      setIsPaused(true)
                      setHoveredItem(item)
                    }}
                    onBlur={() => {
                      setIsPaused(false)
                      setHoveredItem(null)
                    }}
                    initial={animateIntro ? { x: 0, y: 0, scale: 0.25, opacity: 0 } : false}
                    animate={{
                      x,
                      y,
                      scale: isSelected ? 1.45 : isHovered ? 1.12 : 1,
                      opacity: selectedId && !isSelected ? 0.2 : 1,
                      zIndex: isSelected ? 50 : isHovered ? 40 : 20,
                    }}
                    transition={
                      isSelected
                        ? { duration: 0.36, ease: [0.22, 1, 0.36, 1] }
                        : isPaused || prefersReduced
                          ? { duration: 0 }
                          : animateIntro && angleDeg < 1
                            ? { duration: 0.8, delay: idx * 0.08, ease: [0.22, 1, 0.36, 1] }
                            : { duration: 0.16, ease: 'linear' }
                    }
                    className={`group absolute left-1/2 top-1/2 -ml-[58px] -mt-[58px] flex h-[116px] w-[116px] flex-col items-center justify-center rounded-2xl border p-1.5 text-center transition-shadow focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-molten ${
                      isHovered
                        ? 'border-molten bg-surface-raised shadow-[0_0_28px_-4px_rgba(255,92,26,0.65)]'
                        : 'border-steel bg-surface shadow-panel'
                    }`}
                  >
                    <div className="relative h-16 w-full overflow-hidden rounded-xl border border-steel/80 bg-canvas">
                      <img
                        src={item.image}
                        alt={item.dishName}
                        decoding="async"
                        onError={(e) => {
                          e.currentTarget.src = buildFoodSvgFallback(item.cuisine)
                        }}
                        className={`h-full w-full object-cover ${!item.isOpenNow ? 'grayscale brightness-75' : ''}`}
                      />
                      {!item.isOpenNow && (
                        <span className="tabular-mono absolute right-1 top-1 rounded bg-canvas/90 px-1 py-0.5 text-[7px] font-bold uppercase text-crimsonv">
                          Closed
                        </span>
                      )}
                    </div>
                    <span className="mt-1.5 line-clamp-1 w-full px-1 text-[10px] font-semibold leading-tight text-bone">
                      {item.dishName}
                    </span>
                    <span className="tabular-mono text-[9px] font-bold text-molten">₹{item.price}</span>
                  </motion.button>
                )
              })}

            {/* Center Chef Robot + Speech Bubble + Ask Genie CTA */}
            <motion.div
              initial={animateIntro ? { opacity: 0, scale: 0.82 } : false}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: animateIntro ? 0.65 : 0, ease: [0.22, 1, 0.36, 1] }}
              className="relative z-30 flex w-[224px] flex-col items-center text-center"
            >
              {/* Speech bubble updates dynamically on hover/focus */}
              <div
                data-testid="chef-speech-bubble"
                className="mb-2 min-h-[54px] w-full rounded-2xl border border-steel bg-surface/95 px-3.5 py-2.5 text-xs shadow-panel backdrop-blur"
              >
                {hoveredItem ? (
                  <div>
                    <div className="font-display text-sm font-bold text-bone">{hoveredItem.dishName}</div>
                    <div className="tabular-mono mt-0.5 text-[11px] font-semibold text-molten">
                      ₹{hoveredItem.price} • {hoveredItem.restaurantName}
                    </div>
                  </div>
                ) : (
                  <div className="font-medium text-bone">
                    Hi <span className="font-bold text-molten">{displayName}</span>, what are you craving?
                  </div>
                )}
              </div>

              <ChefRobotSvg reducedMotion={Boolean(prefersReduced)} className="h-36 w-36" />

              <button
                type="button"
                onClick={onAskGenie}
                className="mt-2 inline-flex items-center gap-2 rounded-xl bg-molten px-5 py-2.5 text-xs font-bold uppercase tracking-[0.08em] text-canvas shadow-core transition hover:bg-molten-dark focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bone"
              >
                <MessageSquare className="h-3.5 w-3.5" /> Ask Genie
              </button>
              <span className="tabular-mono mt-2 inline-flex items-center gap-1 text-[9px] uppercase tracking-[0.1em] text-bone-dim">
                <Sparkles className="h-3 w-3 text-emeraldv" />
                {isPaused || prefersReduced ? 'Orbit paused' : 'Hover any dish to inspect'}
              </span>
            </motion.div>
          </div>

          {/* Mobile View: Chef on top + swipeable safe-dish row below */}
          <div className="flex w-full flex-col items-center md:hidden">
            <div className="mb-2 w-full max-w-xs rounded-2xl border border-steel bg-surface px-4 py-2.5 text-center text-xs shadow-panel">
              {hoveredItem ? (
                <div>
                  <div className="font-display text-sm font-bold text-bone">{hoveredItem.dishName}</div>
                  <div className="tabular-mono text-[11px] font-semibold text-molten">
                    ₹{hoveredItem.price} • {hoveredItem.restaurantName}
                  </div>
                </div>
              ) : (
                <div className="font-medium text-bone">
                  Hi <span className="font-bold text-molten">{displayName}</span>, what are you craving?
                </div>
              )}
            </div>

            <ChefRobotSvg reducedMotion={Boolean(prefersReduced)} className="h-32 w-32" />

            <button
              type="button"
              onClick={onAskGenie}
              className="mt-2 inline-flex items-center gap-2 rounded-xl bg-molten px-5 py-2.5 text-xs font-bold uppercase tracking-[0.08em] text-canvas shadow-core"
            >
              Ask Genie <ArrowRight className="h-3.5 w-3.5" />
            </button>

            <div className="mt-6 w-full">
              <div className="tabular-mono mb-2 px-1 text-[10px] uppercase tracking-[0.1em] text-bone-dim">
                Safe picks in {profile.city} • Swipe →
              </div>
              <div className="flex snap-x snap-mandatory gap-3 overflow-x-auto pb-3 scrollbar-thin">
                {loading && items.length === 0 ? (
                  <div
                    role="status"
                    className="flex w-full items-center justify-center gap-2 rounded-2xl border border-dashed border-steel bg-surface/70 px-4 py-6 text-xs text-bone-muted"
                  >
                    <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-molten border-t-transparent" />
                    Loading verified safe dishes...
                  </div>
                ) : (
                  items.map((item, idx) => (
                  <button
                    key={item.dishId}
                    type="button"
                    data-testid={`mobile-orbit-item-${idx}`}
                    data-dish-id={item.dishId}
                    onClick={() => handleDishClick(item)}
                    className="w-40 shrink-0 snap-start overflow-hidden rounded-2xl border border-steel bg-surface text-left shadow-panel transition active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-molten"
                  >
                    <img
                      src={item.image}
                      alt={item.dishName}
                      decoding="async"
                      onError={(e) => {
                        e.currentTarget.src = buildFoodSvgFallback(item.cuisine)
                      }}
                      className="h-24 w-full object-cover"
                    />
                    <div className="p-2.5">
                      <div className="truncate text-xs font-semibold text-bone">{item.dishName}</div>
                      <div className="mt-0.5 flex items-center justify-between text-[10px]">
                        <span className="truncate text-bone-dim">{item.restaurantName}</span>
                        <span className="tabular-mono font-bold text-molten">₹{item.price}</span>
                      </div>
                    </div>
                  </button>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}
      <div className="pointer-events-none absolute bottom-2 right-4 z-20 hidden text-[10px] text-bone-dim/80 md:block">
        Food photos are illustrative (Wikimedia Commons · ATTRIBUTION.md).
      </div>
    </section>
  )
}
