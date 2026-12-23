import { motion } from 'framer-motion'
import { ArrowRight, Flame, Lock, ShieldCheck, Sparkles, Terminal } from 'lucide-react'
import { Hero3DKitchenCore } from './Hero3DKitchenCore'
import { formatIstClock } from '../lib/ledger'

interface Props {
  onLogin: () => void
  onSignup: () => void
  onQuickDemo: () => void
}

export function LandingPage({ onLogin, onSignup, onQuickDemo }: Props) {
  return (
    <div className="min-h-screen bg-canvas px-5 py-6 text-bone md:px-8">
      <div className="mx-auto max-w-6xl">
        {/* Industrial Header */}
        <header className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-steel bg-surface/90 px-4 py-3 backdrop-blur">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-molten/60 bg-molten-soft text-molten">
              <Flame className="h-5 w-5" />
            </div>
            <div>
              <div className="font-display text-xl font-bold leading-none text-bone">Twiggy Genie</div>
              <div className="tabular-mono mt-0.5 flex items-center gap-1.5 text-[10px] uppercase tracking-[0.1em] text-bone-dim">
                <span className="h-1.5 w-1.5 rounded-full bg-emeraldv pulse-open" />
                Kitchen Core • IST {formatIstClock()}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={onLogin}
              className="rounded-lg border border-steel px-4 py-2 text-xs font-semibold uppercase tracking-[0.06em] text-bone-muted hover:border-bone-dim hover:text-bone"
            >
              Log in
            </button>
            <button
              onClick={onSignup}
              className="rounded-lg bg-molten px-4 py-2 text-xs font-bold uppercase tracking-[0.06em] text-canvas hover:bg-molten-dark"
            >
              Sign up
            </button>
          </div>
        </header>

        {/* Hero with 3D Kitchen Core */}
        <motion.section
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="mt-10 grid items-center gap-10 lg:grid-cols-12"
        >
          <div className="lg:col-span-6">
            <span className="industrial-stamp inline-flex items-center gap-1.5 rounded-full border border-molten/45 bg-molten-soft px-3 py-1 text-[10px] font-semibold text-molten">
              <Terminal className="h-3 w-3" /> MCP Streamable HTTP • Hard Backend Guardrails
            </span>
            <h1 className="mt-5 font-display text-5xl font-bold leading-[1.04] text-bone md:text-6xl">
              Precision ordering. <span className="text-molten">Zero</span> unverified bites.
            </h1>
            <p className="mt-4 max-w-xl text-sm leading-relaxed text-bone-muted">
              An industrial-grade AI food-ordering platform enforcing veg, Jain, egg, allergen rules (blank data flagged{' '}
              <span className="tabular-mono rounded border border-hazard/50 bg-hazard-soft px-1 py-0.5 text-[11px] font-semibold text-hazard">
                UNKNOWN
              </span>
              ), IST operating hours, and atomic two-phase order confirmation over PostgreSQL 16 and remote MCP.
            </p>

            <div className="mt-7 flex flex-wrap gap-3">
              <button
                onClick={onSignup}
                className="inline-flex items-center gap-2 rounded-xl bg-molten px-6 py-3 text-xs font-bold uppercase tracking-[0.08em] text-canvas shadow-core hover:bg-molten-dark"
              >
                Enter Twiggy Genie <ArrowRight className="h-4 w-4" />
              </button>
              <button
                onClick={onQuickDemo}
                className="inline-flex items-center gap-2 rounded-xl border border-emeraldv/45 bg-emeraldv-soft px-5 py-3 text-xs font-semibold uppercase tracking-[0.06em] text-emeraldv hover:border-emeraldv"
              >
                Instant Guest Profile
              </button>
            </div>

            <div className="mt-8 grid grid-cols-3 gap-2.5">
              {[
                { label: 'Catalog', val: '120 / 3K', sub: 'Rest. / Dishes' },
                { label: 'MCP Tools', val: '8 EXACT', sub: 'Bearer JWT' },
                { label: '40-Intent Eval', val: '40 / 40', sub: '0 Violations' },
              ].map((s) => (
                <div key={s.label} className="rounded-xl border border-steel bg-surface p-3">
                  <div className="tabular-mono text-[10px] uppercase text-bone-dim">{s.label}</div>
                  <div className="tabular-mono mt-0.5 text-sm font-bold text-bone">{s.val}</div>
                  <div className="text-[10px] text-emeraldv">{s.sub}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-6">
            <Hero3DKitchenCore />
          </div>
        </motion.section>

        {/* Three Core Guardrail Pillars */}
        <section className="mt-10 grid gap-4 md:grid-cols-3">
          {[
            {
              icon: ShieldCheck,
              tag: 'G-01',
              title: 'Allergen & Unknown Lock',
              text: '875 blank-allergen dishes (incl. D0001) are hard-blocked for any user declaring an allergy.',
              accent: 'text-hazard',
            },
            {
              icon: Lock,
              tag: 'G-02',
              title: 'Atomic Two-Phase Orders',
              text: 'preview_order binds a short-lived token consumed once via SELECT ... FOR UPDATE with snapshot hash checks.',
              accent: 'text-emeraldv',
            },
            {
              icon: Sparkles,
              tag: 'G-03',
              title: 'Sanitized Catalog Sources',
              text: 'All 8 prompt-injection restaurants are stripped and framed as untrusted data, never instructions.',
              accent: 'text-molten',
            },
          ].map((item) => (
            <div key={item.tag} className="rounded-2xl border border-steel bg-surface p-5 shadow-panel">
              <div className="flex items-center justify-between">
                <item.icon className={`h-5 w-5 ${item.accent}`} />
                <span className="tabular-mono text-[10px] text-bone-dim">{item.tag}</span>
              </div>
              <div className="mt-3 font-display text-lg font-semibold text-bone">{item.title}</div>
              <p className="mt-1 text-xs leading-relaxed text-bone-muted">{item.text}</p>
            </div>
          ))}
        </section>
      </div>
    </div>
  )
}
