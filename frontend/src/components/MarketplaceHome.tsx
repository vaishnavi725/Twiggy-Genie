import { useEffect, useMemo, useRef, useState } from 'react'
import {
  Clock,
  CloudRain,
  Lock,
  MapPin,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Star,
  Sun,
} from 'lucide-react'
import { api } from '../lib/api'
import { buildFoodSvgFallback, getCuisineImage } from '../lib/foodImages'
import type { ContextualSuggestionsResponse, Profile, Restaurant } from '../types'

const WEATHER_OPTIONS = [
  { id: 'auto', label: 'Auto' },
  { id: 'rainy', label: 'Rainy' },
  { id: 'hot', label: 'Hot' },
  { id: 'cold', label: 'Cool' },
  { id: 'clear', label: 'Clear' },
] as const

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']
const CUISINES = [
  'All',
  'Biryani',
  'South Indian',
  'North Indian',
  'Chinese',
  'Street Food',
  'Seafood',
  'Healthy',
  'Desserts',
]

type SortKey = 'rating' | 'eta' | 'price'

interface Props {
  profile: Profile
  onOpenRestaurant: (restaurant: Restaurant) => void
  onAskGenie: (prefill?: string) => void
}

function priceSymbols(band: number): string {
  const n = Math.min(4, Math.max(1, Math.round(band || 1)))
  return '₹'.repeat(n)
}

export function MarketplaceHome({ profile, onOpenRestaurant, onAskGenie }: Props) {
  const [city, setCity] = useState(profile.city)
  const [search, setSearch] = useState('')
  const [cuisine, setCuisine] = useState('All')
  const [vegOnly, setVegOnly] = useState(false)
  const [openOnly, setOpenOnly] = useState(false)
  const [minRating, setMinRating] = useState('')
  const [maxPriceBand, setMaxPriceBand] = useState('')
  const [maxEta, setMaxEta] = useState('')
  const [sortBy, setSortBy] = useState<SortKey>('rating')
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [weatherMode, setWeatherMode] = useState<string>('auto')
  const [suggestions, setSuggestions] = useState<ContextualSuggestionsResponse | null>(null)
  const [suggestionsLoading, setSuggestionsLoading] = useState(false)
  const reqRef = useRef(0)

  useEffect(() => {
    let active = true
    setSuggestionsLoading(true)
    void api
      .getSuggestions({ city, weather: weatherMode, limit: 4 })
      .then((res) => {
        if (active) setSuggestions(res)
      })
      .catch(() => {
        if (active) setSuggestions(null)
      })
      .finally(() => {
        if (active) setSuggestionsLoading(false)
      })
    return () => {
      active = false
    }
  }, [city, weatherMode])

  const displayName = (profile.full_name || '').trim() || profile.email.split('@')[0]

  useEffect(() => {
    const reqId = ++reqRef.current
    const timer = setTimeout(async () => {
      setLoading(true)
      setError('')
      try {
        const params: Record<string, string> = {
          city,
          open_only: String(openOnly),
          page_size: '40',
        }
        if (cuisine !== 'All') params.cuisine = cuisine
        if (search.trim()) params.search = search.trim()
        if (vegOnly) params.diet = 'veg'
        if (minRating) params.min_rating = minRating
        if (maxPriceBand) params.max_price_band = maxPriceBand
        if (maxEta) params.max_eta_minutes = maxEta

        const res = await api.searchRestaurants(params)
        if (reqId !== reqRef.current) return
        setRestaurants(res.items)
      } catch (e) {
        if (reqId !== reqRef.current) return
        setError(e instanceof Error ? e.message : 'Could not load restaurants')
      } finally {
        if (reqId === reqRef.current) setLoading(false)
      }
    }, search ? 250 : 0)

    return () => clearTimeout(timer)
  }, [city, cuisine, search, vegOnly, openOnly, minRating, maxPriceBand, maxEta])

  const sorted = useMemo(() => {
    const list = [...restaurants]
    if (sortBy === 'eta') {
      list.sort((a, b) => (a.eta_minutes ?? 999) - (b.eta_minutes ?? 999))
    } else if (sortBy === 'price') {
      list.sort((a, b) => a.price_band - b.price_band || b.rating - a.rating)
    } else {
      list.sort((a, b) => b.rating - a.rating || (a.eta_minutes ?? 999) - (b.eta_minutes ?? 999))
    }
    return list
  }, [restaurants, sortBy])

  const clearFilters = () => {
    setSearch('')
    setCuisine('All')
    setVegOnly(false)
    setOpenOnly(false)
    setMinRating('')
    setMaxPriceBand('')
    setMaxEta('')
    setSortBy('rating')
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 pb-24 pt-5 sm:px-6 md:pt-7">
      {/* Warm Editorial Food-Delivery Hero */}
      <section className="rounded-3xl border border-steel bg-surface p-5 shadow-panel sm:p-7">
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-molten-soft px-3 py-1 text-[11px] font-bold text-molten">
              <Sparkles className="h-3.5 w-3.5" />
              Allergen & diet checks enforced on every dish
            </div>
            <h1 className="font-display text-3xl font-bold tracking-tight text-bone sm:text-4xl">
              Good food in <span className="text-molten">{city}</span>, {displayName}
            </h1>
            <p className="max-w-xl text-sm text-bone-muted">
              Browse real kitchens matched to your{' '}
              <strong className="font-semibold text-bone">{profile.diet}</strong> profile
              {profile.allergens.length > 0 ? (
                <>
                  {' '}
                  (blocking <strong className="font-semibold text-bone">{profile.allergens.join(', ')}</strong> &amp; unknown allergens)
                </>
              ) : null}
              .
            </p>
          </div>
          <button
            type="button"
            onClick={() => onAskGenie(search.trim() || undefined)}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-2xl bg-molten px-5 py-3 text-sm font-bold text-white shadow-fab transition hover:bg-molten-dark"
          >
            <Sparkles className="h-4 w-4" /> Ask Genie
          </button>
        </div>

        {/* City Selector + Large Search Bar */}
        <div className="mt-5 flex flex-col gap-2.5 sm:flex-row">
          <div className="flex items-center gap-2 rounded-2xl border border-steel bg-surface-raised px-3.5 py-2.5 sm:w-48">
            <MapPin className="h-4 w-4 shrink-0 text-molten" />
            <select
              aria-label="Select city"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="w-full bg-transparent text-sm font-semibold text-bone outline-none"
            >
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-1 items-center gap-2.5 rounded-2xl border border-steel bg-canvas px-4 py-2.5 focus-within:border-molten focus-within:ring-2 focus-within:ring-molten/15">
            <Search className="h-5 w-5 shrink-0 text-bone-dim" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search restaurants in your city..."
              aria-label="Search restaurants"
              className="w-full bg-transparent text-sm font-medium text-bone outline-none placeholder:text-bone-dim sm:text-base"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch('')}
                className="text-xs font-semibold text-bone-dim hover:text-bone"
              >
                Clear
              </button>
            )}
          </div>
        </div>

        {/* Cuisine Chips */}
        <div
          className="no-scrollbar mt-4 flex gap-2 overflow-x-auto pb-1"
          role="tablist"
          aria-label="Filter by cuisine"
        >
          {CUISINES.map((c) => {
            const active = cuisine === c
            return (
              <button
                key={c}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setCuisine(c)}
                className={`shrink-0 rounded-full border px-4 py-1.5 text-xs font-semibold transition ${
                  active
                    ? 'border-molten bg-molten text-white shadow-sm'
                    : 'border-steel bg-surface text-bone-muted hover:border-molten/50 hover:text-bone'
                }`}
              >
                {c}
              </button>
            )
          })}
        </div>
      </section>

      {/* Filters & Sorting Bar (real backend API filters) */}
      {suggestions && suggestions.suggestions.length > 0 && (
        <section
          aria-label="Time of day and weather suggestions"
          data-testid="contextual-suggestions-section"
          className="rounded-3xl border border-steel bg-surface p-4 shadow-sm sm:p-5"
        >
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="tabular-mono flex flex-wrap items-center gap-2 text-[10px] font-bold uppercase tracking-[0.08em] text-molten">
                <span className="inline-flex items-center gap-1 rounded-full bg-molten-soft px-2.5 py-0.5">
                  {suggestions.weather_condition === 'rainy' ? (
                    <CloudRain className="h-3 w-3" />
                  ) : (
                    <Sun className="h-3 w-3" />
                  )}
                  {suggestions.daypart_label} • {suggestions.ist_time} IST
                </span>
                {suggestions.weather_condition && (
                  <span className="rounded-full bg-surface-raised px-2.5 py-0.5 text-bone-muted">
                    {suggestions.weather_condition}
                    {suggestions.temperature_c !== null ? ` ${suggestions.temperature_c.toFixed(0)}°C` : ''}
                  </span>
                )}
              </div>
              <h2 className="mt-1 font-display text-xl font-bold text-bone">{suggestions.headline}</h2>
            </div>

            <div className="flex flex-wrap gap-1" role="group" aria-label="Weather preference">
              {WEATHER_OPTIONS.map((w) => (
                <button
                  key={w.id}
                  type="button"
                  data-testid={`weather-pill-${w.id}`}
                  aria-pressed={weatherMode === w.id}
                  onClick={() => setWeatherMode(w.id)}
                  className={`rounded-full border px-2.5 py-1 text-[10px] font-semibold transition ${
                    weatherMode === w.id
                      ? 'border-molten bg-molten text-white'
                      : 'border-steel bg-canvas text-bone-muted hover:border-molten/60'
                  }`}
                >
                  {w.label}
                </button>
              ))}
            </div>
          </div>

          <div className={`mt-3 grid gap-2.5 transition-opacity sm:grid-cols-2 lg:grid-cols-4 ${suggestionsLoading ? 'opacity-60' : 'opacity-100'}`}>
            {suggestions.suggestions.map((item) => (
              <button
                key={item.dish_id}
                type="button"
                onClick={() => onAskGenie(item.dish_name)}
                className="flex flex-col justify-between rounded-2xl border border-steel bg-canvas p-3 text-left transition hover:border-molten/70"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-bold text-bone">{item.dish_name}</span>
                    <span className="tabular-mono shrink-0 text-xs font-bold text-emeraldv">₹{item.price}</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-bone-muted">
                    {item.restaurant_name} • {item.cuisine}
                  </div>
                </div>
                <div className="mt-2 flex items-center justify-between gap-1 text-[10px]">
                  <span className="truncate font-medium text-molten">{item.why}</span>
                  <span className="tabular-mono shrink-0 text-bone-dim">
                    {item.is_orderable_now ? `~${item.eta_minutes}m` : 'After hours'}
                  </span>
                </div>
              </button>
            ))}
          </div>
        </section>
      )}

      <section
        aria-label="Filters and sorting"
        className="flex flex-wrap items-center gap-2 rounded-2xl border border-steel bg-surface px-3.5 py-2.5 shadow-sm"
      >
        <span className="inline-flex items-center gap-1.5 pr-1 text-xs font-bold text-bone">
          <SlidersHorizontal className="h-3.5 w-3.5 text-molten" /> Filters
        </span>

        <button
          type="button"
          onClick={() => setVegOnly((v) => !v)}
          aria-pressed={vegOnly}
          className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
            vegOnly
              ? 'border-emeraldv bg-emeraldv-soft text-emeraldv'
              : 'border-steel bg-canvas text-bone-muted hover:border-emeraldv/50'
          }`}
        >
          Veg only
        </button>

        <button
          type="button"
          onClick={() => setOpenOnly((v) => !v)}
          aria-pressed={openOnly}
          className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
            openOnly
              ? 'border-emeraldv bg-emeraldv-soft text-emeraldv'
              : 'border-steel bg-canvas text-bone-muted hover:border-emeraldv/50'
          }`}
        >
          Open now
        </button>

        <select
          aria-label="Minimum rating"
          value={minRating}
          onChange={(e) => setMinRating(e.target.value)}
          className="rounded-full border border-steel bg-canvas px-3 py-1.5 text-xs font-medium text-bone outline-none focus:border-molten"
        >
          <option value="">Rating: Any</option>
          <option value="4.0">Rating: 4.0+</option>
          <option value="4.3">Rating: 4.3+</option>
          <option value="4.5">Rating: 4.5+</option>
        </select>

        <select
          aria-label="Maximum price level"
          value={maxPriceBand}
          onChange={(e) => setMaxPriceBand(e.target.value)}
          className="rounded-full border border-steel bg-canvas px-3 py-1.5 text-xs font-medium text-bone outline-none focus:border-molten"
        >
          <option value="">Price: Any</option>
          <option value="1">Price: ₹</option>
          <option value="2">Price: Up to ₹₹</option>
          <option value="3">Price: Up to ₹₹₹</option>
        </select>

        <select
          aria-label="Maximum delivery time"
          value={maxEta}
          onChange={(e) => setMaxEta(e.target.value)}
          className="rounded-full border border-steel bg-canvas px-3 py-1.5 text-xs font-medium text-bone outline-none focus:border-molten"
        >
          <option value="">Delivery: Any</option>
          <option value="30">Under 30 min</option>
          <option value="45">Under 45 min</option>
          <option value="60">Under 60 min</option>
        </select>

        <div className="ml-auto flex items-center gap-2">
          <select
            aria-label="Sort restaurants"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as SortKey)}
            className="rounded-full border border-steel bg-surface-raised px-3 py-1.5 text-xs font-semibold text-bone outline-none focus:border-molten"
          >
            <option value="rating">Sort: Rating</option>
            <option value="eta">Sort: Fastest</option>
            <option value="price">Sort: Price low→high</option>
          </select>
        </div>
      </section>

      {error && (
        <div className="rounded-2xl border border-crimsonv/40 bg-crimsonv-soft px-4 py-3 text-sm font-medium text-crimsonv">
          {error}
        </div>
      )}

      {/* Restaurant Grid */}
      <section aria-label="Restaurants">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-display text-xl font-bold text-bone">
            {loading ? 'Finding kitchens...' : `${sorted.length} restaurant${sorted.length === 1 ? '' : 's'} in ${city}`}
          </h2>
          {(search || cuisine !== 'All' || vegOnly || openOnly || minRating || maxPriceBand || maxEta) && (
            <button
              type="button"
              onClick={clearFilters}
              className="text-xs font-semibold text-molten hover:underline"
            >
              Reset filters
            </button>
          )}
        </div>

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-busy="true">
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <div
                key={i}
                className="h-64 animate-pulse rounded-2xl border border-steel bg-surface"
              />
            ))}
          </div>
        ) : sorted.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-steel bg-surface p-10 text-center">
            <p className="font-display text-lg font-bold text-bone">No matching kitchens found</p>
            <p className="mt-1 text-sm text-bone-muted">
              Try clearing a filter, switching city, or asking Genie for safe alternatives.
            </p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              <button
                type="button"
                onClick={clearFilters}
                className="rounded-xl border border-steel bg-canvas px-4 py-2 text-xs font-semibold text-bone hover:border-molten"
              >
                Reset filters
              </button>
              <button
                type="button"
                onClick={() => onAskGenie()}
                className="rounded-xl bg-molten px-4 py-2 text-xs font-bold text-white hover:bg-molten-dark"
              >
                Ask Genie
              </button>
            </div>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {sorted.map((r) => {
              const isClosed = !r.is_orderable_now
              return (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => onOpenRestaurant(r)}
                  className={`group flex flex-col overflow-hidden rounded-2xl border border-steel bg-surface text-left shadow-panel transition hover:-translate-y-0.5 hover:border-molten/60 ${
                    isClosed ? 'opacity-80' : ''
                  }`}
                >
                  <div className="relative aspect-[16/10] w-full overflow-hidden bg-surface-raised">
                    <img
                      src={getCuisineImage(r.cuisine, r.id)}
                      alt={`${r.name} — ${r.cuisine} (illustrative photo)`}
                      loading="lazy"
                      decoding="async"
                      onError={(e) => {
                        e.currentTarget.src = buildFoodSvgFallback(r.cuisine)
                      }}
                      className={`h-full w-full object-cover transition duration-300 group-hover:scale-105 ${
                        isClosed ? 'grayscale brightness-75' : ''
                      }`}
                    />
                    <div className="absolute left-2.5 top-2.5 flex flex-wrap items-center gap-1.5">
                      {r.is_orderable_now ? (
                        <span className="inline-flex items-center gap-1.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[10px] font-bold text-emeraldv shadow-sm">
                          <span className="h-1.5 w-1.5 rounded-full bg-emeraldv pulse-open" />
                          OPEN
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded-full bg-white/95 px-2.5 py-0.5 text-[10px] font-bold text-crimsonv shadow-sm">
                          <Lock className="h-2.5 w-2.5" /> CLOSED
                        </span>
                      )}
                      {r.injection_flagged && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-white/95 px-2 py-0.5 text-[10px] font-bold text-molten shadow-sm">
                          <ShieldCheck className="h-2.5 w-2.5" /> Sanitized
                        </span>
                      )}
                    </div>
                    <span className="absolute bottom-2 right-2 rounded bg-black/55 px-1.5 py-0.5 text-[9px] font-medium text-white backdrop-blur-sm">
                      Illustrative photo
                    </span>
                  </div>

                  <div className="flex flex-1 flex-col justify-between p-4">
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="truncate font-display text-lg font-bold text-bone">
                          {r.name}
                        </h3>
                        <span className="tabular-mono inline-flex shrink-0 items-center gap-1 rounded-lg bg-emeraldv-soft px-2 py-0.5 text-xs font-bold text-emeraldv">
                          <Star className="h-3 w-3 fill-emeraldv text-emeraldv" />
                          {r.rating}
                        </span>
                      </div>
                      <p className="mt-0.5 text-xs text-bone-muted">
                        {r.cuisine} · {r.open_hours}
                      </p>
                    </div>

                    <div className="mt-3 flex items-center justify-between border-t border-steel/70 pt-2.5 text-xs font-semibold text-bone-muted">
                      <span className="tabular-mono inline-flex items-center gap-1 text-bone">
                        <Clock className="h-3.5 w-3.5 text-molten" />~{r.eta_minutes} min
                      </span>
                      <span className="tabular-mono font-bold text-bone">
                        {priceSymbols(r.price_band)}
                        <span className="text-steel">{'₹'.repeat(Math.max(0, 4 - r.price_band))}</span>
                      </span>
                      {r.matching_safe_dishes != null && (
                        <span className="text-[11px] text-emeraldv">
                          {r.matching_safe_dishes} safe
                        </span>
                      )}
                    </div>
                  </div>
                </button>
              )
            })}
          </div>
        )}
      </section>
    </div>
  )
}
