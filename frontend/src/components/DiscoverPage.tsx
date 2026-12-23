import { useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowUpDown,
  Clock,
  Flame,
  Leaf,
  Lock,
  Plus,
  Search,
  ShieldAlert,
  ShieldCheck,
  Star,
  Utensils,
} from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { useI18n } from '../i18n'
import {
  buildFoodSvgFallback,
  getBaseDishImageUrl,
  getCuisineImageCandidates,
} from '../lib/foodImages'
import {
  allocateUniqueImageUrl,
  buildMenuSections,
  groupDishesByBase,
  type MenuSortOption,
} from '../lib/menuGrouping'
import type { CartSummary, Dish, Restaurant } from '../types'

interface Props {
  defaultCity: string
  onCartUpdated: (cart: CartSummary) => void
}

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']

export function DiscoverPage({ defaultCity, onCartUpdated }: Props) {
  const { t } = useI18n()
  const [city, setCity] = useState(defaultCity)
  const [query, setQuery] = useState('')
  const [openOnly, setOpenOnly] = useState(true)
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [selected, setSelected] = useState<Restaurant | null>(null)
  const [dishes, setDishes] = useState<Dish[]>([])
  const [excludedCount, setExcludedCount] = useState(0)
  const [toast, setToast] = useState('')
  const [replacePrompt, setReplacePrompt] = useState<{
    dish: Dish
    restaurantName: string
    message: string
  } | null>(null)
  const [loading, setLoading] = useState(false)
  const [menuLoading, setMenuLoading] = useState(false)

  // Menu-level search, sort, veg-only filter, active sticky tab & per-base-dish variant selection
  const [menuSearch, setMenuSearch] = useState('')
  const [menuSort, setMenuSort] = useState<MenuSortOption>('recommended')
  const [vegOnly, setVegOnly] = useState(false)
  const [activeSectionSlug, setActiveSectionSlug] = useState<string>('')
  const [selectedVariants, setSelectedVariants] = useState<Record<string, string>>({})

  const listReqRef = useRef(0)
  const menuReqRef = useRef(0)
  const menuScrollRef = useRef<HTMLDivElement | null>(null)
  const prevQueryRef = useRef(query)

  const loadRestaurants = async (overrideQuery?: string) => {
    const reqId = ++listReqRef.current
    const activeQuery = overrideQuery !== undefined ? overrideQuery : query
    setLoading(true)
    try {
      const res = await api.searchRestaurants({
        city,
        open_only: String(openOnly),
        page_size: '25',
        ...(activeQuery ? { search: activeQuery } : {}),
      })
      if (reqId !== listReqRef.current) return
      setRestaurants(res.items)
    } catch (e) {
      if (reqId !== listReqRef.current) return
      setToast(e instanceof Error ? e.message : 'Failed to load restaurants')
    } finally {
      if (reqId === listReqRef.current) setLoading(false)
    }
  }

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
  }, [city, openOnly, query])

  const openMenu = async (r: Restaurant) => {
    const reqId = ++menuReqRef.current
    setSelected(r)
    setDishes([])
    setExcludedCount(0)
    setMenuSearch('')
    setMenuSort('recommended')
    setVegOnly(false)
    setSelectedVariants({})
    setActiveSectionSlug('')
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

  const handleAdd = async (dish: Dish, replaceRestaurant = false) => {
    try {
      const cart = await api.addToCart(dish.id, 1, replaceRestaurant)
      onCartUpdated(cart)
      setReplacePrompt(null)
      setToast(
        replaceRestaurant
          ? `Replaced cart and added ${dish.name}`
          : `Added ${dish.name} to cart`,
      )
      setTimeout(() => setToast(''), 3500)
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

  const groupedDishes = useMemo(
    () => groupDishesByBase(dishes, selected?.cuisine),
    [dishes, selected?.cuisine],
  )

  const menuSections = useMemo(
    () => buildMenuSections(groupedDishes, { search: menuSearch, vegOnly, sort: menuSort }),
    [groupedDishes, menuSearch, vegOnly, menuSort],
  )

  useEffect(() => {
    if (menuSections.length === 0) {
      setActiveSectionSlug('')
      return
    }
    if (!menuSections.some((s) => s.slug === activeSectionSlug)) {
      setActiveSectionSlug(menuSections[0].slug)
    }
  }, [menuSections, activeSectionSlug])

  // Allocate strictly unique image URLs across ALL visible dishes AND restaurant cards on one screen
  const { dishImageMap, restaurantImageMap } = useMemo(() => {
    const usedUrls = new Set<string>()
    const dMap = new Map<string, string>()
    const rMap = new Map<string, string>()

    for (const sec of menuSections) {
      for (const g of sec.dishes) {
        const photoUrl = getBaseDishImageUrl(g.baseName)
        const fallback = buildFoodSvgFallback(g.baseName, 'NO PHOTO • PLACEHOLDER')
        dMap.set(g.baseKey, allocateUniqueImageUrl(photoUrl ? [photoUrl] : [], usedUrls, fallback))
      }
    }

    for (const r of restaurants) {
      const cands = getCuisineImageCandidates(r.cuisine, r.id)
      const fallback = buildFoodSvgFallback(r.name, r.cuisine)
      rMap.set(r.id, allocateUniqueImageUrl(cands, usedUrls, fallback))
    }

    return { dishImageMap: dMap, restaurantImageMap: rMap }
  }, [menuSections, restaurants])

  const scrollToSection = (slug: string) => {
    setActiveSectionSlug(slug)
    const el = document.getElementById(`menu-section-${slug}`)
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-4 md:p-6">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-steel pb-4">
        <div>
          <div className="tabular-mono text-[10px] uppercase tracking-[0.12em] text-bone-dim">
            Catalog Matrix • {city}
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
              setDishes([])
            }}
            className="rounded-lg border border-steel bg-surface px-3 py-2 text-xs font-medium text-bone"
          >
            {CITIES.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <div className="flex items-center rounded-lg border border-steel bg-surface px-3">
            <Search className="h-3.5 w-3.5 text-bone-dim" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && loadRestaurants(query)}
              placeholder={t('searchPlaceholder')}
              aria-label={t('searchPlaceholder')}
              className="w-36 bg-transparent px-2 py-2 text-xs text-bone outline-none placeholder:text-bone-dim"
            />
            <button
              type="button"
              onClick={() => loadRestaurants(query)}
              aria-label="Search restaurants"
              className="text-[10px] font-bold uppercase tracking-[0.06em] text-molten hover:opacity-80"
            >
              Go
            </button>
          </div>
          <label className="tabular-mono flex items-center gap-1.5 rounded-lg border border-steel bg-surface px-3 py-2 text-[11px] font-medium text-bone-muted">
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
          className="rounded-lg border border-molten/60 bg-molten-soft px-4 py-2 text-xs font-medium text-bone"
        >
          {toast}
        </div>
      )}

      {replacePrompt && (
        <div
          role="alertdialog"
          aria-labelledby="replace-cart-title"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-hazard/70 bg-hazard-soft px-4 py-3 text-xs text-bone shadow-panel"
        >
          <div className="space-y-0.5">
            <div id="replace-cart-title" className="font-semibold text-hazard">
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
              className="rounded-lg border border-steel bg-canvas px-3 py-1.5 text-[11px] font-semibold text-bone-muted hover:border-bone-dim hover:text-bone"
            >
              {t('keepCart')}
            </button>
            <button
              type="button"
              onClick={() => handleAdd(replacePrompt.dish, true)}
              className="rounded-lg bg-molten px-3 py-1.5 text-[11px] font-bold uppercase tracking-[0.05em] text-canvas hover:bg-molten-dark"
            >
              {t('replaceCart')}
            </button>
          </div>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-5">
        {/* Restaurant cards with dark-studio imagery & screen-unique photos */}
        <div className="min-w-0 space-y-3 lg:col-span-2">
          {loading ? (
            <div className="rounded-xl border border-steel bg-surface p-6 text-xs text-bone-dim">
              {t('loadingRestaurants')}
            </div>
          ) : restaurants.length === 0 ? (
            <div className="rounded-xl border border-steel bg-surface p-6 text-xs text-bone-dim">
              {t('noMatchingRestaurants')}
            </div>
          ) : (
            restaurants.map((r) => {
              const isSelected = selected?.id === r.id
              const isClosed = !r.is_orderable_now
              const cardSrc =
                restaurantImageMap.get(r.id) || buildFoodSvgFallback(r.name, r.cuisine)
              return (
                <button
                  key={r.id}
                  onClick={() => openMenu(r)}
                  className={`group w-full overflow-hidden rounded-xl border text-left transition shadow-panel ${
                    isSelected
                      ? 'border-molten bg-surface-raised'
                      : 'border-steel bg-surface hover:border-bone-dim'
                  } ${isClosed ? 'opacity-75' : ''}`}
                >
                  <div className="relative h-28 w-full overflow-hidden bg-canvas">
                    <img
                      src={cardSrc}
                      alt={`${r.name} (${r.cuisine}) — illustrative photo`}
                      loading="lazy"
                      decoding="async"
                      onError={(e) => {
                        e.currentTarget.src = buildFoodSvgFallback(r.name, r.cuisine)
                      }}
                      className={`h-full w-full object-cover transition duration-300 group-hover:scale-105 ${
                        isClosed ? 'grayscale brightness-50' : 'brightness-90'
                      }`}
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-canvas via-canvas/35 to-transparent" />

                    {/* OPEN / CLOSED overlay */}
                    <div className="absolute left-2.5 top-2.5 flex flex-wrap items-center gap-1.5">
                      {r.is_orderable_now ? (
                        <span className="industrial-stamp inline-flex items-center gap-1.5 rounded border border-emeraldv/60 bg-canvas/85 px-2 py-0.5 text-[9px] font-bold text-emeraldv">
                          <span className="h-1.5 w-1.5 rounded-full bg-emeraldv pulse-open" />
                          OPEN
                        </span>
                      ) : (
                        <span className="industrial-stamp inline-flex items-center gap-1 rounded border border-crimsonv/70 bg-canvas/90 px-2 py-0.5 text-[9px] font-bold text-crimsonv">
                          <Lock className="h-2.5 w-2.5" />
                          CLOSED
                        </span>
                      )}

                      {r.injection_flagged && (
                        <span className="industrial-stamp inline-flex items-center gap-1 rounded border border-molten/70 bg-canvas/90 px-2 py-0.5 text-[9px] font-bold text-molten">
                          <ShieldCheck className="h-2.5 w-2.5" />
                          Sanitized Source
                        </span>
                      )}
                    </div>

                    <div className="absolute right-2.5 top-2.5 flex flex-col items-end gap-1">
                      <span className="tabular-mono inline-flex items-center gap-1 rounded border border-steel bg-canvas/85 px-1.5 py-0.5 text-[11px] font-semibold text-bone">
                        <Star className="h-3 w-3 fill-molten text-molten" /> {r.rating}
                      </span>
                      <span
                        data-testid={`illustrative-badge-${r.id}`}
                        className="tabular-mono rounded bg-canvas/80 px-1.5 py-0.5 text-[8px] uppercase tracking-[0.06em] text-bone-dim"
                      >
                        {t('illustrative')}
                      </span>
                    </div>

                    <div className="absolute bottom-2 left-2.5 right-2.5 flex items-end justify-between gap-2">
                      <div className="min-w-0">
                        <div className="truncate font-display text-base font-bold text-bone">
                          {r.name}
                        </div>
                        <div className="tabular-mono text-[10px] text-bone-muted">
                          {r.cuisine} • {r.open_hours}
                        </div>
                      </div>
                      <span
                        data-testid={`eta-badge-${r.id}`}
                        className="tabular-mono shrink-0 text-[10px] font-semibold text-emeraldv"
                      >
                        <Clock className="mr-0.5 inline h-3 w-3" />~{r.eta_minutes}m
                      </span>
                    </div>
                  </div>
                </button>
              )
            })
          )}
        </div>

        {/* Menu Panel: controls + sticky section tabs + grouped base-dish cards */}
        <div className="min-w-0 lg:col-span-3">
          {!selected ? (
            <div className="flex h-72 flex-col items-center justify-center rounded-2xl border border-dashed border-steel bg-surface/60 text-center text-xs text-bone-dim">
              <Utensils className="mb-2 h-8 w-8 text-steel" />
              {t('selectRestaurantHint')}
            </div>
          ) : (
            <div className="rounded-2xl border border-steel bg-surface p-4 shadow-panel sm:p-5">
              {/* Restaurant header */}
              <div className="mb-3 flex flex-wrap items-start justify-between gap-2 border-b border-steel pb-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-display text-2xl font-bold text-bone">{selected.name}</h2>
                    {selected.injection_flagged && (
                      <span className="industrial-stamp inline-flex items-center gap-1 rounded border border-molten/70 bg-molten-soft px-2 py-0.5 text-[9px] font-bold text-molten">
                        <ShieldCheck className="h-3 w-3" /> Sanitized Source
                      </span>
                    )}
                    {!selected.is_orderable_now && (
                      <span className="industrial-stamp inline-flex items-center gap-1 rounded border border-crimsonv/70 bg-crimsonv-soft px-2 py-0.5 text-[9px] font-bold text-crimsonv">
                        <Lock className="h-3 w-3" /> CLOSED
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-bone-muted">{selected.description}</p>
                </div>
                {excludedCount > 0 && (
                  <span className="industrial-stamp inline-flex items-center gap-1 rounded border border-hazard/60 bg-hazard-soft px-2 py-1 text-[10px] font-bold text-hazard">
                    <ShieldAlert className="h-3 w-3" /> {excludedCount} Excluded
                  </span>
                )}
              </div>

              {/* Menu Search, Sort & Veg-only Controls */}
              {!menuLoading && dishes.length > 0 && (
                <div className="mb-3 flex flex-wrap items-center gap-2">
                  <div className="flex min-w-[140px] flex-1 items-center rounded-lg border border-steel bg-canvas px-2.5">
                    <Search className="h-3.5 w-3.5 shrink-0 text-bone-dim" />
                    <input
                      value={menuSearch}
                      onChange={(e) => setMenuSearch(e.target.value)}
                      placeholder="Search menu..."
                      aria-label="Search menu"
                      data-testid="menu-search-input"
                      className="w-full bg-transparent px-2 py-1.5 text-xs text-bone outline-none placeholder:text-bone-dim"
                    />
                  </div>

                  <div className="flex items-center gap-1.5 rounded-lg border border-steel bg-canvas px-2.5 py-1.5">
                    <ArrowUpDown className="h-3 w-3 shrink-0 text-bone-dim" />
                    <select
                      value={menuSort}
                      onChange={(e) => setMenuSort(e.target.value as MenuSortOption)}
                      aria-label="Sort menu"
                      data-testid="menu-sort-select"
                      className="bg-transparent text-xs font-medium text-bone outline-none"
                    >
                      <option value="recommended" className="bg-surface text-bone">
                        Recommended
                      </option>
                      <option value="price_asc" className="bg-surface text-bone">
                        Price: Low → High
                      </option>
                      <option value="price_desc" className="bg-surface text-bone">
                        Price: High → Low
                      </option>
                      <option value="rating_desc" className="bg-surface text-bone">
                        Top Rated
                      </option>
                    </select>
                  </div>

                  <button
                    type="button"
                    aria-pressed={vegOnly}
                    data-testid="menu-veg-only-btn"
                    onClick={() => setVegOnly((prev) => !prev)}
                    className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition ${
                      vegOnly
                        ? 'border-emeraldv bg-emeraldv text-canvas'
                        : 'border-steel bg-canvas text-bone-muted hover:border-emeraldv/60 hover:text-emeraldv'
                    }`}
                  >
                    <Leaf className="h-3.5 w-3.5" /> Veg only
                  </button>
                </div>
              )}

              {/* Scrollable menu area with sticky section tabs */}
              <div
                ref={menuScrollRef}
                className="max-h-[600px] overflow-y-auto pr-1 scrollbar-thin"
              >
                {menuLoading ? (
                  <div
                    data-testid="menu-loading-state"
                    className="rounded-xl border border-steel bg-canvas/70 p-6 text-center text-xs text-bone-dim"
                  >
                    Loading menu & running safety checks...
                  </div>
                ) : dishes.length === 0 ? (
                  <div className="rounded-xl border border-steel bg-canvas/70 p-6 text-center text-xs text-bone-dim">
                    No dishes available for this restaurant.
                  </div>
                ) : menuSections.length === 0 ? (
                  <div
                    data-testid="menu-empty-filter"
                    className="rounded-xl border border-steel bg-canvas/70 p-6 text-center text-xs text-bone-dim"
                  >
                    No menu items match your current filter.
                  </div>
                ) : (
                  <>
                    {/* Sticky Section Tabs (only non-empty sections rendered) */}
                    <div
                      role="tablist"
                      aria-label="Menu sections"
                      data-testid="menu-sticky-tabs"
                      className="sticky top-0 z-10 -mx-1 mb-3 flex gap-1.5 overflow-x-auto border-b border-steel bg-surface/95 px-1 pb-2.5 pt-1 backdrop-blur scrollbar-thin"
                    >
                      {menuSections.map((sec) => {
                        const isActive = sec.slug === activeSectionSlug
                        return (
                          <button
                            key={sec.slug}
                            type="button"
                            role="tab"
                            aria-selected={isActive}
                            data-testid={`menu-tab-${sec.slug}`}
                            onClick={() => scrollToSection(sec.slug)}
                            className={`shrink-0 whitespace-nowrap rounded-full border px-3 py-1 text-[11px] font-semibold transition ${
                              isActive
                                ? 'border-molten bg-molten text-canvas'
                                : 'border-steel bg-canvas text-bone-muted hover:border-bone-dim hover:text-bone'
                            }`}
                          >
                            {sec.section}{' '}
                            <span className="tabular-mono opacity-75">({sec.dishes.length})</span>
                          </button>
                        )
                      })}
                    </div>

                    {/* Menu Sections */}
                    <div className="space-y-5">
                      {menuSections.map((sec) => (
                        <section
                          key={sec.slug}
                          id={`menu-section-${sec.slug}`}
                          data-testid={`menu-section-${sec.slug}`}
                          className="scroll-mt-12 space-y-2.5"
                        >
                          <h3 className="flex items-center justify-between font-display text-base font-bold text-bone">
                            <span>{sec.section}</span>
                            <span className="tabular-mono text-[10px] font-medium text-bone-dim">
                              {sec.dishes.length}{' '}
                              {sec.dishes.length === 1 ? 'dish' : 'dishes'}
                            </span>
                          </h3>

                          {sec.dishes.map((g) => {
                            const chosenId = selectedVariants[g.baseKey] || g.defaultDishId
                            const activeVariant =
                              g.variants.find((v) => v.dish.id === chosenId) || g.variants[0]
                            const d = activeVariant.dish
                            const dishImg =
                              dishImageMap.get(g.baseKey) ||
                              buildFoodSvgFallback(g.baseName, 'NO PHOTO • PLACEHOLDER')
                            const blockedByClosed = d.allowed_for_user && !selected.is_orderable_now

                            return (
                              <article
                                key={g.baseKey}
                                data-testid={`dish-card-${g.baseKey}`}
                                data-active-dish-id={d.id}
                                className={`flex flex-col gap-3 rounded-xl border p-3 sm:flex-row sm:items-start sm:justify-between ${
                                  d.allowed_for_user
                                    ? 'border-steel bg-canvas/75'
                                    : 'border-crimsonv/40 bg-crimsonv-soft/40 opacity-90'
                                }`}
                              >
                                <div className="flex min-w-0 flex-1 gap-3">
                                  <div className="relative h-20 w-24 shrink-0 overflow-hidden rounded-lg border border-steel bg-canvas">
                                    <img
                                      src={dishImg}
                                      alt={`${g.baseName} — illustrative photo`}
                                      loading="lazy"
                                      decoding="async"
                                      onError={(e) => {
                                        e.currentTarget.src = buildFoodSvgFallback(
                                          g.baseName,
                                          'NO PHOTO • PLACEHOLDER',
                                        )
                                      }}
                                      className={`h-full w-full object-cover ${
                                        !d.allowed_for_user ? 'grayscale brightness-50' : ''
                                      }`}
                                    />
                                    <span
                                      aria-label={d.veg_type}
                                      className={`tabular-mono absolute left-1 top-1 rounded px-1 py-0.5 text-[8px] font-bold ${
                                        d.veg_type === 'veg'
                                          ? 'bg-emeraldv text-canvas'
                                          : d.veg_type === 'egg'
                                            ? 'bg-hazard text-canvas'
                                            : 'bg-crimsonv text-bone'
                                      }`}
                                    >
                                      {d.veg_type === 'veg'
                                        ? 'VEG'
                                        : d.veg_type === 'egg'
                                          ? 'EGG'
                                          : 'NV'}
                                    </span>
                                  </div>

                                  <div className="min-w-0 flex-1">
                                    <div className="flex flex-wrap items-center gap-1.5 text-sm font-semibold text-bone">
                                      <span>{g.baseName}</span>
                                      {d.jain_friendly && (
                                        <span className="industrial-stamp rounded border border-emeraldv/50 bg-emeraldv-soft px-1.5 py-0.5 text-[9px] font-semibold text-emeraldv">
                                          Jain
                                        </span>
                                      )}
                                      {!d.allergens_known && (
                                        <span className="hazard-hatch industrial-stamp inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[9px] font-bold text-hazard">
                                          <AlertTriangle className="h-2.5 w-2.5" /> UNKNOWN
                                          ALLERGEN
                                        </span>
                                      )}
                                    </div>

                                    <div className="tabular-mono mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11px] text-bone-muted">
                                      <span
                                        data-testid={`dish-price-${g.baseKey}`}
                                        className="font-bold text-bone"
                                      >
                                        ₹{d.price}
                                      </span>
                                      <span
                                        data-testid={`dish-rating-${g.baseKey}`}
                                        className="inline-flex items-center gap-0.5 text-bone"
                                      >
                                        <Star className="h-3 w-3 fill-molten text-molten" />{' '}
                                        {d.rating}
                                      </span>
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

                                    {/* Selectable Variant Options */}
                                    {g.variants.length > 1 && (
                                      <div
                                        role="radiogroup"
                                        aria-label={`Options for ${g.baseName}`}
                                        className="mt-2 flex flex-wrap gap-1.5"
                                      >
                                        {g.variants.map((v) => {
                                          const isChosen = v.dish.id === d.id
                                          return (
                                            <button
                                              key={v.dish.id}
                                              type="button"
                                              role="radio"
                                              aria-checked={isChosen}
                                              data-testid={`variant-${g.baseKey}-${v.dish.id}`}
                                              onClick={() =>
                                                setSelectedVariants((prev) => ({
                                                  ...prev,
                                                  [g.baseKey]: v.dish.id,
                                                }))
                                              }
                                              className={`tabular-mono inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10px] font-semibold transition ${
                                                isChosen
                                                  ? 'border-molten bg-molten-soft text-bone'
                                                  : v.dish.allowed_for_user
                                                    ? 'border-steel bg-surface text-bone-muted hover:border-bone-dim hover:text-bone'
                                                    : 'border-crimsonv/40 bg-crimsonv-soft/40 text-crimsonv/90 hover:border-crimsonv'
                                              }`}
                                            >
                                              <span>{v.label}</span>
                                              <span className="opacity-80">₹{v.dish.price}</span>
                                              {!v.dish.allowed_for_user && (
                                                <Lock className="h-2.5 w-2.5" aria-hidden="true" />
                                              )}
                                            </button>
                                          )
                                        })}
                                      </div>
                                    )}

                                    {!d.allowed_for_user ? (
                                      <p
                                        data-testid={`dish-blocked-reason-${g.baseKey}`}
                                        className="mt-1.5 text-[11px] font-medium text-crimsonv"
                                      >
                                        {d.safety_reason}
                                      </p>
                                    ) : blockedByClosed ? (
                                      <p
                                        data-testid={`dish-blocked-reason-${g.baseKey}`}
                                        className="mt-1.5 text-[11px] font-medium text-hazard"
                                      >
                                        Restaurant closed — {selected.open_status_reason}
                                      </p>
                                    ) : null}
                                  </div>
                                </div>

                                <button
                                  type="button"
                                  disabled={!d.allowed_for_user || !selected.is_orderable_now}
                                  onClick={() => handleAdd(d)}
                                  data-testid={`dish-add-${g.baseKey}`}
                                  className="inline-flex w-full shrink-0 items-center justify-center gap-1 rounded-lg bg-molten px-3 py-1.5 text-[11px] font-bold uppercase tracking-[0.06em] text-canvas hover:bg-molten-dark disabled:cursor-not-allowed disabled:bg-steel disabled:text-bone-dim sm:w-auto"
                                >
                                  <Plus className="h-3.5 w-3.5" /> {t('add')}
                                </button>
                              </article>
                            )
                          })}
                        </section>
                      ))}
                    </div>
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
