import { useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { AlertCircle, Eye, EyeOff, Flame, Loader2, MapPin } from 'lucide-react'
import { api, setStoredToken } from '../lib/api'
import { useI18n } from '../i18n'
import { buildFoodSvgFallback } from '../lib/foodImages'
import { LanguageSwitcher } from './LanguageSwitcher'

interface DemoAccount {
  id: string
  email: string
  name: string
  initials: string
  city: string
  tag: string
  avatarClass: string
  tagClass: string
}

const DEMO_ACCOUNTS: DemoAccount[] = [
  {
    id: 'aarav',
    email: 'aarav.veg@example.com',
    name: 'Aarav',
    initials: 'AR',
    city: 'Bengaluru',
    tag: 'Veg • Peanut allergy',
    avatarClass: 'bg-emerald-600 text-white',
    tagClass: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  {
    id: 'kabir',
    email: 'kabir.nonveg@example.com',
    name: 'Kabir',
    initials: 'KB',
    city: 'Mumbai',
    tag: 'Non-veg • No restrictions',
    avatarClass: 'bg-[#E85D2A] text-white',
    tagClass: 'bg-orange-50 text-orange-800 border-orange-200',
  },
  {
    id: 'meera',
    email: 'meera.jain@example.com',
    name: 'Meera',
    initials: 'MR',
    city: 'Delhi',
    tag: 'Jain • Gluten allergy',
    avatarClass: 'bg-amber-600 text-white',
    tagClass: 'bg-amber-50 text-amber-800 border-amber-200',
  },
]

const COLLAGE_COL_A = [
  { src: '/images/biryani-1.jpg', alt: 'Hyderabadi Biryani (illustrative photo)' },
  { src: '/images/south-indian-1.jpg', alt: 'Masala Dosa (illustrative photo)' },
  { src: '/images/street-food-2.jpg', alt: 'Pav Bhaji (illustrative photo)' },
  { src: '/images/desserts-3.jpg', alt: 'Chocolate Brownie (illustrative photo)' },
]

const COLLAGE_COL_B = [
  { src: '/images/north-indian-1.jpg', alt: 'Paneer Butter Masala (illustrative photo)' },
  { src: '/images/chinese-1.jpg', alt: 'Hakka Noodles and Manchurian (illustrative photo)' },
  { src: '/images/seafood-1.jpg', alt: 'Prawn Curry (illustrative photo)' },
  { src: '/images/healthy-1.jpg', alt: 'Quinoa Salad Bowl (illustrative photo)' },
]

const DEMO_PASSWORD = import.meta.env.VITE_DEMO_USER_PASSWORD || 'TwiggyDemo2026!'

interface Props {
  onAuthenticated: (userId: string) => void
}

export function AuthPage({ onAuthenticated }: Props) {
  const { t } = useI18n()
  const prefersReduced = useReducedMotion()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [activeDemoId, setActiveDemoId] = useState<string | null>(null)

  const performLogin = async (loginEmail: string, loginPassword: string, demoId?: string) => {
    setError('')
    setLoading(true)
    setActiveDemoId(demoId || null)
    try {
      const res = await api.login(loginEmail.trim(), loginPassword)
      setStoredToken(res.access_token)
      onAuthenticated(res.user_id)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not sign in. Please check your email and password.',
      )
    } finally {
      setLoading(false)
      setActiveDemoId(null)
    }
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!email.trim() || !password) {
      setError('Please enter both your email address and password.')
      return
    }
    void performLogin(email, password)
  }

  const handleDemoClick = (account: DemoAccount) => {
    if (loading) return
    setEmail(account.email)
    setPassword(DEMO_PASSWORD)
    void performLogin(account.email, DEMO_PASSWORD, account.id)
  }

  return (
    <div className="min-h-screen bg-[#FFF7EF] text-[#1F1A17] lg:grid lg:grid-cols-12">
      {/* Desktop Left: Moving Collage of All 8 Project Food Images */}
      <aside className="relative hidden overflow-hidden bg-[#1D1510] lg:col-span-6 lg:block">
        <div className="grid h-screen grid-cols-2 gap-3.5 px-4 py-2">
          {/* Column A drifts upward gently */}
          <motion.div
            animate={prefersReduced ? undefined : { y: ['0%', '-50%'] }}
            transition={{ duration: 34, repeat: Infinity, ease: 'linear' }}
            className="flex flex-col gap-3.5"
          >
            {[...COLLAGE_COL_A, ...COLLAGE_COL_A].map((img, i) => (
              <div
                key={`a-${i}`}
                className="overflow-hidden rounded-2xl shadow-lg"
              >
                <img
                  src={img.src}
                  alt={img.alt}
                  loading={i < 2 ? 'eager' : 'lazy'}
                  decoding="async"
                  onError={(e) => {
                    e.currentTarget.src = buildFoodSvgFallback(img.alt)
                  }}
                  className="aspect-[4/3] w-full object-cover"
                />
              </div>
            ))}
          </motion.div>

          {/* Column B drifts downward gently */}
          <motion.div
            animate={prefersReduced ? undefined : { y: ['-50%', '0%'] }}
            transition={{ duration: 38, repeat: Infinity, ease: 'linear' }}
            className="flex flex-col gap-3.5"
          >
            {[...COLLAGE_COL_B, ...COLLAGE_COL_B].map((img, i) => (
              <div
                key={`b-${i}`}
                className="overflow-hidden rounded-2xl shadow-lg"
              >
                <img
                  src={img.src}
                  alt={img.alt}
                  loading={i < 2 ? 'eager' : 'lazy'}
                  decoding="async"
                  onError={(e) => {
                    e.currentTarget.src = buildFoodSvgFallback(img.alt)
                  }}
                  className="aspect-[4/3] w-full object-cover"
                />
              </div>
            ))}
          </motion.div>
        </div>

        {/* Warm dark scrim for crisp text readability */}
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#1A120D]/90 via-[#1A120D]/35 to-[#1A120D]/30" />

        <div className="pointer-events-none absolute inset-x-0 bottom-0 p-10 text-white">
          <div className="mb-3 inline-flex items-center gap-2 rounded-full bg-[#F25C22] px-3.5 py-1 text-xs font-semibold shadow-md">
            <Flame className="h-3.5 w-3.5" /> {t('safeOrderingBadge')}
          </div>
          <h1 className="font-display text-5xl font-bold tracking-tight">{t('brand')}</h1>
          <p className="mt-2 text-lg text-[#FFE8D9]">{t('tagline')}</p>
          <p className="mt-3 text-[11px] text-[#FFE8D9]/70">{t('illustrativeNote')}</p>
        </div>
      </aside>

      {/* Mobile Top: Short Food Image Banner */}
      <div className="relative h-44 w-full overflow-hidden bg-[#1D1510] lg:hidden">
        <div className="grid h-full grid-cols-4 gap-1">
          {[...COLLAGE_COL_A.slice(0, 2), ...COLLAGE_COL_B.slice(0, 2)].map((img) => (
            <img
              key={img.src}
              src={img.src}
              alt={img.alt}
              decoding="async"
              onError={(e) => {
                e.currentTarget.src = buildFoodSvgFallback(img.alt)
              }}
              className="h-full w-full object-cover"
            />
          ))}
        </div>
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#1A120D]/90 via-[#1A120D]/40 to-transparent" />
        <div className="absolute bottom-3 left-4 right-4 text-white">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#F25C22] text-white">
              <Flame className="h-4 w-4" />
            </span>
            <span className="font-display text-2xl font-bold leading-none">{t('brand')}</span>
          </div>
          <p className="mt-1 text-xs text-[#FFE8D9]">{t('tagline')}</p>
        </div>
      </div>

      {/* Right Column / Mobile Body: Clean Warm Login Card */}
      <main className="flex items-center justify-center px-4 py-8 sm:px-8 lg:col-span-6 lg:min-h-screen">
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: prefersReduced ? 0 : 0.35 }}
          className="w-full max-w-md rounded-3xl border border-[#F0DFD0] bg-white p-6 shadow-[0_22px_55px_-22px_rgba(31,26,23,0.18)] sm:p-8"
        >
          <div className="mb-6 flex items-start justify-between gap-3">
            <div className="min-w-0">
              <h2 className="font-display text-3xl font-bold text-[#1F1A17]">{t('welcomeBack')}</h2>
              <p className="mt-1 text-sm text-[#6B5E55]">{t('loginSubtitle')}</p>
            </div>
            <LanguageSwitcher variant="light" />
          </div>

          {error && (
            <div
              role="alert"
              data-testid="login-error"
              className="mb-4 flex items-start gap-2 rounded-2xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <div>
              <label htmlFor="login-email" className="mb-1.5 block text-xs font-semibold text-[#3D332C]">
                {t('emailLabel')}
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                required
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-[#E5D7C9] bg-[#FFFBF7] px-3.5 py-2.5 text-sm text-[#1F1A17] outline-none transition placeholder:text-[#A39386] focus:border-[#F25C22] focus:ring-2 focus:ring-[#F25C22]/20"
              />
            </div>

            <div>
              <label htmlFor="login-password" className="mb-1.5 block text-xs font-semibold text-[#3D332C]">
                {t('passwordLabel')}
              </label>
              <div className="relative">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  placeholder={t('passwordPlaceholder')}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-[#E5D7C9] bg-[#FFFBF7] py-2.5 pl-3.5 pr-11 text-sm text-[#1F1A17] outline-none transition placeholder:text-[#A39386] focus:border-[#F25C22] focus:ring-2 focus:ring-[#F25C22]/20"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  aria-label={showPassword ? t('hidePassword') : t('showPassword')}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-[#7A6B60] transition hover:bg-[#F5E9DE] hover:text-[#1F1A17] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F25C22]"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#F25C22] py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-10px_rgba(242,92,34,0.65)] transition hover:bg-[#D94A14] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F25C22] focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-65"
            >
              {loading && !activeDemoId && <Loader2 className="h-4 w-4 animate-spin" />}
              {loading && !activeDemoId ? t('signingIn') : t('signIn')}
            </button>
          </form>

          {/* 3 Demo Accounts calling the REAL POST /api/auth/login flow */}
          <div className="mt-7 border-t border-[#F0DFD0] pt-5">
            <p className="mb-3 text-xs font-semibold uppercase tracking-[0.08em] text-[#7A6B60]">
              {t('tryDemo')}
            </p>
            <div className="space-y-2.5">
              {DEMO_ACCOUNTS.map((acct) => {
                const isThisLoading = loading && activeDemoId === acct.id
                return (
                  <button
                    key={acct.id}
                    type="button"
                    data-testid={`demo-login-${acct.id}`}
                    disabled={loading}
                    onClick={() => handleDemoClick(acct)}
                    className="group flex w-full items-center gap-3 rounded-2xl border border-[#EDE0D4] bg-[#FFFBF7] p-3 text-left transition duration-150 hover:-translate-y-0.5 hover:border-[#F25C22]/60 hover:bg-white hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F25C22] disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    <span
                      className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-xs font-bold shadow-sm ${acct.avatarClass}`}
                      aria-hidden="true"
                    >
                      {isThisLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : acct.initials}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-sm font-semibold text-[#1F1A17] group-hover:text-[#D94A14]">
                          {acct.name}
                          {isThisLoading && (
                            <span
                              data-testid={`demo-loading-${acct.id}`}
                              className="ml-2 text-[11px] font-medium text-[#D94A14]"
                            >
                              {t('signingIn')}
                            </span>
                          )}
                        </span>
                        <span className="inline-flex shrink-0 items-center gap-0.5 text-[11px] font-medium text-[#6B5E55]">
                          <MapPin className="h-3 w-3 text-[#F25C22]" /> {acct.city}
                        </span>
                      </div>
                      <span
                        className={`mt-1 inline-block rounded-full border px-2 py-0.5 text-[10px] font-semibold ${acct.tagClass}`}
                      >
                        {acct.tag}
                      </span>
                    </div>
                  </button>
                )
              })}
            </div>
          </div>
        </motion.div>
      </main>
    </div>
  )
}
