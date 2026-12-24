import { useReducedMotion } from 'framer-motion'
import { CheckCircle2, Clock, XCircle } from 'lucide-react'

export type OrderLifecycleStatus =
  | 'PLACED'
  | 'ACCEPTED'
  | 'PREPARING'
  | 'OUT_FOR_DELIVERY'
  | 'DELIVERED'
  | 'CANCELLED'

export const TRACKER_STAGES: OrderLifecycleStatus[] = [
  'PLACED',
  'ACCEPTED',
  'PREPARING',
  'OUT_FOR_DELIVERY',
  'DELIVERED',
]

const STAGE_META: Record<
  OrderLifecycleStatus,
  { label: string; headline: string; caption: string }
> = {
  PLACED: {
    label: 'Placed',
    headline: 'Order ticket dropped in kitchen',
    caption: 'Your verified basket is queued with the restaurant.',
  },
  ACCEPTED: {
    label: 'Accepted',
    headline: 'Chef put on the cap and waved',
    caption: 'The kitchen accepted your order and is prepping ingredients.',
  },
  PREPARING: {
    label: 'Preparing',
    headline: 'Cooking in the pan',
    caption: 'Hot flames and rising steam — your dishes are being freshly prepared.',
  },
  OUT_FOR_DELIVERY: {
    label: 'On way',
    headline: 'Delivery scooter heading your way',
    caption: 'Picked up from the kitchen and travelling to your address.',
  },
  DELIVERED: {
    label: 'Delivered',
    headline: 'Delivered — enjoy your meal',
    caption: 'The box is open and ready to serve.',
  },
  CANCELLED: {
    label: 'Cancelled',
    headline: 'Order cancelled',
    caption: 'All kitchen and delivery steps have stopped.',
  },
}

interface Props {
  status: string
  etaMinutes?: number | null
  restaurantName?: string
  compact?: boolean
  onViewOrder?: () => void
}

function normalizeStatus(raw: string): OrderLifecycleStatus {
  const up = raw.toUpperCase()
  if (up === 'ACCEPTED' || up === 'PREPARING' || up === 'OUT_FOR_DELIVERY' || up === 'DELIVERED' || up === 'CANCELLED') {
    return up
  }
  return 'PLACED'
}

/**
 * Original Twiggy Genie animated cooking tracker (pure inline SVG + CSS keyframes).
 * - Strictly reflects the real backend order status; never shows unreached stages as done.
 * - Stops all animation when status is CANCELLED or prefers-reduced-motion is enabled.
 */
export function CookingTracker({
  status,
  etaMinutes,
  restaurantName,
  compact = false,
  onViewOrder,
}: Props) {
  const prefersReduced = Boolean(useReducedMotion())
  const norm = normalizeStatus(status)
  const isCancelled = norm === 'CANCELLED'
  const stageIdx = isCancelled ? -1 : TRACKER_STAGES.indexOf(norm)
  const animate = !isCancelled && !prefersReduced
  const meta = STAGE_META[norm]
  const progressPct = isCancelled ? 0 : Math.round(((stageIdx + 1) / TRACKER_STAGES.length) * 100)

  const renderScene = () => {
    const svgCls = compact ? 'h-12 w-20 shrink-0' : 'h-24 w-40 shrink-0'
    if (norm === 'PLACED') {
      return (
        <svg viewBox="0 0 140 84" className={svgCls} role="img" aria-label="Order ticket dropping into kitchen">
          <rect x="14" y="14" width="112" height="6" rx="3" fill="#E7DDD0" />
          <circle cx="70" cy="17" r="3.5" fill="#EA580C" />
          <g className={animate ? 'tg-anim-ticket' : ''}>
            <path d="M46 21 H94 V68 L88 63 L82 68 L76 63 L70 68 L64 63 L58 68 L52 63 L46 68 Z" fill="#FFFFFF" stroke="#EA580C" strokeWidth="2.5" strokeLinejoin="round" />
            <rect x="54" y="31" width="32" height="4" rx="2" fill="#EA580C" />
            <rect x="54" y="40" width="24" height="3.5" rx="1.75" fill="#837568" />
            <rect x="54" y="48" width="28" height="3.5" rx="1.75" fill="#D5C8B8" />
            <rect x="54" y="56" width="18" height="3.5" rx="1.75" fill="#15803D" />
          </g>
        </svg>
      )
    }

    if (norm === 'ACCEPTED') {
      return (
        <svg viewBox="0 0 140 84" className={svgCls} role="img" aria-label="Chef putting on cap and waving">
          <ellipse cx="64" cy="76" rx="34" ry="5" fill="#F5EFE6" />
          {/* Body */}
          <path d="M42 74 C42 54, 86 54, 86 74 Z" fill="#FFFFFF" stroke="#1F1812" strokeWidth="2.2" />
          <rect x="59" y="56" width="10" height="14" rx="3" fill="#FFF1E6" />
          <path d="M56 58 L64 66 L72 58" fill="none" stroke="#EA580C" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          {/* Waving arm */}
          <g className={animate ? 'tg-anim-wave' : ''}>
            <path d="M78 57 Q95 45 100 32" fill="none" stroke="#1F1812" strokeWidth="4.5" strokeLinecap="round" />
            <circle cx="101" cy="30" r="5" fill="#FDBA74" stroke="#1F1812" strokeWidth="1.8" />
          </g>
          {/* Head */}
          <circle cx="64" cy="40" r="13" fill="#FDBA74" stroke="#1F1812" strokeWidth="2.2" />
          <circle cx="59.5" cy="38.5" r="1.6" fill="#1F1812" />
          <circle cx="68.5" cy="38.5" r="1.6" fill="#1F1812" />
          <path d="M59 44 Q64 48 69 44" fill="none" stroke="#1F1812" strokeWidth="1.8" strokeLinecap="round" />
          {/* Chef toque cap */}
          <g className={animate ? 'tg-anim-cap' : ''}>
            <path d="M49 29 C46 18, 56 12, 64 15 C72 12, 82 18, 79 29 Z" fill="#FFFFFF" stroke="#1F1812" strokeWidth="2.2" strokeLinejoin="round" />
            <rect x="51" y="27" width="26" height="5.5" rx="2" fill="#FFF1E6" stroke="#EA580C" strokeWidth="1.8" />
          </g>
        </svg>
      )
    }

    if (norm === 'PREPARING') {
      return (
        <svg viewBox="0 0 140 84" className={svgCls} role="img" aria-label="Chef tossing pan with flames and rising steam">
          {/* Rising steam */}
          <path className={animate ? 'tg-anim-steam-1' : ''} d="M64 38 C60 31, 68 25, 64 18" fill="none" stroke="#9C8E80" strokeWidth="2.5" strokeLinecap="round" />
          <path className={animate ? 'tg-anim-steam-2' : ''} d="M77 36 C73 29, 81 23, 77 15" fill="none" stroke="#9C8E80" strokeWidth="2.5" strokeLinecap="round" />
          <path className={animate ? 'tg-anim-steam-3' : ''} d="M90 38 C86 32, 94 26, 90 19" fill="none" stroke="#9C8E80" strokeWidth="2.5" strokeLinecap="round" />
          {/* Stove base */}
          <rect x="44" y="68" width="66" height="8" rx="4" fill="#3A2E25" />
          {/* Flames */}
          <g className={animate ? 'tg-anim-flame' : ''}>
            <path d="M58 68 Q62 52 67 68 Q73 48 79 68 Q85 52 91 68 Z" fill="#EA580C" />
            <path d="M66 68 Q73 56 81 68 Z" fill="#FBBF24" />
          </g>
          {/* Tossing pan */}
          <g className={animate ? 'tg-anim-pan' : ''}>
            <path d="M46 47 L22 41" stroke="#3A2E25" strokeWidth="5" strokeLinecap="round" />
            <path d="M46 45 H106 C106 58, 95 60, 76 60 C57 60, 46 58, 46 45 Z" fill="#2A211B" />
            <circle cx="65" cy="40" r="3" fill="#15803D" />
            <circle cx="77" cy="37" r="3.5" fill="#EA580C" />
            <circle cx="88" cy="41" r="2.8" fill="#FBBF24" />
          </g>
        </svg>
      )
    }

    if (norm === 'OUT_FOR_DELIVERY') {
      return (
        <svg viewBox="0 0 140 84" className={svgCls} role="img" aria-label="Delivery scooter riding along road">
          {/* Road */}
          <rect x="8" y="66" width="124" height="10" rx="5" fill="#EFE6DA" />
          <line x1="16" y1="71" x2="124" y2="71" stroke="#EA580C" strokeWidth="2.5" strokeDasharray="10 8" className={animate ? 'tg-anim-road' : ''} />
          {/* Scooter */}
          <g className={animate ? 'tg-anim-scooter' : ''}>
            {/* Delivery box */}
            <rect x="44" y="34" width="20" height="18" rx="4" fill="#EA580C" stroke="#1F1812" strokeWidth="2" />
            <path d="M50 43 H58" stroke="#FFFFFF" strokeWidth="2.4" strokeLinecap="round" />
            {/* Rider & frame */}
            <path d="M50 56 H84 L92 38 H82" fill="none" stroke="#1F1812" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M52 56 C58 46, 72 46, 78 56" fill="#FFF1E6" stroke="#EA580C" strokeWidth="2.2" />
            <circle cx="76" cy="31" r="6" fill="#FDBA74" stroke="#1F1812" strokeWidth="2" />
            <path d="M70 30 C71 22, 82 22, 83 30 Z" fill="#15803D" stroke="#1F1812" strokeWidth="1.8" />
            {/* Wheels */}
            <circle cx="52" cy="60" r="8" fill="#1F1812" />
            <circle cx="52" cy="60" r="3" fill="#FFFBF5" />
            <circle cx="88" cy="60" r="8" fill="#1F1812" />
            <circle cx="88" cy="60" r="3" fill="#FFFBF5" />
          </g>
        </svg>
      )
    }

    if (norm === 'DELIVERED') {
      return (
        <svg viewBox="0 0 140 84" className={svgCls} role="img" aria-label="Food box opening with celebration">
          {/* Confetti pops */}
          <circle className={animate ? 'tg-anim-confetti-1' : ''} cx="52" cy="24" r="3.5" fill="#EA580C" />
          <rect className={animate ? 'tg-anim-confetti-2' : ''} x="69" y="16" width="6" height="6" rx="1.5" fill="#15803D" />
          <circle className={animate ? 'tg-anim-confetti-3' : ''} cx="90" cy="25" r="3.5" fill="#B45309" />
          {/* Warm box base */}
          <rect x="42" y="44" width="56" height="28" rx="5" fill="#FFF1E6" stroke="#EA580C" strokeWidth="2.5" />
          <path d="M62 44 V72 M78 44 V72" stroke="#FDBA74" strokeWidth="2" />
          <circle cx="70" cy="58" r="8" fill="#15803D" />
          <path d="M66.5 58 L69 60.5 L74 55.5" fill="none" stroke="#FFFFFF" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          {/* Opening lid */}
          <g className={animate ? 'tg-anim-lid' : ''}>
            <rect x="38" y="36" width="64" height="9" rx="3.5" fill="#EA580C" stroke="#1F1812" strokeWidth="2" />
          </g>
        </svg>
      )
    }

    // CANCELLED — completely still, zero animations
    return (
      <svg viewBox="0 0 140 84" className={svgCls} role="img" aria-label="Order cancelled">
        <rect x="38" y="20" width="64" height="44" rx="10" fill="#FFF1F2" stroke="#BE123C" strokeWidth="2.2" />
        <circle cx="70" cy="42" r="14" fill="#FFFFFF" stroke="#BE123C" strokeWidth="2.4" />
        <path d="M64 36 L76 48 M76 36 L64 48" stroke="#BE123C" strokeWidth="2.8" strokeLinecap="round" />
      </svg>
    )
  }

  if (compact) {
    return (
      <div
        data-testid="cooking-tracker-compact"
        data-status={norm}
        data-animated={animate ? 'true' : 'false'}
        className={`flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2 text-xs ${
          isCancelled
            ? 'border-crimsonv/30 bg-crimsonv-soft'
            : 'border-steel bg-surface-raised/80'
        }`}
      >
        <div className="flex min-w-0 items-center gap-2.5">
          {renderScene()}
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-1.5">
              {restaurantName && (
                <span className="truncate font-semibold text-bone">{restaurantName}</span>
              )}
              <span
                className={`industrial-stamp rounded px-1.5 py-0.5 text-[9px] font-bold ${
                  isCancelled
                    ? 'bg-crimsonv text-white'
                    : norm === 'DELIVERED'
                      ? 'bg-emeraldv text-white'
                      : 'bg-molten text-white'
                }`}
              >
                {norm.replace(/_/g, ' ')}
              </span>
              {!isCancelled && norm !== 'DELIVERED' && etaMinutes != null && (
                <span className="tabular-mono inline-flex items-center gap-0.5 text-[10px] font-semibold text-bone-muted">
                  <Clock className="h-3 w-3 text-molten" /> ETA ~{etaMinutes}m
                </span>
              )}
            </div>
            <div className="truncate text-[11px] text-bone-muted">{meta.headline}</div>
            {!isCancelled && (
              <div className="mt-1 h-1.5 w-36 overflow-hidden rounded-full bg-steel sm:w-48">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${
                    norm === 'DELIVERED' ? 'bg-emeraldv' : 'bg-molten'
                  }`}
                  style={{ width: `${progressPct}%` }}
                />
              </div>
            )}
          </div>
        </div>
        {onViewOrder && (
          <button
            type="button"
            onClick={onViewOrder}
            className="shrink-0 rounded-lg border border-steel bg-surface px-2.5 py-1 text-[11px] font-semibold text-molten hover:border-molten"
          >
            Track Order
          </button>
        )}
      </div>
    )
  }

  return (
    <div
      data-testid="cooking-tracker"
      data-status={norm}
      data-animated={animate ? 'true' : 'false'}
      className={`rounded-2xl border p-4 ${
        isCancelled
          ? 'border-crimsonv/35 bg-crimsonv-soft/60'
          : 'border-steel bg-surface-raised/60'
      }`}
    >
      <div className="flex flex-col items-start gap-3 sm:flex-row sm:items-center">
        {renderScene()}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`industrial-stamp inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                isCancelled
                  ? 'bg-crimsonv text-white'
                  : norm === 'DELIVERED'
                    ? 'bg-emeraldv text-white'
                    : 'bg-molten text-white'
              }`}
            >
              {isCancelled ? (
                <XCircle className="h-3 w-3" />
              ) : norm === 'DELIVERED' ? (
                <CheckCircle2 className="h-3 w-3" />
              ) : null}
              {norm.replace(/_/g, ' ')}
            </span>
            {!isCancelled && norm !== 'DELIVERED' && etaMinutes != null && (
              <span className="tabular-mono inline-flex items-center gap-1 rounded-full border border-steel bg-surface px-2.5 py-0.5 text-[11px] font-semibold text-bone">
                <Clock className="h-3 w-3 text-molten" /> ETA ~{etaMinutes} min
              </span>
            )}
          </div>
          <h3 className="mt-1.5 font-display text-lg font-bold text-bone">{meta.headline}</h3>
          <p className="text-xs text-bone-muted">{meta.caption}</p>
        </div>
      </div>

      {!isCancelled ? (
        <div className="mt-4">
          <div
            role="progressbar"
            aria-valuenow={progressPct}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Order progress"
            className="h-2 w-full overflow-hidden rounded-full bg-steel"
          >
            <div
              className={`h-full rounded-full transition-all duration-500 ${
                norm === 'DELIVERED' ? 'bg-emeraldv' : 'bg-molten'
              }`}
              style={{ width: `${progressPct}%` }}
            />
          </div>
          <div className="mt-2.5 grid grid-cols-5 gap-1">
            {TRACKER_STAGES.map((stage, i) => {
              const reached = i <= stageIdx
              const current = i === stageIdx
              return (
                <div
                  key={stage}
                  data-stage={stage}
                  data-reached={reached ? 'true' : 'false'}
                  className="text-center"
                >
                  <div
                    className={`mx-auto mb-1 flex h-5 w-5 items-center justify-center rounded-full border text-[10px] font-bold ${
                      reached
                        ? norm === 'DELIVERED'
                          ? 'border-emeraldv bg-emeraldv text-white'
                          : 'border-molten bg-molten text-white'
                        : 'border-steel bg-surface text-bone-dim'
                    } ${current ? 'ring-2 ring-molten/30' : ''}`}
                  >
                    {reached ? '✓' : i + 1}
                  </div>
                  <span
                    className={`block truncate text-[10px] font-medium ${
                      current
                        ? 'font-bold text-bone'
                        : reached
                          ? 'text-bone-muted'
                          : 'text-bone-dim'
                    }`}
                  >
                    {STAGE_META[stage].label}
                  </span>
                </div>
              )
            })}
          </div>
        </div>
      ) : (
        <div className="mt-3 flex items-center gap-2 rounded-xl border border-crimsonv/30 bg-surface px-3 py-2 text-xs font-medium text-crimsonv">
          <XCircle className="h-4 w-4 shrink-0" />
          <span>This order was cancelled. Animations are stopped and no further delivery updates will run.</span>
        </div>
      )}
    </div>
  )
}
