import { useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertTriangle,
  Clock,
  Flame,
  Lock,
  Minus,
  Plus,
  Search,
  ShieldAlert,
  ShieldCheck,
  ShoppingBag,
  Star,
  Utensils,
} from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { useI18n } from '../i18n'
import { buildFoodSvgFallback, getCuisineImage, getDishImage } from '../lib/foodImages'
import { VegMark } from './VegMark'
import type { CartSummary, Dish, Restaurant } from '../types'

interface Props {
  defaultCity: string
  onCartUpdated: (cart: CartSummary) => void
  cart?: CartSummary | null
  initialRestaurantId?: string | null
  onInitialRestaurantConsumed?: () => void
  onOpenCartPreview?: () => void
}

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']

const MENU_CATEGORIES = [
  'Biryani & Rice',
  'Mains',
  'South Indian',
  'Chinese',
  'Street Food',
  'Healthy',
  'Desserts',
] as const

type MenuCategory = (typeof MENU_CATEGORIES)[number]

function classifyDishCategory(dishName: string, cuisine: string): MenuCategory {
  const n = dishName.toLowerCase()
  const c = cuisine.toLowerCase()
  if (/brownie|gulab|jamun|rasmalai|custard|chikki|halwa|kheer|sweet/.test(n) || c.includes('dessert')) {
    return 'Desserts'
  }
  if (/biryani|fried rice|jeera rice|pulao|lemon rice|rice/.test(n) || c.includes('biryani')) {
    return 'Biryani & Rice'
  }
  if (/dosa|idli|vada|upma|uttapam|sambar|appam|pongal/.test(n) || c.includes('south')) {
    return 'South Indian'
  }
  if (/noodle|manchurian|schezwan|chilli|momos|hakka|spring roll|kung pao/.test(n) || c.includes('chinese')) {
    return 'Chinese'
  }
  if (/chaat|puri|bhel|pav|dabeli|roll|samosa|pakora|tikki|bhature/.test(n) || c.includes('street')) {
    return 'Street Food'
  }
  if (/salad|quinoa|sprouts|khichdi|oats|soup|bowl|grilled/.test(n) || c.includes('healthy')) {
    return 'Healthy'
  }
  return 'Mains'
}

export function DiscoverPage({
  defaultCity,
  onCartUpdated,
  cart,
  initialRestaurantId,
  onInitialRestaurantConsumed,
  onOpenCartPreview,
}: Props) {
  const { t } = useI18n()
  const [city, setCity] = useState(defaultCity)
  const [query, setQuery] = useState('')
  const [openOnly, setOpenOnly] = useState(true)
  const [vegOnly, setVegOnly] = useState(false)
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [selected, setSelected] = useState<Restaurant | null>(null)
  const [dishes, setDishes] = useState<Dish[]>([])
  const [excludedCount, setExcludedCount] = useState(0)
  const [activeCategory, setActiveCategory] = useState<string>('All')
  const [toast, setToast] = useState('')
  const [replacePrompt, setReplacePrompt] = useState<{ dish: Dish; restaurantName: string; message: string } | null>(null)
  const [loading, setLoading] = useState(false)
  const [menuLoading, setMenuLoading] = useState(false)
  const listReqRef = useRef(0)
  const menuReqRef = useRef(0)

  const qtyByDishId = useMemo(() => {
    const map: Record<string, number> = {}
    for (const it of cart?.items || []) {
      map[it.dish_id] = it.quantity
    }
    return map
  }, [cart?.items])

  const loadRestaurants = async (overrideQuery?: string) => {
    const reqId = ++listReqRef.current
    const activeQuery = overrideQuery !== undefined ? overrideQuery : query
    setLoading(true)
    try {
      const params: Record<string, string> = {
        city,
        open_only: String(openOnly),
        page_size: '25',
      }
      if (activeQuery) params.search = activeQuery
      if (vegOnly) params.diet = 'veg'
      const res = await api.searchRestaurants(params)
      if (reqId !== listReqRef.current) return
      setRestaurants(res.items)
    } catch (e) {
      if (reqId !== listReqRef.current) return
      setToast(e instanceof Error ? e.message : 'Failed to load restaurants')
    } finally {
      if (reqId === listReqRef.current) setLoading(false)
    }
  }

  const prevQueryRef = useRef(query)
  useEffect(() => {
    const queryChanged = prevQueryRef.current !== query
    prevQueryRef.current = query
    if (!queryChanged) {
      void loadRestaurants(query)
      return
    }
    const timer = setTimeout(() => {
      void loadRestaurants(query)
    }, 300)
    return () => clearTimeout(timer)
  }, [city, openOnly, vegOnly, query])

  const openMenu = async (r: Restaurant) => {
    const reqId = ++menuReqRef.current
    setSelected(r)
    setDishes([])
    setExcludedCount(0)
    setActiveCategory('All')
    setMenuLoading(true)
    try {
      const res = await api.getMenu(r.id, true)
      if (reqId !== menuReqRef.current) return
      setDishes(res.dishes)
      setExcludedCount(res.excluded_count)
    } catch (e) {
      if (reqId !== menuReqRef.current) return
      setToast(e instanceof Error ? e.message : 'Failed to load menu')
    } finally {
      if (reqId === menuReqRef.current) setMenuLoading(false)
    }
  }

  useEffect(() => {
    if (!initialRestaurantId) return
    let cancelled = false
    const openById = async () => {
      const reqId = ++menuReqRef.current
      setMenuLoading(true)
      try {
        const res = await api.getMenu(initialRestaurantId, true)
        if (cancelled || reqId !== menuReqRef.current) return
        setSelected(res.restaurant)
        setDishes(res.dishes)
        setExcludedCount(res.excluded_count)
        setActiveCategory('All')
        onInitialRestaurantConsumed?.()
      } catch (e) {
        if (!cancelled) setToast(e instanceof Error ? e.message : 'Failed to load menu')
      } finally {
        if (!cancelled && reqId === menuReqRef.current) setMenuLoading(false)
      }
    }
    void openById()
    return () => {
      cancelled = true
    }
  }, [initialRestaurantId, onInitialRestaurantConsumed])

  const handleAdd = async (dish: Dish, replaceRestaurant = false) => {
    try {
      const updated = await api.addToCart(dish.id, 1, replaceRestaurant)
      onCartUpdated(updated)
      setReplacePrompt(null)
      setToast(
        replaceRestaurant
          ? `Replaced cart and added ${dish.name}`
          : `Added ${dish.name} to cart`,
      )
      setTimeout(() => setToast(''), 3000)
    } catch (e) {
      if (!replaceRestaurant && e instanceof ApiError && e.status === 409) {
        setReplacePrompt({
          dish,
          restaurantName: selected?.name || 'this restaurant',
          message: e.message,
        })
        return
      }
      setToast(e instanceof Error ? e.message : 'Could not add dish')
      setTimeout(() => setToast(''), 3500)
    }
  }

  const handleQty = async (dish: Dish, nextQty: number) => {
    try {
      const updated = await api.updateCartItem(dish.id, Math.max(0, nextQty))
      onCartUpdated(updated)
    } catch (e) {
      setToast(e instanceof Error ? e.message : 'Could not update quantity')
      setTimeout(() => setToast(''), 3000)
    }
  }

  const groupedDishes = useMemo(() => {
    if (!selected) return new Map<MenuCategory, Dish[]>()
    const m = new Map<MenuCategory, Dish[]>()
    for (const d of dishes) {
      if (vegOnly && d.veg_type !== 'veg') continue
      const cat = classifyDishCategory(d.name, selected.cuisine)
      if (!m.has(cat)) m.set(cat, [])
      m.get(cat)!.push(d)
    }
    return m
  }, [dishes, selected, vegOnly])

  const availableCategories = useMemo(
    () => MENU_CATEGORIES.filter((c) => (groupedDishes.get(c)?.length || 0) > 0),
    [groupedDishes],
  )

  const visibleDishes = useMemo(() => {
    if (activeCategory === 'All') {
      return vegOnly ? dishes.filter((d) => d.veg_type === 'veg') : dishes
    }
    return groupedDishes.get(activeCategory as MenuCategory) || []
  }, [activeCategory, dishes, groupedDishes, vegOnly])

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 pb-28 pt-5 sm:px-6 md:pt-7">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-steel pb-4">
        <div>
          <div className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-molten">
            Menus &amp; Safety Checks · {city}
          </div>
          <h1 className="font-display text-3xl font-bold text-bone">{t('discoverTitle')}</h1>
          <p className="text-xs text-bone-muted">{t('discoverSubtitle')}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={city}
            onChange={(e) => {
              setCity(e.target.value)
              setSelected(null)
            }}
            className="rounded-xl border border-steel bg-surface px-3 py-2 text-xs font-semibold text-bone shadow-sm"
          >
            {CITIES.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <div className="flex items-center rounded-xl border border-steel bg-surface px-3 shadow-sm">
            <Search className="h-3.5 w-3.5 text-bone-dim" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && loadRestaurants(query)}
              placeholder={t('searchPlaceholder')}
              aria-label={t('searchPlaceholder')}
              className="w-36 bg-transparent px-2 py-2 text-xs font-medium text-bone outline-none placeholder:text-bone-dim sm:w-44"
            />
            <button
              type="button"
              onClick={() => loadRestaurants(query)}
              aria-label="Search restaurants"
              className="text-[11px] font-bold text-molten hover:opacity-80"
            >
              Go
            </button>
          </div>
          <button
            type="button"
            onClick={() => setVegOnly((v) => !v)}
            aria-pressed={vegOnly}
            className={`rounded-xl border px-3 py-2 text-xs font-semibold transition ${
              vegOnly
                ? 'border-emeraldv bg-emeraldv-soft text-emeraldv'
                : 'border-steel bg-surface text-bone-muted hover:border-emeraldv/50'
            }`}
          >
            Veg
          </button>
          <label className="flex cursor-pointer items-center gap-1.5 rounded-xl border border-steel bg-surface px-3 py-2 text-xs font-semibold text-bone-muted shadow-sm">
            <input
              type="checkbox"
              checked={openOnly}
              onChange={(e) => setOpenOnly(e.target.checked)}
              className="accent-emeraldv"
            />
            {t('openNow')}
          </label>
        </div>
      </div>

      {toast && (
        <div
          role="status"
          className="rounded-xl border border-molten/40 bg-molten-soft px-4 py-2 text-xs font-semibold text-bone"
        >
          {toast}
        </div>
      )}

      {replacePrompt && (
        <div
          role="alertdialog"
          aria-labelledby="replace-cart-title"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-hazard/50 bg-hazard-soft px-4 py-3 text-xs text-bone shadow-panel"
        >
          <div className="space-y-0.5">
            <div id="replace-cart-title" className="font-bold text-hazard">
              {t('switchRestaurantTitle')}
            </div>
            <p className="text-bone-muted">
              {replacePrompt.message} Replace your current cart with{' '}
              <span className="font-semibold text-bone">{replacePrompt.dish.name}</span> from{' '}
              <span className="font-semibold text-bone">{replacePrompt.restaurantName}</span>?
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setReplacePrompt(null)}
              className="rounded-xl border border-steel bg-surface px-3 py-1.5 text-xs font-semibold text-bone-muted hover:border-bone-dim hover:text-bone"
            >
              {t('keepCart')}
            </button>
            <button
              type="button"
              onClick={() => handleAdd(replacePrompt.dish, true)}
              className="rounded-xl bg-molten px-3 py-1.5 text-xs font-bold text-white hover:bg-molten-dark"
            >
              {t('replaceCart')}
            </button>
          </div>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Restaurant cards rail */}
        <div className="space-y-3 lg:col-span-4">
          {loading ? (
            <div className="space-y-3" aria-busy="true" aria-label={t('loadingRestaurants')}>
              <span className="sr-only">{t('loadingRestaurants')}</span>
              {[0, 1, 2, 3].map((i) => (
                <div
                  key={i}
                  className="h-28 w-full animate-pulse rounded-2xl border border-steel bg-surface"
                />
              ))}
            </div>
          ) : restaurants.length === 0 ? (
            <div className="space-y-2.5 rounded-2xl border border-dashed border-steel bg-surface p-6 text-xs text-bone-muted">
              <p className="font-semibold text-bone">{t('noMatchingRestaurants')}</p>
              {openOnly && (
                <>
                  <p>
                    Daytime kitchens run 10:00–23:00 IST and late-night kitchens run 18:00–02:00 IST.
                  </p>
                  <button
                    type="button"
                    onClick={() => setOpenOnly(false)}
                    className="rounded-xl bg-molten px-3 py-1.5 text-xs font-bold text-white hover:bg-molten-dark"
                  >
                    Show all restaurants
                  </button>
                </>
              )}
            </div>
          ) : (
            restaurants.map((r) => {
              const isSelected = selected?.id === r.id
              const isClosed = !r.is_orderable_now
              return (
                <button
                  key={r.id}
                  onClick={() => openMenu(r)}
                  className={`group w-full overflow-hidden rounded-2xl border text-left shadow-panel transition ${
                    isSelected
                      ? 'border-molten ring-2 ring-molten/15 bg-surface'
                      : 'border-steel bg-surface hover:border-molten/50'
                  } ${isClosed ? 'opacity-80' : ''}`}
                >
                  <div className="relative h-28 w-full overflow-hidden bg-surface-raised">
                    <img
                      src={getCuisineImage(r.cuisine, r.id)}
                      alt={`${r.cuisine} — illustrative photo`}
                      loading="lazy"
                      decoding="async"
                      onError={(e) => {
                        e.currentTarget.src = buildFoodSvgFallback(r.cuisine)
                      }}
                      className={`h-full w-full object-cover transition duration-300 group-hover:scale-105 ${
                        isClosed ? 'grayscale brightness-75' : 'brightness-95'
                      }`}
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-black/75 via-black/20 to-transparent" />

                    {/* OPEN / CLOSED overlay */}
                    <div className="absolute left-2.5 top-2.5 flex flex-wrap items-center gap-1.5">
                      {r.is_orderable_now ? (
                        <span className="industrial-stamp inline-flex items-center gap-1.5 rounded-full bg-white/95 px-2 py-0.5 text-[9px] font-bold text-emeraldv shadow-sm">
                          <span className="h-1.5 w-1.5 rounded-full bg-emeraldv pulse-open" />
                          OPEN
                        </span>
                      ) : (
                        <span className="industrial-stamp inline-flex items-center gap-1 rounded-full bg-white/95 px-2 py-0.5 text-[9px] font-bold text-crimsonv shadow-sm">
                          <Lock className="h-2.5 w-2.5" />
                          CLOSED
                        </span>
                      )}

                      {r.injection_flagged && (
                        <span className="industrial-stamp inline-flex items-center gap-1 rounded-full bg-white/95 px-2 py-0.5 text-[9px] font-bold text-molten shadow-sm">
                          <ShieldCheck className="h-2.5 w-2.5" />
                          Sanitized
                        </span>
                      )}
                    </div>

                    <div className="absolute right-2.5 top-2.5 flex flex-col items-end gap-1">
                      <span className="tabular-mono inline-flex items-center gap-1 rounded-lg bg-white/95 px-1.5 py-0.5 text-[11px] font-bold text-bone shadow-sm">
                        <Star className="h-3 w-3 fill-molten text-molten" /> {r.rating}
                      </span>
                      <span
                        data-testid={`illustrative-badge-${r.id}`}
                        className="tabular-mono rounded bg-black/60 px-1.5 py-0.5 text-[8px] uppercase tracking-[0.06em] text-white"
                      >
                        {t('illustrative')}
                      </span>
                    </div>

                    <div className="absolute bottom-2 left-2.5 right-2.5 flex items-end justify-between gap-2">
                      <div className="min-w-0">
                        <div className="truncate font-display text-base font-bold text-white">
                          {r.name}
                        </div>
                        <div className="tabular-mono text-[10px] text-white/85">
                          {r.cuisine} · {r.open_hours}
                        </div>
                      </div>
                      <span
                        data-testid={`eta-badge-${r.id}`}
                        className="tabular-mono shrink-0 rounded-md bg-black/55 px-1.5 py-0.5 text-[10px] font-semibold text-white"
                      >
                        <Clock className="mr-0.5 inline h-3 w-3 text-orange-300" />~{r.eta_minutes}m
                      </span>
                    </div>
                  </div>
                </button>
              )
            })
          )}
        </div>

        {/* Menu Panel */}
        <div className="lg:col-span-8">
          {!selected ? (
            <div className="flex h-72 flex-col items-center justify-center rounded-3xl border border-dashed border-steel bg-surface text-center text-sm text-bone-muted">
              <Utensils className="mb-2 h-8 w-8 text-molten/60" />
              {t('selectRestaurantHint')}
            </div>
          ) : (
            <div className="rounded-3xl border border-steel bg-surface p-4 shadow-panel sm:p-5">
              <div className="mb-3 flex flex-wrap items-start justify-between gap-2 border-b border-steel pb-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-display text-2xl font-bold text-bone">{selected.name}</h2>
                    {selected.injection_flagged && (
                      <span className="industrial-stamp inline-flex items-center gap-1 rounded-full bg-molten-soft px-2 py-0.5 text-[9px] font-bold text-molten">
                        <ShieldCheck className="h-3 w-3" /> Sanitized Source
                      </span>
                    )}
                    {!selected.is_orderable_now && (
                      <span className="industrial-stamp inline-flex items-center gap-1 rounded-full bg-crimsonv-soft px-2 py-0.5 text-[9px] font-bold text-crimsonv">
                        <Lock className="h-3 w-3" /> CLOSED
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-bone-muted">{selected.description}</p>
                </div>
                {excludedCount > 0 && (
                  <span className="industrial-stamp inline-flex items-center gap-1 rounded-full bg-hazard-soft px-2.5 py-1 text-[10px] font-bold text-hazard">
                    <ShieldAlert className="h-3 w-3" /> {excludedCount} Excluded
                  </span>
                )}
              </div>

              {/* Sticky Menu Category Tabs (hides empty categories) */}
              {availableCategories.length > 1 && (
                <div
                  className="no-scrollbar sticky top-14 z-10 -mx-1 mb-3 flex gap-1.5 overflow-x-auto border-b border-steel/70 bg-surface/95 px-1 pb-2.5 pt-1 backdrop-blur"
                  role="tablist"
                  aria-label="Menu categories"
                >
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeCategory === 'All'}
                    onClick={() => setActiveCategory('All')}
                    className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold transition ${
                      activeCategory === 'All'
                        ? 'bg-molten text-white'
                        : 'bg-surface-raised text-bone-muted hover:text-bone'
                    }`}
                  >
                    All ({vegOnly ? dishes.filter((d) => d.veg_type === 'veg').length : dishes.length})
                  </button>
                  {availableCategories.map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      role="tab"
                      aria-selected={activeCategory === cat}
                      onClick={() => setActiveCategory(cat)}
                      className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold transition ${
                        activeCategory === cat
                          ? 'bg-molten text-white'
                          : 'bg-surface-raised text-bone-muted hover:text-bone'
                      }`}
                    >
                      {cat} ({groupedDishes.get(cat)?.length || 0})
                    </button>
                  ))}
                </div>
              )}

              <div className="space-y-2.5">
                {menuLoading ? (
                  <div
                    data-testid="menu-loading-state"
                    aria-busy="true"
                    className="space-y-2.5"
                  >
                    <div className="text-center text-xs text-bone-muted">
                      Loading menu &amp; running safety checks...
                    </div>
                    {[0, 1, 2, 3, 4].map((i) => (
                      <div
                        key={i}
                        className="h-20 animate-pulse rounded-2xl border border-steel bg-surface-raised"
                      />
                    ))}
                  </div>
                ) : visibleDishes.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-steel bg-canvas p-6 text-center text-xs text-bone-muted">
                    No dishes available for this filter.
                  </div>
                ) : (
                  visibleDishes.map((d) => {
                    const qty = qtyByDishId[d.id] || 0
                    return (
                      <div
                        key={d.id}
                        className={`flex items-start justify-between gap-3 rounded-2xl border p-3 transition ${
                          d.allowed_for_user
                            ? 'border-steel bg-canvas/70 hover:border-molten/35'
                            : 'border-crimsonv/30 bg-crimsonv-soft/50 opacity-85'
                        }`}
                      >
                        <div className="flex min-w-0 gap-3">
                          <div className="relative h-16 w-20 shrink-0 overflow-hidden rounded-xl border border-steel bg-surface-raised">
                            <img
                              src={getDishImage(d.name, selected.cuisine, d.id)}
                              alt={`${d.name} — illustrative photo`}
                              title="Illustrative photo"
                              loading="lazy"
                              decoding="async"
                              onError={(e) => {
                                e.currentTarget.src = buildFoodSvgFallback(d.name)
                              }}
                              className={`h-full w-full object-cover ${!d.allowed_for_user ? 'grayscale brightness-75' : ''}`}
                            />
                          </div>
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-1.5 text-sm font-bold text-bone">
                              <VegMark vegType={d.veg_type} />
                              <span>{d.name}</span>
                              {d.jain_friendly && (
                                <span className="industrial-stamp rounded-full bg-emeraldv-soft px-1.5 py-0.5 text-[9px] font-bold text-emeraldv">
                                  Jain
                                </span>
                              )}
                              {d.is_ambiguous_name && (
                                <span className="industrial-stamp rounded-full bg-surface-raised px-1.5 py-0.5 text-[9px] font-semibold text-bone-muted">
                                  Variant
                                </span>
                              )}
                              {!d.allergens_known && (
                                <span className="hazard-hatch industrial-stamp inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[9px] font-bold text-hazard">
                                  <AlertTriangle className="h-2.5 w-2.5" /> UNKNOWN ALLERGEN
                                </span>
                              )}
                            </div>
                            <div className="tabular-mono mt-1 flex flex-wrap items-center gap-2.5 text-[11px] text-bone-muted">
                              <span className="font-bold text-bone">₹{d.price}</span>
                              <span>{d.prep_minutes}m</span>
                              <span className="inline-flex items-center gap-0.5">
                                <Flame className="h-3 w-3 text-molten" /> {d.spice_level}/5
                              </span>
                              <span>
                                {d.allergens_known
                                  ? `Allergens: ${d.allergens.join(', ') || 'none'}`
                                  : 'Allergens: UNKNOWN'}
                              </span>
                            </div>
                            {!d.allowed_for_user ? (
                              <p className="mt-1 text-[11px] font-semibold text-crimsonv">
                                {d.safety_reason}
                              </p>
                            ) : !selected.is_orderable_now ? (
                              <p className="mt-1 text-[11px] font-semibold text-hazard">
                                Restaurant closed — {selected.open_status_reason}
                              </p>
                            ) : null}
                          </div>
                        </div>

                        {qty > 0 && d.allowed_for_user && selected.is_orderable_now ? (
                          <div className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-molten bg-molten-soft p-0.5">
                            <button
                              type="button"
                              aria-label={`Decrease quantity of ${d.name}`}
                              onClick={() => handleQty(d, qty - 1)}
                              className="flex h-7 w-7 items-center justify-center rounded-lg bg-surface text-molten hover:bg-molten hover:text-white"
                            >
                              <Minus className="h-3.5 w-3.5" />
                            </button>
                            <span className="tabular-mono w-5 text-center text-xs font-bold text-bone">
                              {qty}
                            </span>
                            <button
                              type="button"
                              aria-label={`Increase quantity of ${d.name}`}
                              onClick={() => handleQty(d, qty + 1)}
                              className="flex h-7 w-7 items-center justify-center rounded-lg bg-molten text-white hover:bg-molten-dark"
                            >
                              <Plus className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ) : (
                          <button
                            disabled={!d.allowed_for_user || !selected.is_orderable_now}
                            onClick={() => handleAdd(d)}
                            className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-molten px-3.5 py-2 text-xs font-bold text-white shadow-sm hover:bg-molten-dark disabled:cursor-not-allowed disabled:bg-steel disabled:text-bone-dim disabled:shadow-none"
                          >
                            <Plus className="h-3.5 w-3.5" /> {t('add')}
                          </button>
                        )}
                      </div>
                    )
                  })
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Sticky Cart Summary Bar */}
      {cart && cart.items.length > 0 && (
        <div
          data-testid="discover-sticky-cart"
          className="fixed bottom-3 left-3 right-3 z-30 mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-3 rounded-2xl border border-molten/40 bg-surface px-4 py-3 shadow-core sm:left-6 sm:right-6"
        >
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-molten-soft text-molten">
              <ShoppingBag className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <div className="truncate text-sm font-bold text-bone">
                {cart.item_count} item{cart.item_count === 1 ? '' : 's'} ·{' '}
                <span className="tabular-mono text-molten">₹{cart.total_amount}</span>
              </div>
              <div className="truncate text-[11px] text-bone-muted">
                {cart.restaurant_name} · {cart.all_checks_passed ? 'Safe checks passed' : 'Needs safety check'}
              </div>
            </div>
          </div>
          {onOpenCartPreview && (
            <button
              type="button"
              onClick={onOpenCartPreview}
              className="shrink-0 rounded-xl bg-molten px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-molten-dark"
            >
              Preview Order
            </button>
          )}
        </div>
      )}
    </div>
  )
}
