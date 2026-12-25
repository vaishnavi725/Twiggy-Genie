import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import {
  AlertTriangle,
  Check,
  ChevronDown,
  Clock,
  Lock,
  MessageSquarePlus,
  Mic,
  MicOff,
  Minus,
  Plus,
  Receipt,
  Send,
  ShieldCheck,
  Trash2,
  Volume2,
  VolumeX,
} from 'lucide-react'
import { api } from '../lib/api'
import { useI18n } from '../i18n'
import { buildFoodSvgFallback, getCuisineImage, getDishImage } from '../lib/foodImages'
import { getSnapshotDiff } from '../lib/ledger'
import { buildPreviewSpeechText, useVoiceOrdering } from '../lib/voice'
import { CookingTracker } from './CookingTracker'
import { SafeBasketProof } from './SafeBasketProof'
import type {
  CartSummary,
  ChatMessage,
  ConversationSummary,
  OrderPreview,
  OrderRecord,
  Profile,
  Restaurant,
  StreamEvent,
} from '../types'

const MAX_CHAT_LENGTH = 2000
const ACTIVE_ORDER_STATUSES = new Set(['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY'])
const ORDER_POLL_FALLBACK_MS = 10000
const ORDER_SSE_INITIAL_RETRY_MS = 1000
const ORDER_SSE_MAX_RETRY_MS = 15000

function pickActiveOrder(orders: OrderRecord[]): OrderRecord | null {
  return orders.find((o) => ACTIVE_ORDER_STATUSES.has(o.status)) || null
}

function convKeyForUser(userId: string): string {
  return `twiggy_genie_active_conv:${userId}`
}

function readStoredConvId(userId: string): string | null {
  try {
    return window.sessionStorage.getItem(convKeyForUser(userId))
  } catch {
    return null
  }
}

function writeStoredConvId(userId: string, convId: string | null): void {
  try {
    if (convId) window.sessionStorage.setItem(convKeyForUser(userId), convId)
    else window.sessionStorage.removeItem(convKeyForUser(userId))
  } catch {
    // ignore storage restriction
  }
}

interface Props {
  profile: Profile
  cart: CartSummary | null
  onCartUpdated: (cart: CartSummary) => void
  onNavigate: (tab: 'discover' | 'orders' | 'profile') => void
  initialDraft?: string
  onDraftConsumed?: () => void
}

export function GenieChatPage({
  profile,
  cart,
  onCartUpdated,
  onNavigate,
  initialDraft,
  onDraftConsumed,
}: Props) {
  const { locale, t } = useI18n()
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [activeConvId, setActiveConvId] = useState<string | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [streamingEvents, setStreamingEvents] = useState<StreamEvent[]>([])
  const [sending, setSending] = useState(false)
  const [activePreview, setActivePreview] = useState<OrderPreview | null>(null)
  const [highValueAck, setHighValueAck] = useState(false)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [placingOrder, setPlacingOrder] = useState(false)
  const [cartNotice, setCartNotice] = useState('')
  const [cartError, setCartError] = useState('')
  const [activeOrder, setActiveOrder] = useState<OrderRecord | null>(null)
  const [orderStreamConnected, setOrderStreamConnected] = useState(false)

  const refreshActiveOrder = async () => {
    try {
      const orders = await api.listOrders()
      setActiveOrder(pickActiveOrder(orders))
    } catch {
      // ignore transient poll failure
    }
  }

  // Push order status changes over authenticated per-user SSE with auto-reconnect
  useEffect(() => {
    let cancelled = false
    let retryDelay = ORDER_SSE_INITIAL_RETRY_MS
    let retryTimer: number | null = null
    let controller: AbortController | null = null

    const connect = async () => {
      if (cancelled) return
      controller = new AbortController()
      try {
        await api.streamOrders({
          signal: controller.signal,
          onOpen: () => {
            if (cancelled) return
            retryDelay = ORDER_SSE_INITIAL_RETRY_MS
            setOrderStreamConnected(true)
          },
          onSnapshot: (orders) => {
            if (cancelled) return
            setActiveOrder((prev) => {
              const latestActive = pickActiveOrder(orders)
              if (latestActive) return latestActive
              // Preserve a just-placed terminal banner only if it isn't stale on reconnect
              return prev && ACTIVE_ORDER_STATUSES.has(prev.status) ? null : prev
            })
          },
          onOrderUpdate: (order) => {
            if (cancelled) return
            setActiveOrder((prev) => {
              if (ACTIVE_ORDER_STATUSES.has(order.status)) return order
              if (prev && prev.id === order.id) return order
              return prev
            })
          },
        })
      } catch {
        if (cancelled) return
        setOrderStreamConnected(false)
        void refreshActiveOrder()
        const wait = retryDelay
        retryDelay = Math.min(ORDER_SSE_MAX_RETRY_MS, retryDelay * 2)
        retryTimer = window.setTimeout(() => {
          void connect()
        }, wait)
      }
    }

    void connect()

    return () => {
      cancelled = true
      setOrderStreamConnected(false)
      if (retryTimer !== null) window.clearTimeout(retryTimer)
      controller?.abort()
    }
  }, [profile.user_id])

  // Keep 10-second polling strictly as a fallback when SSE is disconnected
  useEffect(() => {
    if (orderStreamConnected || !activeOrder || !ACTIVE_ORDER_STATUSES.has(activeOrder.status)) {
      return
    }
    const timer = window.setInterval(() => {
      void refreshActiveOrder()
    }, ORDER_POLL_FALLBACK_MS)
    return () => window.clearInterval(timer)
  }, [orderStreamConnected, activeOrder?.id, activeOrder?.status])
  const [quickRestaurants, setQuickRestaurants] = useState<Restaurant[]>([])
  const [error, setError] = useState('')

  const voice = useVoiceOrdering({
    locale,
    onTranscript: (text) => {
      setInput(text.slice(0, MAX_CHAT_LENGTH))
      if (error && text.length <= MAX_CHAT_LENGTH) setError('')
    },
  })

  useEffect(() => {
    if (initialDraft) {
      setInput(initialDraft)
      onDraftConsumed?.()
    }
  }, [initialDraft, onDraftConsumed])

  const loadConversations = async () => {
    try {
      setConversations(await api.listConversations())
    } catch {
      // ignore initial empty
    }
  }

  const loadQuickRail = async () => {
    try {
      const res = await api.searchRestaurants({ city: profile.city, open_only: 'false', page_size: '6' })
      setQuickRestaurants(res.items)
    } catch {
      // non-blocking sidebar preview
    }
  }

  useEffect(() => {
    loadConversations()
    loadQuickRail()
  }, [profile.city])

  useEffect(() => {
    setHighValueAck(false)
  }, [activePreview?.confirmation_id])

  const openConversation = async (id: string) => {
    setActiveConvId(id)
    writeStoredConvId(profile.user_id, id)
    try {
      const rows = await api.getMessages(id)
      setMessages(
        rows.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          tool_trace: m.tool_trace,
          agent_steps: m.metadata?.agent_steps || [],
          preview: m.metadata?.preview || null,
        })),
      )
      const lastPrev = [...rows].reverse().find((r) => r.metadata?.preview)?.metadata?.preview || null
      setActivePreview(lastPrev)
    } catch {
      setActiveConvId(null)
      writeStoredConvId(profile.user_id, null)
      setMessages([])
      setActivePreview(null)
    }
  }

  useEffect(() => {
    const saved = readStoredConvId(profile.user_id)
    if (saved) {
      void openConversation(saved)
    }
  }, [profile.user_id])

  const sendMessage = async (text?: string) => {
    const raw = text ?? input
    const msg = raw.trim()
    if (!msg || sending) return
    if (msg.length > MAX_CHAT_LENGTH) {
      setError(`Message is too long (${msg.length}/${MAX_CHAT_LENGTH} characters). Please shorten it.`)
      return
    }
    const isFromInput = text === undefined
    if (isFromInput) setInput('')
    if (voice.listening) voice.stopListening()
    setError('')
    setSending(true)
    setStreamingEvents([])

    const tempId = `u-${Date.now()}`
    setMessages((prev) => [...prev, { id: tempId, role: 'user', content: msg }])

    try {
      const collected: StreamEvent[] = []
      const res = await api.streamChat(msg, activeConvId, (ev) => {
        collected.push(ev)
        setStreamingEvents([...collected])
      }, locale)
      setActiveConvId(res.conversation_id)
      writeStoredConvId(profile.user_id, res.conversation_id)
      if (res.cart) onCartUpdated(res.cart)
      if (res.preview) setActivePreview(res.preview)
      if (res.order) {
        setActivePreview(null)
        const incomingOrder = res.order
        if (incomingOrder.status) {
          setActiveOrder((prev) => {
            if (ACTIVE_ORDER_STATUSES.has(incomingOrder.status)) return incomingOrder
            if (prev && prev.id === incomingOrder.id) return incomingOrder
            return prev
          })
        } else {
          void refreshActiveOrder()
        }
      }
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          content: res.reply,
          agent_steps: res.agent_steps || [],
          tool_trace: res.tool_trace,
          preview: res.preview,
          events: collected,
          recommendations: res.recommendations,
        },
      ])
      if (res.preview) {
        voice.speak(buildPreviewSpeechText(res.preview))
      } else {
        voice.speak(res.reply)
      }
      await loadConversations()
    } catch (e) {
      if (isFromInput) setInput(raw)
      setMessages((prev) => prev.filter((m) => m.id !== tempId))
      setError(e instanceof Error ? e.message : 'Genie request failed')
    } finally {
      setSending(false)
      setStreamingEvents([])
    }
  }

  const handleConfirmOrder = async (preview: OrderPreview) => {
    if (preview.high_value_required) {
      await sendMessage('yes, confirm high value order')
    } else {
      await sendMessage('yes, place the order')
    }
  }

  const handleQty = async (dishId: string, qty: number) => {
    setCartError('')
    try {
      const updated = await api.updateCartItem(dishId, Math.max(0, qty))
      onCartUpdated(updated)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Cart update failed')
    }
  }

  const handlePreviewFromCart = async () => {
    setCartError('')
    setCartNotice('')
    setPreviewLoading(true)
    try {
      const preview = await api.previewOrder()
      setActivePreview(preview)
      setHighValueAck(false)
      setCartNotice('Preview ready. Review the checks below and explicitly confirm to place your order.')
      voice.speak(buildPreviewSpeechText(preview))
    } catch (e) {
      setCartError(e instanceof Error ? e.message : 'Could not preview order')
    } finally {
      setPreviewLoading(false)
    }
  }

  const handlePlaceFromCart = async () => {
    if (!activePreview || placingOrder) return
    if (activePreview.high_value_required && !highValueAck) return
    if (snapshotDiff && !snapshotDiff.inSync) {
      setCartError('Cart changed since preview. Click Preview Order again.')
      return
    }
    setCartError('')
    setPlacingOrder(true)
    try {
      const placed = await api.placeOrder(activePreview.confirmation_id, highValueAck)
      setActivePreview(null)
      setHighValueAck(false)
      if (placed?.status) setActiveOrder(placed)
      else void refreshActiveOrder()
      setCartNotice('Order placed! Track it in Orders.')
      onCartUpdated(await api.getCart())
    } catch (e) {
      setCartError(e instanceof Error ? e.message : 'Order placement failed')
    } finally {
      setPlacingOrder(false)
    }
  }

  const snapshotDiff = activePreview && cart ? getSnapshotDiff(activePreview, cart) : null

  return (
    <div className="grid min-h-[calc(100vh-56px)] grid-cols-1 lg:grid-cols-12">
      {/* Left Rail: Compact Industrial Discovery & Conversations */}
      <aside className="hidden border-r border-steel bg-surface/65 p-3.5 lg:col-span-3 lg:flex lg:flex-col">
        <button
          onClick={() => {
            setActiveConvId(null)
            writeStoredConvId(profile.user_id, null)
            setMessages([])
            setActivePreview(null)
          }}
          className="flex w-full items-center justify-center gap-2 rounded-lg bg-molten py-2.5 text-[11px] font-bold uppercase tracking-[0.06em] text-canvas hover:bg-molten-dark"
        >
          <MessageSquarePlus className="h-3.5 w-3.5" /> {t('newChat')}
        </button>

        {/* Quick Kitchen Feed with dark-studio thumbnails */}
        <div className="mt-3.5 rounded-xl border border-steel bg-canvas/80 p-2.5">
          <div className="mb-2 flex items-center justify-between border-b border-steel pb-1.5">
            <span className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-bone-dim">
              Kitchen Feed • {profile.city}
            </span>
            <button onClick={() => onNavigate('discover')} className="text-[10px] font-semibold text-molten hover:underline">
              All
            </button>
          </div>
          <div className="max-h-56 space-y-2 overflow-y-auto pr-0.5 scrollbar-thin">
            {quickRestaurants.map((r) => (
              <button
                key={r.id}
                onClick={() => onNavigate('discover')}
                className="flex w-full items-center gap-2.5 rounded-lg border border-steel/70 bg-surface p-1.5 text-left transition hover:border-molten/60"
              >
                <img
                  src={getCuisineImage(r.cuisine, r.id)}
                  alt={`${r.cuisine} — illustrative photo`}
                  title="Illustrative photo"
                  loading="lazy"
                  decoding="async"
                  onError={(e) => {
                    e.currentTarget.src = buildFoodSvgFallback(r.cuisine)
                  }}
                  className={`h-10 w-12 shrink-0 rounded object-cover ${!r.is_orderable_now ? 'grayscale brightness-50' : ''}`}
                />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-[11px] font-semibold text-bone">{r.name}</div>
                  <div className="tabular-mono flex items-center gap-1.5 text-[9px] text-bone-dim">
                    <span>{r.cuisine}</span>
                    {r.is_orderable_now ? (
                      <span className="text-emeraldv">OPEN ~{r.eta_minutes}m</span>
                    ) : (
                      <span className="text-crimsonv">CLOSED</span>
                    )}
                    {r.injection_flagged && <span className="text-molten">• SANITIZED</span>}
                  </div>
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Past conversations */}
        <div className="mt-3.5 flex-1 overflow-y-auto scrollbar-thin">
          <div className="tabular-mono mb-1.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-bone-dim">
            Session Log
          </div>
          <div className="space-y-1">
            {conversations.map((c) => (
              <button
                key={c.id}
                onClick={() => openConversation(c.id)}
                className={`w-full truncate rounded-lg border px-2.5 py-2 text-left text-xs transition ${
                  activeConvId === c.id
                    ? 'border-molten/70 bg-molten-soft text-bone'
                    : 'border-transparent text-bone-muted hover:border-steel hover:bg-surface'
                }`}
              >
                {c.title}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-3 grid grid-cols-2 gap-2">
          <button
            onClick={() => onNavigate('discover')}
            className="rounded-lg border border-steel bg-surface py-2 text-[11px] font-semibold uppercase tracking-[0.06em] text-bone-muted hover:border-bone-dim hover:text-bone"
          >
            Restaurants
          </button>
          <button
            onClick={() => onNavigate('orders')}
            className="rounded-lg border border-steel bg-surface py-2 text-[11px] font-semibold uppercase tracking-[0.06em] text-bone-muted hover:border-bone-dim hover:text-bone"
          >
            Orders
          </button>
        </div>
      </aside>

      {/* Centre Pane: Genie SSE Stream & Expandable Step-Pipeline Tool Trace */}
      <section className="flex flex-col lg:col-span-6">
        {activeOrder && (
          <div data-testid="chat-live-order-banner">
            <CookingTracker
              compact
              status={activeOrder.status}
              etaMinutes={activeOrder.eta_minutes}
              restaurantName={activeOrder.restaurant_name}
              onViewOrder={() => onNavigate('orders')}
            />
          </div>
        )}
        <div className="flex-1 space-y-4 overflow-y-auto p-4 md:p-6 scrollbar-thin">
          {messages.length === 0 ? (
            <div className="mx-auto max-w-lg py-10 text-left">
              <div className="industrial-stamp mb-2 inline-flex items-center gap-1.5 rounded-full border border-emeraldv/45 bg-emeraldv-soft px-3 py-0.5 text-[10px] font-semibold text-emeraldv">
                <span className="h-1.5 w-1.5 rounded-full bg-emeraldv pulse-open" />
                {t('engineOnline')}
              </div>
              <h2 className="font-display break-words text-2xl font-bold leading-snug text-bone sm:text-4xl">
                {t('whatCraving')}
              </h2>
              <p className="mt-2 text-xs leading-relaxed text-bone-muted">{t('chatIntro')}</p>
              <div className="mt-6 grid gap-2 text-left">
                {[t('example1'), t('example2'), t('example3'), t('example4')].map((ex, i) => (
                  <button
                    key={i}
                    onClick={() => sendMessage(ex)}
                    className="flex w-full items-start gap-2.5 rounded-xl border border-steel bg-surface px-3.5 py-2.5 text-left text-xs font-medium text-bone transition hover:border-molten/70"
                  >
                    <span className="tabular-mono shrink-0 text-[10px] font-bold text-molten">0{i + 1}</span>
                    <span className="text-left break-words">“{ex}”</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) => {
              const hasSanitizedSource =
                Boolean(m.recommendations?.some((r) => r.injection_flagged)) ||
                /catalog text sanitized|embedded instructions ignored/i.test(m.content)

              return (
                <motion.div
                  key={m.id}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[92%] rounded-2xl border px-4 py-3 text-sm leading-relaxed ${
                      m.role === 'user'
                        ? 'border-molten/50 bg-molten text-canvas font-medium'
                        : 'border-steel bg-surface text-bone shadow-panel'
                    }`}
                  >
                    {m.role === 'assistant' && hasSanitizedSource && (
                      <div className="mb-2">
                        <span className="industrial-stamp inline-flex items-center gap-1 rounded border border-molten/70 bg-molten-soft px-2 py-0.5 text-[10px] font-bold text-molten">
                          <ShieldCheck className="h-3 w-3" /> Sanitized Source
                        </span>
                      </div>
                    )}

                    <div className="whitespace-pre-wrap">{m.content}</div>

                    {((m.agent_steps && m.agent_steps.length > 0) || (m.tool_trace && m.tool_trace.length > 0)) && (
                      <details
                        open
                        data-testid="agent-trace-details"
                        className="mt-3 rounded-lg border border-steel bg-canvas/85 p-2.5 text-[11px] text-bone-muted"
                      >
                        <summary className="tabular-mono flex cursor-pointer items-center gap-1 text-[10px] font-semibold uppercase tracking-[0.06em] text-bone">
                          <ChevronDown className="h-3.5 w-3.5 text-molten" /> {t('toolTraceTitle')} ({m.agent_steps?.length || 0} · {m.tool_trace?.length || 0})
                        </summary>

                        {m.agent_steps && m.agent_steps.length > 0 && (
                          <div className="mt-2 space-y-1.5" data-testid="agent-steps-list">
                            <div className="tabular-mono text-[9px] font-semibold uppercase tracking-[0.08em] text-bone-dim">
                              Agent pipeline
                            </div>
                            <ol className="space-y-1 border-l border-emeraldv/40 pl-3">
                              {m.agent_steps.map((step, i) => (
                                <li key={i} className="tabular-mono text-[10px]">
                                  <span
                                    className={`inline-block rounded px-1.5 py-0.5 text-[9px] font-bold uppercase ${
                                      step.status === 'blocked'
                                        ? 'bg-crimsonv-soft text-crimsonv'
                                        : step.agent === 'Safety Gate'
                                          ? 'bg-emeraldv-soft text-emeraldv'
                                          : 'bg-surface text-molten'
                                    }`}
                                  >
                                    {step.agent}
                                  </span>{' '}
                                  <span className="text-bone-dim">{step.duration_ms}ms</span> —{' '}
                                  <span className="text-bone-muted">{step.summary}</span>
                                </li>
                              ))}
                            </ol>
                          </div>
                        )}

                        {m.tool_trace && m.tool_trace.length > 0 && (
                          <div className="mt-2.5 space-y-1.5" data-testid="tool-calls-list">
                            <div className="tabular-mono text-[9px] font-semibold uppercase tracking-[0.08em] text-bone-dim">
                              MCP tool calls
                            </div>
                            <ol className="space-y-1 border-l border-steel pl-3">
                              {m.tool_trace.map((t, i) => (
                                <li key={i} className="tabular-mono text-[10px]">
                                  <span className={t.ok ? 'font-semibold text-emeraldv' : 'font-semibold text-crimsonv'}>
                                    [{i + 1}] {t.ok ? '✓' : '✗'} {t.tool}
                                  </span>
                                  {t.agent ? <span className="text-bone-dim"> ({t.agent})</span> : null} —{' '}
                                  <span className="text-bone-muted">{t.summary}</span>
                                </li>
                              ))}
                            </ol>
                          </div>
                        )}
                      </details>
                    )}

                    {m.preview && activePreview?.confirmation_id === m.preview.confirmation_id && (
                      <div className="receipt-rule mt-3 pt-3">
                        {snapshotDiff && !snapshotDiff.inSync && (
                          <div className="mb-2 text-[10px] font-medium text-hazard">
                            Cart changed after this preview — click Preview Order again before placing.
                          </div>
                        )}
                        {m.preview.high_value_required && (
                          <label className="mb-2.5 flex cursor-pointer items-start gap-2 rounded-lg border border-molten/70 bg-molten-soft p-2.5 text-[11px] text-bone">
                            <input
                              type="checkbox"
                              checked={highValueAck}
                              onChange={(e) => setHighValueAck(e.target.checked)}
                              className="mt-0.5 accent-molten"
                            />
                            <span>
                              <strong>High-Value Hold Gate:</strong> I confirm this order total (
                              <span className="tabular-mono font-bold text-molten">₹{m.preview.total_amount}</span>) exceeds ₹2,000.
                            </span>
                          </label>
                        )}
                        <div className="flex flex-wrap gap-2">
                          <button
                            disabled={
                              (m.preview.high_value_required && !highValueAck) ||
                              Boolean(snapshotDiff && !snapshotDiff.inSync)
                            }
                            onClick={() => handleConfirmOrder(m.preview!)}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-emeraldv px-4 py-2 text-xs font-bold text-canvas hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            <Check className="h-3.5 w-3.5" />
                            {m.preview.high_value_required
                              ? 'Confirm (>₹2,000 extra check)'
                              : `Yes, place order (₹${m.preview.total_amount})`}
                          </button>
                          <button
                            onClick={() => sendMessage('no, cancel that')}
                            className="rounded-lg border border-steel bg-canvas px-3 py-2 text-xs font-medium text-bone-muted hover:border-bone-dim hover:text-bone"
                          >
                            Not now
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                </motion.div>
              )
            })
          )}

          {sending && (
            <div className="rounded-xl border border-molten/45 bg-surface p-3.5 text-xs">
              <div className="tabular-mono text-[10px] font-bold uppercase tracking-[0.1em] text-molten">
                SSE Pipeline Active...
              </div>
              <ul className="mt-1.5 space-y-1 text-bone-muted">
                {streamingEvents.map((ev, i) => (
                  <li key={i} className="tabular-mono text-[11px]">
                    • <span className="font-semibold text-emeraldv">{ev.stage}</span>: {ev.detail}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {error && (
            <div className="rounded-lg border border-crimsonv/60 bg-crimsonv-soft p-3 text-xs font-medium text-crimsonv">
              {error}
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            sendMessage()
          }}
          className="border-t border-steel bg-surface p-3"
        >
          {voice.voiceStatus !== 'idle' && voice.voiceMessage && (
            <div
              role={voice.voiceStatus === 'listening' ? 'status' : 'alert'}
              data-testid="voice-status-banner"
              data-voice-status={voice.voiceStatus}
              className={`mb-2 flex items-center justify-between gap-2 rounded-lg border px-3 py-1.5 text-[11px] font-medium ${
                voice.voiceStatus === 'listening'
                  ? 'border-emeraldv/60 bg-emeraldv-soft text-emeraldv'
                  : voice.voiceStatus === 'denied'
                    ? 'border-hazard/70 bg-hazard-soft text-hazard'
                    : 'border-crimsonv/60 bg-crimsonv-soft text-crimsonv'
              }`}
            >
              <span className="flex items-center gap-1.5">
                {voice.voiceStatus === 'listening' && (
                  <span className="h-2 w-2 rounded-full bg-emeraldv pulse-open" aria-hidden="true" />
                )}
                {voice.voiceMessage}
              </span>
              {(voice.voiceStatus === 'error' || voice.voiceStatus === 'denied') && (
                <button
                  type="button"
                  onClick={voice.clearVoiceError}
                  className="shrink-0 text-[10px] underline"
                >
                  Dismiss
                </button>
              )}
            </div>
          )}

          <div className="flex items-center gap-2 rounded-xl border border-steel bg-canvas px-3 py-1 focus-within:border-molten">
            <input
              value={input}
              maxLength={MAX_CHAT_LENGTH}
              onChange={(e) => {
                setInput(e.target.value)
                if (error && e.target.value.length <= MAX_CHAT_LENGTH) setError('')
              }}
              placeholder={t('chatPlaceholder')}
              aria-label="Message Genie"
              className="flex-1 bg-transparent py-2 text-sm text-bone outline-none placeholder:text-bone-dim"
            />
            {input.length >= 1600 && (
              <span
                className={`tabular-mono text-[10px] ${
                  input.length >= MAX_CHAT_LENGTH ? 'text-crimsonv' : 'text-bone-dim'
                }`}
              >
                {input.length}/{MAX_CHAT_LENGTH}
              </span>
            )}
            {voice.sttSupported && (
              <button
                type="button"
                data-testid="voice-mic-btn"
                disabled={sending}
                onClick={() => voice.toggleListening(input)}
                aria-label={voice.listening ? 'Stop voice input' : `Start voice input (${voice.speechLang})`}
                aria-pressed={voice.listening}
                title={voice.listening ? 'Stop listening' : `Speak in ${voice.speechLang}`}
                className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border transition disabled:opacity-45 ${
                  voice.listening
                    ? 'border-emeraldv bg-emeraldv text-canvas'
                    : 'border-steel bg-surface text-bone hover:border-molten hover:text-molten'
                }`}
              >
                {voice.listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
            )}
            {voice.ttsSupported && (
              <button
                type="button"
                data-testid="voice-mute-btn"
                onClick={voice.toggleMute}
                aria-label={voice.muted ? 'Unmute Genie voice replies' : 'Mute Genie voice replies'}
                aria-pressed={voice.muted}
                title={voice.muted ? 'Voice replies muted (click to unmute)' : 'Voice replies on (click to mute)'}
                className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border transition ${
                  voice.muted
                    ? 'border-steel bg-surface text-bone-muted hover:border-bone-dim hover:text-bone'
                    : 'border-molten bg-molten-soft text-molten'
                }`}
              >
                {voice.muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
              </button>
            )}
            <button
              disabled={sending || !input.trim()}
              aria-label="Send message"
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-molten text-canvas hover:bg-molten-dark disabled:opacity-45"
            >
              <Send className="h-4 w-4" />
            </button>
          </div>
        </form>
      </section>

      {/* Right Rail: Live Receipt Cart + Hash Diff + SafeBasketProof */}
      <aside className="border-t border-steel bg-surface p-4 lg:col-span-3 lg:border-l lg:border-t-0">
        <div className="mb-3 flex items-center justify-between border-b border-steel pb-2">
          <div className="flex items-center gap-1.5 font-display text-lg font-bold text-bone">
            <Receipt className="h-4 w-4 text-molten" /> {t('liveCart')}
          </div>
          {cart && cart.items.length > 0 && (
            <button
              onClick={async () => onCartUpdated(await api.clearCart())}
              className="tabular-mono inline-flex items-center gap-1 text-[10px] uppercase text-bone-dim hover:text-crimsonv"
            >
              <Trash2 className="h-3 w-3" /> {t('clearCart')}
            </button>
          )}
        </div>

        {!cart || cart.items.length === 0 ? (
          <div className="rounded-xl border border-dashed border-steel bg-canvas/70 p-5 text-center text-xs text-bone-dim">
            {t('emptyCart')}
          </div>
        ) : (
          <div className="space-y-3.5">
            <div className="flex items-center justify-between text-xs">
              <div>
                <div className="font-semibold text-bone">{cart.restaurant_name}</div>
                <div className="tabular-mono text-[10px] text-bone-dim">
                  Basket v{cart.version}
                </div>
              </div>
              <span
                className={`industrial-stamp rounded px-1.5 py-0.5 text-[9px] font-bold ${
                  cart.is_orderable_now
                    ? 'border border-emeraldv/60 bg-emeraldv-soft text-emeraldv'
                    : 'border border-crimsonv/60 bg-crimsonv-soft text-crimsonv'
                }`}
              >
                {cart.is_orderable_now ? 'OPEN' : 'CLOSED'}
              </span>
            </div>

            <div className="divide-y divide-dashed divide-steel border-y border-dashed border-steel">
              {cart.items.map((item) => (
                <div key={item.id} className="flex items-start justify-between gap-2 py-2.5 text-xs">
                  <div className="flex min-w-0 gap-2">
                    <img
                      src={getDishImage(item.name)}
                      alt={item.name}
                      loading="lazy"
                      decoding="async"
                      onError={(e) => {
                        e.currentTarget.src = buildFoodSvgFallback(item.name)
                      }}
                      className="h-10 w-10 shrink-0 rounded border border-steel object-cover"
                    />
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1">
                        <span className="truncate font-semibold text-bone">{item.name}</span>
                        {!item.allergens_known && (
                          <span className="hazard-hatch industrial-stamp rounded px-1 py-0.5 text-[8px] font-bold text-hazard">
                            UNKNOWN
                          </span>
                        )}
                      </div>
                      <div className="tabular-mono mt-0.5 text-[10px] text-bone-muted">
                        ₹{item.unit_price}×{item.quantity} = <span className="text-bone">₹{item.line_total}</span>
                      </div>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    <button
                      onClick={() => handleQty(item.dish_id, item.quantity - 1)}
                      className="rounded border border-steel bg-canvas p-1 text-bone hover:border-molten"
                    >
                      <Minus className="h-3 w-3" />
                    </button>
                    <span className="tabular-mono w-4 text-center text-[11px] font-semibold text-bone">{item.quantity}</span>
                    <button
                      onClick={() => handleQty(item.dish_id, item.quantity + 1)}
                      className="rounded border border-steel bg-canvas p-1 text-bone hover:border-molten"
                    >
                      <Plus className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div className="space-y-1 text-xs">
              <div className="flex justify-between text-bone-muted">
                <span>{t('subtotal')}</span>
                <span className="tabular-mono text-bone">₹{cart.subtotal}</span>
              </div>
              <div className="flex justify-between text-bone-muted">
                <span>{t('deliveryFee')}</span>
                <span className="tabular-mono text-bone">₹{cart.delivery_fee}</span>
              </div>
              <div className="receipt-rule flex justify-between pt-2 text-sm font-bold text-bone">
                <span>{t('total')}</span>
                <span className="tabular-mono text-emeraldv">₹{cart.total_amount}</span>
              </div>
              <div className="tabular-mono flex items-center gap-1 text-[10px] text-bone-dim">
                <Clock className="h-3 w-3" /> ETA ~{cart.eta_minutes} min ({cart.distance_km} km)
              </div>
            </div>

            {/* Preview Hash vs Current Cart Hash Diff */}
            {activePreview && snapshotDiff && (
              <div
                className={`rounded-xl border p-2.5 text-[10px] ${
                  snapshotDiff.inSync
                    ? 'border-emeraldv/50 bg-emeraldv-soft'
                    : 'border-hazard/70 bg-hazard-soft'
                }`}
              >
                <div className="mb-1 flex items-center justify-between">
                  <span className="tabular-mono flex items-center gap-1 font-semibold uppercase tracking-[0.06em] text-bone">
                    <Lock className="h-3 w-3" /> Hash Diff
                  </span>
                  <span className={`industrial-stamp rounded px-1.5 py-0.5 text-[8px] font-bold ${snapshotDiff.inSync ? 'bg-emeraldv text-canvas' : 'bg-hazard text-canvas'}`}>
                    {snapshotDiff.inSync ? 'LOCKED' : 'STALE'}
                  </span>
                </div>
                <div className="tabular-mono grid grid-cols-2 gap-1 text-bone-muted">
                  <div>
                    <div className="text-[9px] uppercase text-bone-dim">Preview Hash</div>
                    <div className="font-bold text-bone">#{snapshotDiff.previewHash}</div>
                  </div>
                  <div>
                    <div className="text-[9px] uppercase text-bone-dim">Current Cart Hash</div>
                    <div className={`font-bold ${snapshotDiff.inSync ? 'text-emeraldv' : 'text-hazard'}`}>
                      #{snapshotDiff.liveHash}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {cart.high_value_required && (
              <div className="flex items-start gap-1.5 rounded-lg border border-molten/70 bg-molten-soft p-2.5 text-[10px] text-bone">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-molten" />
                <span>
                  <strong>Hold Gate:</strong> Total &gt; ₹2,000 requires checkbox confirmation before placing.
                </span>
              </div>
            )}

            <SafeBasketProof
              checks={cart.safety_checks}
              allPassed={cart.all_checks_passed}
              highValueRequired={cart.high_value_required}
            />

            {cartNotice && (
              <div
                role="status"
                className="rounded-lg border border-emeraldv/50 bg-emeraldv-soft p-2 text-[10px] text-emeraldv"
              >
                {cartNotice}
              </div>
            )}
            {cartError && (
              <div
                role="alert"
                className="rounded-lg border border-crimsonv/60 bg-crimsonv-soft p-2 text-[10px] text-crimsonv"
              >
                {cartError}
              </div>
            )}

            <button
              type="button"
              data-testid="cart-preview-order-btn"
              disabled={!cart.all_checks_passed || previewLoading || sending || placingOrder}
              onClick={handlePreviewFromCart}
              className="w-full rounded-lg border border-molten bg-molten px-3 py-2 text-[11px] font-bold uppercase tracking-[0.06em] text-canvas transition hover:bg-molten-dark disabled:cursor-not-allowed disabled:opacity-45"
            >
              {previewLoading ? 'Validating Basket...' : 'Preview Order'}
            </button>

            {activePreview && (
              <div
                data-testid="cart-confirm-panel"
                className="space-y-2 rounded-xl border border-emeraldv/50 bg-canvas p-2.5 text-[11px]"
              >
                <div className="font-semibold text-bone">
                  Confirm order • ₹{activePreview.total_amount}
                </div>
                {snapshotDiff && !snapshotDiff.inSync && (
                  <div className="text-[10px] text-hazard">
                    Cart changed after preview — click Preview Order again before placing.
                  </div>
                )}
                {activePreview.high_value_required && (
                  <label className="flex cursor-pointer items-start gap-2 rounded border border-molten/60 bg-molten-soft p-2 text-[10px] text-bone">
                    <input
                      type="checkbox"
                      checked={highValueAck}
                      onChange={(e) => setHighValueAck(e.target.checked)}
                      className="mt-0.5 accent-molten"
                    />
                    <span>
                      I confirm this order exceeds ₹2,000 (₹{activePreview.total_amount}).
                    </span>
                  </label>
                )}
                <div className="flex gap-2">
                  <button
                    type="button"
                    data-testid="cart-place-order-btn"
                    disabled={
                      placingOrder ||
                      (activePreview.high_value_required && !highValueAck) ||
                      Boolean(snapshotDiff && !snapshotDiff.inSync)
                    }
                    onClick={handlePlaceFromCart}
                    className="flex-1 rounded-lg bg-emeraldv px-3 py-2 text-[11px] font-bold text-canvas hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    {placingOrder ? 'Placing...' : `Confirm & Place (₹${activePreview.total_amount})`}
                  </button>
                  <button
                    type="button"
                    disabled={placingOrder}
                    onClick={() => {
                      setActivePreview(null)
                      setHighValueAck(false)
                      setCartNotice('')
                    }}
                    className="rounded-lg border border-steel px-2.5 py-2 text-[10px] text-bone-muted hover:text-bone"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </aside>
    </div>
  )
}
