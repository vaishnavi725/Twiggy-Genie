import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import { MotionConfig } from 'framer-motion'
import {
  Compass,
  Flame,
  Home,
  LogOut,
  MessageSquare,
  Package,
  ShieldCheck,
  Sparkles,
  User,
  Users,
} from 'lucide-react'
import { api, getStoredToken, setStoredToken } from './lib/api'
import { useI18n } from './i18n'
import { formatIstClock } from './lib/ledger'
import { AuthPage } from './components/AuthPage'
import { GenieIntro } from './components/GenieIntro'
import { LanguageSwitcher } from './components/LanguageSwitcher'
import type { CartSummary, Profile, Restaurant } from './types'

const MarketplaceHome = lazy(() =>
  import('./components/MarketplaceHome').then((m) => ({ default: m.MarketplaceHome })),
)
const DiscoverPage = lazy(() =>
  import('./components/DiscoverPage').then((m) => ({ default: m.DiscoverPage })),
)
const GenieChatPage = lazy(() =>
  import('./components/GenieChatPage').then((m) => ({ default: m.GenieChatPage })),
)
const OrdersPage = lazy(() =>
  import('./components/OrdersPage').then((m) => ({ default: m.OrdersPage })),
)
const ProfilePage = lazy(() =>
  import('./components/ProfilePage').then((m) => ({ default: m.ProfilePage })),
)
const GroupOrderPage = lazy(() =>
  import('./components/GroupOrderPage').then((m) => ({ default: m.GroupOrderPage })),
)

function RouteSkeleton() {
  return (
    <div className="mx-auto max-w-6xl space-y-4 p-4 md:p-6" aria-busy="true" aria-label="Loading view">
      <div className="h-9 w-56 animate-pulse rounded-xl bg-surface-raised" />
      <div className="grid gap-4 md:grid-cols-3">
        <div className="h-44 animate-pulse rounded-2xl border border-steel bg-surface" />
        <div className="h-44 animate-pulse rounded-2xl border border-steel bg-surface" />
        <div className="h-44 animate-pulse rounded-2xl border border-steel bg-surface" />
      </div>
    </div>
  )
}

type View = 'home' | 'chat' | 'discover' | 'group' | 'orders' | 'profile'

const VALID_VIEWS: View[] = ['home', 'chat', 'discover', 'group', 'orders', 'profile']

export function resolveViewFromPath(pathname: string): View | null {
  const clean = pathname.replace(/\/+$/, '').toLowerCase()
  if (!clean || clean === '/') return null
  if (clean === '/home') return 'home'
  if (clean === '/chat' || clean === '/genie') return 'chat'
  if (clean === '/discover' || clean === '/restaurants') return 'discover'
  if (clean === '/group' || clean.startsWith('/group/')) return 'group'
  if (clean === '/orders') return 'orders'
  if (clean === '/profile') return 'profile'
  return null
}

function extractGroupCodeFromPath(pathname: string): string | null {
  const m = pathname.match(/^\/group\/([A-Za-z0-9_-]+)\/?$/)
  return m ? m[1] : null
}

export function pathForView(view: View): string {
  return view === 'home' ? '/' : `/${view}`
}

function viewKeyForUser(userId: string): string {
  return `twiggy_genie_active_view:${userId}`
}

function readStoredView(userId: string): View | null {
  try {
    const raw = window.sessionStorage.getItem(viewKeyForUser(userId))
    return raw && VALID_VIEWS.includes(raw as View) ? (raw as View) : null
  } catch {
    return null
  }
}

function writeStoredView(userId: string, nextView: View): void {
  try {
    window.sessionStorage.setItem(viewKeyForUser(userId), nextView)
  } catch {
    // ignore storage restriction
  }
}

function clearStoredUiState(userId: string | undefined): void {
  if (!userId) return
  try {
    window.sessionStorage.removeItem(viewKeyForUser(userId))
    window.sessionStorage.removeItem(`twiggy_genie_active_conv:${userId}`)
  } catch {
    // ignore storage restriction
  }
}

export function App() {
  const { t } = useI18n()
  const [hasToken, setHasToken] = useState<boolean>(() => Boolean(getStoredToken()))
  const [playIntroSequence, setPlayIntroSequence] = useState<boolean>(false)
  const [pendingChatDraft, setPendingChatDraft] = useState<string>('')
  const [pendingRestaurantId, setPendingRestaurantId] = useState<string | null>(null)
  const [groupShareCode, setGroupShareCode] = useState<string | null>(() =>
    typeof window !== 'undefined' ? extractGroupCodeFromPath(window.location.pathname) : null,
  )
  const [view, setView] = useState<View>('home')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [cart, setCart] = useState<CartSummary | null>(null)
  const [istTime, setIstTime] = useState(() => formatIstClock())

  useEffect(() => {
    const timer = setInterval(() => setIstTime(formatIstClock()), 1000)
    return () => clearInterval(timer)
  }, [])

  const bootstrap = useCallback(async (fromFreshLogin = false) => {
    try {
      const [me, c] = await Promise.all([api.getMe(), api.getCart()])
      setProfile(me)
      setCart(c)
      setHasToken(true)
      const deepView = resolveViewFromPath(window.location.pathname)
      const isDeepLink =
        deepView !== null ||
        window.location.pathname !== '/' ||
        window.location.search.length > 0 ||
        window.location.hash.length > 0
      if (isDeepLink) {
        const targetView = deepView || 'chat'
        const gCode = extractGroupCodeFromPath(window.location.pathname)
        if (gCode) setGroupShareCode(gCode)
        setPlayIntroSequence(false)
        setView(targetView)
        writeStoredView(me.user_id, targetView)
      } else if (fromFreshLogin) {
        setPlayIntroSequence(true)
        setView('home')
        writeStoredView(me.user_id, 'home')
      } else {
        setPlayIntroSequence(false)
        setView('home')
        writeStoredView(me.user_id, 'home')
      }
    } catch {
      setStoredToken(null)
      setHasToken(false)
      setProfile(null)
      setCart(null)
      setPlayIntroSequence(false)
    }
  }, [])

  useEffect(() => {
    if (getStoredToken()) {
      void bootstrap(false)
    }
  }, [bootstrap])

  const handleAuthenticated = useCallback(
    (_userId: string) => {
      void bootstrap(true)
    },
    [bootstrap],
  )

  const handleSequenceComplete = useCallback(() => {
    setPlayIntroSequence(false)
  }, [])

  const handleAskGenie = useCallback((prefill?: string) => {
    setPlayIntroSequence(false)
    if (prefill) setPendingChatDraft(prefill)
    setView('chat')
  }, [])

  const handleOpenRestaurant = useCallback((r: Restaurant) => {
    setPendingRestaurantId(r.id)
    setView('discover')
  }, [])

  const handleDraftConsumed = useCallback(() => setPendingChatDraft(''), [])
  const handleRestaurantConsumed = useCallback(() => setPendingRestaurantId(null), [])

  useEffect(() => {
    if (!profile) return
    writeStoredView(profile.user_id, view)
    const nextPath = view === 'group' && groupShareCode ? `/group/${groupShareCode}` : pathForView(view)
    if (window.location.pathname !== nextPath) {
      window.history.pushState({ view }, '', nextPath)
    }
  }, [profile, view, groupShareCode])

  useEffect(() => {
    const onPopState = () => {
      if (!profile) return
      const target = resolveViewFromPath(window.location.pathname) || 'home'
      setGroupShareCode(extractGroupCodeFromPath(window.location.pathname))
      setView(target)
    }
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [profile])

  const handleLogout = () => {
    clearStoredUiState(profile?.user_id)
    setStoredToken(null)
    setHasToken(false)
    setProfile(null)
    setCart(null)
    setPlayIntroSequence(false)
    setPendingChatDraft('')
    setPendingRestaurantId(null)
    setView('home')
    if (window.location.pathname !== '/') {
      window.history.replaceState({}, '', '/')
    }
  }

  // Protected route gate: unauthenticated users always enter via Login page
  if (!hasToken) {
    return (
      <MotionConfig reducedMotion="user">
        <AuthPage onAuthenticated={handleAuthenticated} />
      </MotionConfig>
    )
  }

  if (!profile) {
    return (
      <div className="tabular-mono flex min-h-screen items-center justify-center bg-canvas text-xs uppercase tracking-[0.12em] text-bone-muted">
        Loading Twiggy Genie...
      </div>
    )
  }

  const navItems: { id: View; label: string; icon: typeof MessageSquare }[] = [
    { id: 'home', label: t('navHome'), icon: Home },
    { id: 'chat', label: t('navGenie'), icon: MessageSquare },
    { id: 'discover', label: t('navDiscover'), icon: Compass },
    { id: 'group', label: 'Group', icon: Users },
    { id: 'orders', label: t('navOrders'), icon: Package },
    { id: 'profile', label: t('navProfile'), icon: User },
  ]

  return (
    <MotionConfig reducedMotion="user">
      {playIntroSequence && (
        <GenieIntro
          onDone={handleSequenceComplete}
          onOrderNow={() => handleAskGenie()}
        />
      )}
      <div className="min-h-screen bg-canvas text-bone">
        {/* Warm White Sticky Top Navigation */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-1 border-b border-steel bg-surface/95 px-2 shadow-sm backdrop-blur sm:gap-2 sm:px-5">
          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            <button
              onClick={() => setView('home')}
              aria-label={t('brand')}
              className="flex shrink-0 items-center gap-2"
            >
              <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-molten text-white shadow-sm sm:h-8 sm:w-8 sm:rounded-xl">
                <Flame className="h-4 w-4" />
              </div>
              <span className="hidden font-display text-lg font-bold leading-none text-bone md:inline">
                Twiggy Genie
              </span>
            </button>

            <div className="hidden items-center gap-1.5 border-l border-steel pl-3 xl:flex">
              <span className="tabular-mono inline-flex items-center gap-1.5 rounded-full bg-surface-raised px-2.5 py-0.5 text-[10px] font-medium text-bone-muted">
                IST {istTime}
              </span>
              <span className="industrial-stamp rounded-full bg-emeraldv-soft px-2.5 py-0.5 text-[9px] font-bold text-emeraldv">
                {profile.diet}
              </span>
              {profile.allergens.length > 0 && (
                <span className="industrial-stamp rounded-full bg-hazard-soft px-2.5 py-0.5 text-[9px] font-bold text-hazard">
                  NO {profile.allergens.join('/')}
                </span>
              )}
              <span className="tabular-mono hidden items-center gap-1 rounded-full bg-emeraldv-soft px-2.5 py-0.5 text-[9px] font-semibold text-emeraldv 2xl:inline-flex">
                <ShieldCheck className="h-3 w-3" /> Safe Guard
              </span>
            </div>
          </div>

          <nav className="flex min-w-0 shrink-0 items-center gap-0.5 sm:gap-1" aria-label="Main navigation">
            {navItems.map((n) => (
              <button
                key={n.id}
                onClick={() => setView(n.id)}
                title={n.label}
                aria-label={n.label}
                aria-current={view === n.id ? 'page' : undefined}
                className={`inline-flex items-center gap-1.5 rounded-lg px-1.5 py-1.5 text-xs font-semibold transition sm:rounded-xl sm:px-2.5 lg:px-3 ${
                  view === n.id
                    ? 'bg-molten text-white shadow-sm'
                    : 'text-bone-muted hover:bg-surface-raised hover:text-bone'
                }`}
              >
                <n.icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span className="hidden whitespace-nowrap lg:inline">{n.label}</span>
              </button>
            ))}
            <LanguageSwitcher className="ml-0.5 sm:ml-1" />
            <button
              onClick={handleLogout}
              title={t('logout')}
              aria-label={t('logout')}
              className="rounded-lg p-1.5 text-bone-muted hover:bg-crimsonv-soft hover:text-crimsonv sm:rounded-xl"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </nav>
        </header>

        <main>
          <Suspense fallback={<RouteSkeleton />}>
            {view === 'home' && (
              <MarketplaceHome
                profile={profile}
                onOpenRestaurant={handleOpenRestaurant}
                onAskGenie={handleAskGenie}
              />
            )}
            {view === 'chat' && (
              <GenieChatPage
                profile={profile}
                cart={cart}
                onCartUpdated={setCart}
                onNavigate={(tab) => setView(tab)}
                initialDraft={pendingChatDraft}
                onDraftConsumed={handleDraftConsumed}
              />
            )}
            {view === 'discover' && (
              <DiscoverPage
                defaultCity={profile.city}
                cart={cart}
                onCartUpdated={setCart}
                initialRestaurantId={pendingRestaurantId}
                onInitialRestaurantConsumed={handleRestaurantConsumed}
                onOpenCartPreview={() => setView('chat')}
              />
            )}
            {view === 'group' && (
              <GroupOrderPage
                profile={profile}
                initialShareCode={groupShareCode}
                onShareCodeChange={setGroupShareCode}
                onCartImported={(nextCart) => {
                  setCart(nextCart)
                  setView('chat')
                }}
              />
            )}
            {view === 'orders' && <OrdersPage />}
            {view === 'profile' && <ProfilePage profile={profile} onUpdated={setProfile} />}
          </Suspense>
        </main>

        {/* Global floating "Ask Genie" pill visible on every non-chat page */}
        {view !== 'chat' && (
          <button
            type="button"
            data-testid="global-ask-genie-fab"
            onClick={() => handleAskGenie()}
            className={`fixed right-4 z-30 inline-flex items-center gap-2 rounded-full bg-molten px-4 py-3 text-xs font-bold text-white shadow-fab transition hover:-translate-y-0.5 hover:bg-molten-dark sm:right-6 ${
              view === 'discover' && cart && cart.items.length > 0 ? 'bottom-20' : 'bottom-5'
            }`}
          >
            <Sparkles className="h-4 w-4" /> Ask Genie
          </button>
        )}
      </div>
    </MotionConfig>
  )
}

export default App
