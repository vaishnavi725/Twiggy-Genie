import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, Clock, Flame, Lock, Plus, Search, ShieldAlert, ShieldCheck, Star, Utensils } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { useI18n } from '../i18n'
import { buildFoodSvgFallback, getCuisineImage, getDishImage } from '../lib/foodImages'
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
  const [replacePrompt, setReplacePrompt] = useState<{ dish: Dish; restaurantName: string; message: string } | null>(null)
  const [loading, setLoading] = useState(false)
  const [menuLoading, setMenuLoading] = useState(false)
  const listReqRef = useRef(0)
  const menuReqRef = useRef(0)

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
  }, [city, openOnly, query])

  const openMenu = async (r: Restaurant) => {
    const reqId = ++menuReqRef.current
    setSelected(r)
    setDishes([])
    setExcludedCount(0)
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
            <input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} className="accent-emeraldv" />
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
        {/* Restaurant cards with dark-studio imagery & overlays */}
        <div className="space-y-3 lg:col-span-2">
          {loading ? (
            <div className="space-y-3" aria-busy="true" aria-label={t('loadingRestaurants')}>
              <span className="sr-only">{t('loadingRestaurants')}</span>
              {[0, 1, 2, 3].map((i) => (
                <div
                  key={i}
                  className="h-28 w-full animate-pulse rounded-xl border border-steel bg-surface"
                />
              ))}
            </div>
          ) : restaurants.length === 0 ? (
            <div className="rounded-xl border border-steel bg-surface p-6 text-xs text-bone-dim">{t('noMatchingRestaurants')}</div>
          ) : (
            restaurants.map((r) => {
              const isSelected = selected?.id === r.id
              const isClosed = !r.is_orderable_now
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
                      src={getCuisineImage(r.cuisine, r.id)}
                      alt={`${r.cuisine} — illustrative photo`}
                      loading="lazy"
                      decoding="async"
                      onError={(e) => {
                        e.currentTarget.src = buildFoodSvgFallback(r.cuisine)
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
                        <div className="truncate font-display text-base font-bold text-bone">{r.name}</div>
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

        {/* Menu Panel */}
        <div className="lg:col-span-3">
          {!selected ? (
            <div className="flex h-72 flex-col items-center justify-center rounded-2xl border border-dashed border-steel bg-surface/60 text-center text-xs text-bone-dim">
              <Utensils className="mb-2 h-8 w-8 text-steel" />
              {t('selectRestaurantHint')}
            </div>
          ) : (
            <div className="rounded-2xl border border-steel bg-surface p-5 shadow-panel">
              <div className="mb-4 flex flex-wrap items-start justify-between gap-2 border-b border-steel pb-3">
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

              <div className="max-h-[560px] space-y-2.5 overflow-y-auto pr-1 scrollbar-thin">
                {menuLoading ? (
                  <div
                    data-testid="menu-loading-state"
                    aria-busy="true"
                    className="space-y-2.5"
                  >
                    <div className="text-center text-xs text-bone-dim">
                      Loading menu & running safety checks...
                    </div>
                    {[0, 1, 2, 3, 4].map((i) => (
                      <div
                        key={i}
                        className="h-20 animate-pulse rounded-xl border border-steel bg-canvas/70"
                      />
                    ))}
                  </div>
                ) : dishes.length === 0 ? (
                  <div className="rounded-xl border border-steel bg-canvas/70 p-6 text-center text-xs text-bone-dim">
                    No dishes available for this restaurant.
                  </div>
                ) : dishes.map((d) => (
                  <div
                    key={d.id}
                    className={`flex items-start justify-between gap-3 rounded-xl border p-3 ${
                      d.allowed_for_user
                        ? 'border-steel bg-canvas/75'
                        : 'border-crimsonv/40 bg-crimsonv-soft/40 opacity-85'
                    }`}
                  >
                    <div className="flex gap-3">
                      <div className="relative h-16 w-20 shrink-0 overflow-hidden rounded-lg border border-steel bg-canvas">
                        <img
                          src={getDishImage(d.name, selected.cuisine, d.id)}
                          alt={`${d.name} — illustrative photo`}
                          title="Illustrative photo"
                          loading="lazy"
                          decoding="async"
                          onError={(e) => {
                            e.currentTarget.src = buildFoodSvgFallback(d.name)
                          }}
                          className={`h-full w-full object-cover ${!d.allowed_for_user ? 'grayscale brightness-50' : ''}`}
                        />
                        <span
                          className={`tabular-mono absolute left-1 top-1 rounded px-1 py-0.5 text-[8px] font-bold ${
                            d.veg_type === 'veg'
                              ? 'bg-emeraldv text-canvas'
                              : d.veg_type === 'egg'
                                ? 'bg-hazard text-canvas'
                                : 'bg-crimsonv text-bone'
                          }`}
                        >
                          {d.veg_type === 'veg' ? 'VEG' : d.veg_type === 'egg' ? 'EGG' : 'NV'}
                        </span>
                      </div>
                      <div>
                        <div className="flex flex-wrap items-center gap-1.5 text-sm font-semibold text-bone">
                          <span>{d.name}</span>
                          {d.jain_friendly && (
                            <span className="industrial-stamp rounded border border-emeraldv/50 bg-emeraldv-soft px-1.5 py-0.5 text-[9px] font-semibold text-emeraldv">
                              Jain
                            </span>
                          )}
                          {d.is_ambiguous_name && (
                            <span className="industrial-stamp rounded border border-steel bg-surface-raised px-1.5 py-0.5 text-[9px] font-semibold text-bone-muted">
                              Variant
                            </span>
                          )}
                          {!d.allergens_known && (
                            <span className="hazard-hatch industrial-stamp inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[9px] font-bold text-hazard">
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
                            {d.allergens_known ? `Allergens: ${d.allergens.join(', ') || 'none'}` : 'Allergens: UNKNOWN'}
                          </span>
                        </div>
                        {!d.allowed_for_user ? (
                          <p className="mt-1 text-[11px] font-medium text-crimsonv">{d.safety_reason}</p>
                        ) : !selected.is_orderable_now ? (
                          <p className="mt-1 text-[11px] font-medium text-hazard">
                            Restaurant closed — {selected.open_status_reason}
                          </p>
                        ) : null}
                      </div>
                    </div>
                    <button
                      disabled={!d.allowed_for_user || !selected.is_orderable_now}
                      onClick={() => handleAdd(d)}
                      className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-molten px-3 py-1.5 text-[11px] font-bold uppercase tracking-[0.06em] text-canvas hover:bg-molten-dark disabled:cursor-not-allowed disabled:bg-steel disabled:text-bone-dim"
                    >
                      <Plus className="h-3.5 w-3.5" /> {t('add')}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
