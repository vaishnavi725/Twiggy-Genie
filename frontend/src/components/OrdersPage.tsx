import { useEffect, useState } from 'react'
import { RefreshCw, XCircle } from 'lucide-react'
import { api } from '../lib/api'
import { useI18n } from '../i18n'
import { CookingTracker } from './CookingTracker'
import type { OrderRecord } from '../types'

export function OrdersPage() {
  const { t } = useI18n()
  const [orders, setOrders] = useState<OrderRecord[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      setOrders(await api.listOrders())
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load orders')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    const timer = setInterval(load, 8000)
    return () => clearInterval(timer)
  }, [])

  const handleCancel = async (orderId: string) => {
    try {
      await api.cancelOrder(orderId)
      await load()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not cancel order')
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-5 px-4 pb-24 pt-5 sm:px-6 md:pt-7">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-steel pb-3">
        <div>
          <div className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-molten">
            Live Order Status
          </div>
          <h1 className="font-display text-3xl font-bold text-bone">{t('ordersTitle')}</h1>
          <p className="text-xs text-bone-muted">{t('ordersSubtitle')}</p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-xl border border-steel bg-surface px-3.5 py-2 text-xs font-semibold text-bone shadow-sm hover:border-molten hover:text-molten"
        >
          <RefreshCw className="h-3.5 w-3.5" /> {t('refresh')}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-crimsonv/40 bg-crimsonv-soft p-3 text-xs font-medium text-crimsonv">
          {error}
        </div>
      )}

      {loading && orders.length === 0 ? (
        <div className="space-y-3" aria-busy="true">
          <span className="sr-only">{t('loadingOrders')}</span>
          {[0, 1].map((i) => (
            <div
              key={i}
              className="h-52 animate-pulse rounded-2xl border border-steel bg-surface"
            />
          ))}
        </div>
      ) : orders.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-steel bg-surface p-10 text-center text-sm text-bone-muted">
          {t('noOrders')}
        </div>
      ) : (
        orders.map((o) => {
          const cancellable = o.status === 'PLACED' || o.status === 'ACCEPTED'
          return (
            <article
              key={o.id}
              className="space-y-4 rounded-3xl border border-steel bg-surface p-5 shadow-panel"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="font-display text-xl font-bold text-bone">{o.restaurant_name}</div>
                  <div className="tabular-mono text-[10px] text-bone-dim">#{o.id.slice(0, 8).toUpperCase()}</div>
                </div>
                {cancellable && (
                  <button
                    onClick={() => handleCancel(o.id)}
                    className="inline-flex items-center gap-1 rounded-xl border border-crimsonv/40 bg-crimsonv-soft px-3 py-1.5 text-xs font-semibold text-crimsonv hover:bg-crimsonv hover:text-white"
                  >
                    <XCircle className="h-3.5 w-3.5" /> {t('cancel')}
                  </button>
                )}
              </div>

              <CookingTracker
                status={o.status}
                etaMinutes={o.eta_minutes}
                restaurantName={o.restaurant_name}
              />

              <div className="space-y-1.5 text-xs text-bone-muted">
                {o.items.map((it) => (
                  <div key={it.dish_id} className="flex justify-between">
                    <span>
                      <span className="tabular-mono font-semibold text-bone">{it.quantity}×</span>{' '}
                      {it.name}
                    </span>
                    <span className="tabular-mono font-semibold text-bone">₹{it.line_total}</span>
                  </div>
                ))}
                <div className="receipt-rule flex justify-between pt-2.5 text-sm font-bold text-bone">
                  <span>
                    Total (incl. <span className="tabular-mono">₹{o.delivery_fee}</span> delivery)
                  </span>
                  <span className="tabular-mono text-emeraldv">₹{o.total_amount}</span>
                </div>
              </div>
            </article>
          )
        })
      )}
    </div>
  )
}
