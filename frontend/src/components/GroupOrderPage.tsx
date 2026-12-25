import { useEffect, useState } from 'react'
import {
  Check,
  Copy,
  Link2,
  Plus,
  ShieldCheck,
  ShoppingBag,
  Trash2,
  Users,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import { VegMark } from './VegMark'
import type { CartSummary, Dish, GroupOrder, Profile, Restaurant } from '../types'

interface Props {
  profile: Profile
  initialShareCode?: string | null
  onCartImported: (cart: CartSummary) => void
  onShareCodeChange: (code: string | null) => void
}

export function GroupOrderPage({
  profile,
  initialShareCode,
  onCartImported,
  onShareCodeChange,
}: Props) {
  const [groups, setGroups] = useState<GroupOrder[]>([])
  const [activeGroup, setActiveGroup] = useState<GroupOrder | null>(null)
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [selectedRestId, setSelectedRestId] = useState('')
  const [title, setTitle] = useState(`${profile.full_name || 'Friends'}'s Lunch`)
  const [menu, setMenu] = useState<Dish[]>([])
  const [menuLoading, setMenuLoading] = useState(false)
  const [joinCode, setJoinCode] = useState('')
  const [copied, setCopied] = useState(false)
  const [loading, setLoading] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadList = async () => {
    try {
      setGroups(await api.listGroupOrders())
    } catch {
      // ignore initial error
    }
  }

  const extractCode = (raw: string): string => {
    const trimmed = raw.trim()
    const match = trimmed.match(/\/group\/([A-Za-z0-9_-]+)/i)
    return match ? match[1] : trimmed
  }

  const openGroup = async (rawCode: string) => {
    const code = extractCode(rawCode)
    if (!code) return
    setError('')
    setNotice('')
    setLoading(true)
    setMenu([])
    setMenuLoading(true)
    try {
      const g = await api.getGroupOrder(code)
      setActiveGroup(g)
      onShareCodeChange(g.share_code)
      const menuRes = await api.getMenu(g.restaurant_id, true)
      setMenu(menuRes.dishes)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not open group order.')
    } finally {
      setLoading(false)
      setMenuLoading(false)
    }
  }

  useEffect(() => {
    setTitle(`${profile.full_name || 'Friends'}'s Lunch`)
  }, [profile.user_id, profile.full_name])

  useEffect(() => {
    void loadList()
    void api
      .searchRestaurants({ city: profile.city, open_only: 'false', page_size: '30' })
      .then((res) => {
        const orderable = res.items.filter((r) => r.is_open)
        setRestaurants(orderable)
        if (orderable.length > 0) setSelectedRestId(orderable[0].id)
      })
      .catch(() => {})
  }, [profile.city])

  useEffect(() => {
    if (initialShareCode) {
      void openGroup(initialShareCode)
    }
  }, [initialShareCode])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedRestId) return
    setError('')
    setNotice('')
    setLoading(true)
    try {
      const g = await api.createGroupOrder(selectedRestId, title.trim() || 'Group Order')
      await loadList()
      await openGroup(g.share_code)
      setNotice('Group order created! Share the link below with friends.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create group order.')
    } finally {
      setLoading(false)
    }
  }

  const handleAddItem = async (dishId: string) => {
    if (!activeGroup) return
    setError('')
    setNotice('')
    try {
      const updated = await api.addGroupOrderItem(activeGroup.share_code, dishId, 1)
      setActiveGroup(updated)
      await loadList()
      setNotice('Added to group order using your safety profile.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add dish.')
    }
  }

  const handleRemoveItem = async (itemId: string) => {
    if (!activeGroup) return
    setError('')
    try {
      const updated = await api.removeGroupOrderItem(activeGroup.share_code, itemId)
      setActiveGroup(updated)
      await loadList()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not remove item.')
    }
  }

  const handleImportToCart = async () => {
    if (!activeGroup) return
    setError('')
    try {
      const res = await api.importGroupToCart(activeGroup.share_code)
      setActiveGroup(res.group)
      onCartImported(res.cart)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not move items to cart.')
    }
  }

  const handleCancelGroup = async () => {
    if (!activeGroup || cancelling) return
    setError('')
    setCancelling(true)
    try {
      const updated = await api.cancelGroupOrder(activeGroup.share_code)
      setActiveGroup(updated)
      void loadList()
      setNotice('Group order cancelled.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not cancel group order.')
    } finally {
      setCancelling(false)
    }
  }

  const shareUrl = activeGroup
    ? `${window.location.origin}/group/${activeGroup.share_code}`
    : ''

  const copyShareUrl = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      setNotice(shareUrl)
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 pb-24 pt-5 sm:px-6">
      <header className="flex flex-col gap-2 border-b border-steel pb-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="tabular-mono inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-[0.12em] text-molten">
            <Users className="h-3.5 w-3.5" /> Shared-Link Group Ordering
          </div>
          <h1 className="font-display text-3xl font-bold text-bone">Group Orders</h1>
          <p className="text-xs text-bone-muted">
            Create a link for friends to add dishes from one restaurant. Each friend&apos;s additions are checked against their own diet &amp; allergies; only the host moves items to checkout.
          </p>
        </div>
        {activeGroup && (
          <button
            type="button"
            onClick={() => {
              setActiveGroup(null)
              onShareCodeChange(null)
            }}
            className="inline-flex items-center gap-1.5 rounded-xl border border-steel bg-surface px-3 py-2 text-xs font-semibold text-bone-muted hover:text-bone"
          >
            <X className="h-3.5 w-3.5" /> All Groups
          </button>
        )}
      </header>

      {error && (
        <div role="alert" className="rounded-xl border border-crimsonv/60 bg-crimsonv-soft px-4 py-2.5 text-xs font-medium text-crimsonv">
          {error}
        </div>
      )}
      {notice && (
        <div role="status" className="rounded-xl border border-emeraldv/60 bg-emeraldv-soft px-4 py-2.5 text-xs font-medium text-emeraldv">
          {notice}
        </div>
      )}

      {!activeGroup ? (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Create new group order */}
          <form
            onSubmit={handleCreate}
            className="space-y-4 rounded-2xl border border-steel bg-surface p-5 shadow-panel lg:col-span-5"
          >
            <h2 className="font-display text-xl font-bold text-bone">Start a Group Order</h2>
            <div>
              <label htmlFor="group-title" className="mb-1 block text-xs font-semibold text-bone-muted">
                Group Title
              </label>
              <input
                id="group-title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                maxLength={120}
                className="w-full rounded-xl border border-steel bg-canvas px-3 py-2 text-sm text-bone outline-none focus:border-molten"
              />
            </div>
            <div>
              <label htmlFor="group-rest" className="mb-1 block text-xs font-semibold text-bone-muted">
                Restaurant ({profile.city})
              </label>
              <select
                id="group-rest"
                value={selectedRestId}
                onChange={(e) => setSelectedRestId(e.target.value)}
                className="w-full rounded-xl border border-steel bg-canvas px-3 py-2 text-sm text-bone outline-none focus:border-molten"
              >
                {restaurants.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} ({r.cuisine}) {r.is_orderable_now ? '• OPEN' : '• After hours'}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="submit"
              data-testid="group-create-btn"
              disabled={loading || !selectedRestId}
              className="w-full rounded-xl bg-molten py-2.5 text-sm font-bold text-white transition hover:bg-molten-dark disabled:opacity-50"
            >
              {loading ? 'Creating...' : 'Create Shared Link'}
            </button>

            <div className="border-t border-steel pt-4">
              <label htmlFor="join-code" className="mb-1 block text-xs font-semibold text-bone-muted">
                Have a share code?
              </label>
              <div className="flex gap-2">
                <input
                  id="join-code"
                  value={joinCode}
                  onChange={(e) => setJoinCode(e.target.value.trim())}
                  placeholder="Enter code (e.g. aB3dEf)"
                  className="flex-1 rounded-xl border border-steel bg-canvas px-3 py-2 text-xs text-bone outline-none focus:border-molten"
                />
                <button
                  type="button"
                  onClick={() => joinCode && openGroup(joinCode)}
                  className="rounded-xl border border-steel bg-surface-raised px-4 py-2 text-xs font-semibold text-bone hover:border-molten"
                >
                  Open
                </button>
              </div>
            </div>
          </form>

          {/* Existing groups */}
          <div className="space-y-3 rounded-2xl border border-steel bg-surface p-5 shadow-panel lg:col-span-7">
            <h2 className="font-display text-xl font-bold text-bone">Your Group Orders</h2>
            {groups.length === 0 ? (
              <p className="rounded-xl border border-dashed border-steel bg-canvas p-6 text-center text-xs text-bone-muted">
                No group orders yet. Start one on the left or open a friend&apos;s shared link!
              </p>
            ) : (
              <div className="space-y-2.5">
                {groups.map((g) => (
                  <button
                    key={g.id}
                    type="button"
                    onClick={() => openGroup(g.share_code)}
                    className="flex w-full items-center justify-between gap-3 rounded-xl border border-steel bg-canvas p-3.5 text-left transition hover:border-molten"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate font-semibold text-bone">{g.title}</span>
                        <span className="rounded-full bg-surface-raised px-2 py-0.5 text-[10px] font-bold text-bone-muted">
                          {g.status}
                        </span>
                        {g.is_host && (
                          <span className="rounded-full bg-molten-soft px-2 py-0.5 text-[10px] font-bold text-molten">
                            HOST
                          </span>
                        )}
                      </div>
                      <div className="tabular-mono mt-0.5 text-[11px] text-bone-muted">
                        {g.restaurant_name} • {g.item_count} item(s) • ₹{g.total_amount}
                      </div>
                    </div>
                    <span className="tabular-mono shrink-0 text-[11px] font-semibold text-molten">
                      Open →
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Shared link + Participants summary */}
          <div className="space-y-4 lg:col-span-5">
            <div className="rounded-2xl border border-steel bg-surface p-4 shadow-panel">
              <div className="flex items-center justify-between gap-2">
                <h2 className="truncate font-display text-xl font-bold text-bone">{activeGroup.title}</h2>
                <span className="shrink-0 rounded-full bg-surface-raised px-2.5 py-0.5 text-[10px] font-bold text-bone-muted">
                  {activeGroup.is_expired && activeGroup.status === 'OPEN'
                    ? 'EXPIRED'
                    : activeGroup.status === 'OPEN'
                    ? 'GROUP OPEN'
                    : activeGroup.status}
                </span>
              </div>
              <div className="mt-1 text-xs text-bone-muted">
                {activeGroup.restaurant_name} • {activeGroup.restaurant_city}{' '}
                {activeGroup.is_orderable_now ? (
                  <span className="font-semibold text-emeraldv">• OPEN</span>
                ) : (
                  <span className="font-semibold text-crimsonv">• CLOSED ({activeGroup.open_status_reason})</span>
                )}
              </div>

              <div className="mt-3 rounded-xl border border-steel bg-canvas p-2.5">
                <div className="mb-1 flex items-center gap-1 text-[10px] font-bold uppercase tracking-[0.06em] text-bone-dim">
                  <Link2 className="h-3 w-3 text-molten" /> Shareable Link
                </div>
                <div className="flex items-center gap-2">
                  <input
                    readOnly
                    value={shareUrl}
                    data-testid="group-share-url"
                    aria-label="Shareable group order link"
                    className="tabular-mono flex-1 bg-transparent text-[11px] text-bone outline-none"
                  />
                  <button
                    type="button"
                    onClick={copyShareUrl}
                    className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-molten px-2.5 py-1.5 text-[10px] font-bold text-white hover:bg-molten-dark"
                  >
                    {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                    {copied ? 'Copied' : 'Copy'}
                  </button>
                </div>
              </div>
            </div>

            <div className="rounded-2xl border border-steel bg-surface p-4 shadow-panel">
              <div className="mb-3 flex items-center justify-between border-b border-steel pb-2">
                <span className="font-display text-lg font-bold text-bone">
                  Group Basket ({activeGroup.item_count})
                </span>
                <span className="tabular-mono text-sm font-bold text-emeraldv">
                  ₹{activeGroup.total_amount}
                </span>
              </div>

              {activeGroup.participants.length === 0 ? (
                <p className="py-4 text-center text-xs text-bone-muted">
                  No items yet — add a dish from the menu!
                </p>
              ) : (
                <div className="space-y-3">
                  {activeGroup.participants.map((p) => (
                    <div key={p.participant_key || p.name} className="rounded-xl border border-steel bg-canvas p-3">
                      <div className="mb-1.5 flex items-center justify-between text-xs">
                        <span className="font-bold text-bone">{p.name}</span>
                        <span className="tabular-mono text-bone-muted">₹{p.subtotal}</span>
                      </div>
                      <ul className="space-y-1.5">
                        {p.items.map((item) => (
                          <li key={item.id} className="flex items-center justify-between gap-2 text-xs">
                            <span className="truncate text-bone-muted">
                              {item.quantity}× {item.dish_name}
                              {item.is_mine && (
                                <span className="ml-1.5 rounded bg-emeraldv-soft px-1 py-0.5 text-[9px] font-bold text-emeraldv">
                                  YOU
                                </span>
                              )}
                            </span>
                            <div className="flex shrink-0 items-center gap-2">
                              <span className="tabular-mono text-bone">₹{item.line_total}</span>
                              {(item.is_mine || activeGroup.is_host) && activeGroup.status === 'OPEN' && (
                                <button
                                  type="button"
                                  aria-label={`Remove ${item.dish_name}`}
                                  onClick={() => handleRemoveItem(item.id)}
                                  className="text-crimsonv hover:opacity-80"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </button>
                              )}
                            </div>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}

              {activeGroup.is_host && activeGroup.status === 'OPEN' && (
                <div className="mt-4 space-y-2 border-t border-steel pt-3">
                  <button
                    type="button"
                    data-testid="group-import-btn"
                    disabled={activeGroup.item_count === 0 || !activeGroup.is_orderable_now || activeGroup.is_expired}
                    onClick={handleImportToCart}
                    className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-emeraldv py-2.5 text-xs font-bold text-canvas hover:opacity-90 disabled:opacity-45"
                  >
                    <ShoppingBag className="h-3.5 w-3.5" /> Move to My Cart &amp; Preview
                  </button>
                  <button
                    type="button"
                    disabled={cancelling}
                    onClick={handleCancelGroup}
                    className="w-full rounded-xl border border-steel py-2 text-xs font-semibold text-crimsonv hover:bg-crimsonv-soft disabled:opacity-50"
                  >
                    {cancelling ? 'Cancelling...' : 'Cancel Group Order'}
                  </button>
                </div>
              )}
            </div>
          </div>

          {/* Restaurant menu with THIS viewer's personal safety rules */}
          <div className="rounded-2xl border border-steel bg-surface p-4 shadow-panel lg:col-span-7">
            <div className="mb-3 flex items-center justify-between border-b border-steel pb-2">
              <h3 className="font-display text-xl font-bold text-bone">
                Add from {activeGroup.restaurant_name}
              </h3>
              <span className="inline-flex items-center gap-1 rounded-full bg-emeraldv-soft px-2.5 py-0.5 text-[10px] font-bold text-emeraldv">
                <ShieldCheck className="h-3 w-3" /> Checked for {profile.diet}
                {profile.allergens.length > 0 ? ` / no ${profile.allergens.join(', ')}` : ''}
              </span>
            </div>

            {menuLoading ? (
              <div data-testid="group-menu-loading" className="grid gap-2.5 sm:grid-cols-2">
                {[0, 1, 2, 3].map((i) => (
                  <div key={i} className="h-24 animate-pulse rounded-xl border border-steel bg-canvas" />
                ))}
              </div>
            ) : (
            <div className="grid max-h-[560px] gap-2.5 overflow-y-auto pr-1 sm:grid-cols-2">
              {menu.map((dish) => {
                const blocked =
                  !dish.allowed_for_user ||
                  !activeGroup.is_orderable_now ||
                  activeGroup.status !== 'OPEN' ||
                  activeGroup.is_expired
                const btnLabel = !dish.allowed_for_user
                  ? 'Blocked'
                  : activeGroup.is_expired
                  ? 'Expired'
                  : !activeGroup.is_orderable_now
                  ? 'Closed now'
                  : 'Add'
                return (
                  <div
                    key={dish.id}
                    className={`flex flex-col justify-between rounded-xl border p-3 ${
                      blocked ? 'border-steel/60 bg-canvas/50 opacity-75' : 'border-steel bg-canvas'
                    }`}
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-1.5">
                          <VegMark vegType={dish.veg_type} />
                          <span className="text-xs font-bold text-bone">{dish.name}</span>
                        </div>
                        <span className="tabular-mono shrink-0 text-xs font-bold text-bone">₹{dish.price}</span>
                      </div>
                      <div className="mt-1 text-[10px] text-bone-muted">
                        Spice {dish.spice_level}/5 • {dish.prep_minutes}m
                        {!dish.allergens_known && (
                          <span className="ml-1 font-bold text-hazard">• UNKNOWN ALLERGEN</span>
                        )}
                      </div>
                      {!dish.allowed_for_user && (
                        <div className="mt-1 text-[10px] font-medium text-crimsonv">
                          {dish.safety_reason}
                        </div>
                      )}
                    </div>
                    <button
                      type="button"
                      disabled={blocked}
                      onClick={() => handleAddItem(dish.id)}
                      className="mt-2 inline-flex items-center justify-center gap-1 rounded-lg bg-molten py-1.5 text-[11px] font-bold text-white hover:bg-molten-dark disabled:cursor-not-allowed disabled:bg-surface-raised disabled:text-bone-dim"
                    >
                      <Plus className="h-3.5 w-3.5" /> {btnLabel}
                    </button>
                  </div>
                )
              })}
            </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
