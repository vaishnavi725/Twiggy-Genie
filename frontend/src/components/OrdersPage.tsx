import { useEffect, useState } from 'react'
import { CheckCircle2, RefreshCw, XCircle } from 'lucide-react'
import { api } from '../lib/api'
import type { OrderRecord } from '../types'

const STEPS = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']

export function OrdersPage() {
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
    <div className="mx-auto max-w-4xl space-y-4 p-4 md:p-6">
      <div className="flex items-end justify-between border-b border-steel pb-3">
        <div>
          <div className="tabular-mono text-[10px] uppercase tracking-[0.12em] text-bone-dim">
            Dispatch Telemetry
          </div>
          <h1 className="font-display text-3xl font-bold text-bone">Orders & Live Tracking</h1>
          <p className="text-xs text-bone-muted">
            Cancellation permitted only in <span className="tabular-mono text-bone">PLACED</span> or <span className="tabular-mono text-bone">ACCEPTED</span> state.
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-lg border border-steel bg-surface px-3 py-2 text-[11px] font-semibold uppercase tracking-[0.06em] text-bone hover:border-molten"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-crimsonv/60 bg-crimsonv-soft p-3 text-xs font-medium text-crimsonv">
          {error}
        </div>
      )}

      {loading && orders.length === 0 ? (
        <div className="rounded-xl border border-steel bg-surface p-6 text-xs text-bone-dim">Loading orders...</div>
      ) : orders.length === 0 ? (
        <div className="rounded-xl border border-steel bg-surface p-6 text-xs text-bone-dim">
          No orders yet. Ask Genie to prepare your first Safe Basket!
        </div>
      ) : (
        orders.map((o) => {
          const stepIdx = STEPS.indexOf(o.status)
          const cancellable = o.status === 'PLACED' || o.status === 'ACCEPTED'
          return (
            <div key={o.id} className="rounded-2xl border border-steel bg-surface p-5 shadow-panel">
              <div className="flex flex-wrap items-start justify-between gap-2 border-b border-steel pb-3">
                <div>
                  <div className="font-display text-xl font-bold text-bone">{o.restaurant_name}</div>
                  <div className="tabular-mono text-[10px] text-bone-dim">{o.id}</div>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`industrial-stamp rounded px-2.5 py-1 text-[10px] font-bold ${
                      o.status === 'CANCELLED'
                        ? 'border border-crimsonv/60 bg-crimsonv-soft text-crimsonv'
                        : 'border border-emeraldv/60 bg-emeraldv-soft text-emeraldv'
                    }`}
                  >
                    {o.status}
                  </span>
                  {cancellable && (
                    <button
                      onClick={() => handleCancel(o.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-crimsonv/60 px-2.5 py-1 text-[11px] font-semibold text-crimsonv hover:bg-crimsonv-soft"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Cancel
                    </button>
                  )}
                </div>
              </div>

              {o.status !== 'CANCELLED' && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {STEPS.map((s, i) => (
                    <div
                      key={s}
                      className={`tabular-mono flex items-center gap-1 rounded border px-2 py-0.5 text-[10px] font-semibold ${
                        i <= stepIdx
                          ? 'border-emeraldv/60 bg-emeraldv-soft text-emeraldv'
                          : 'border-steel bg-canvas text-bone-dim'
                      }`}
                    >
                      {i <= stepIdx && <CheckCircle2 className="h-3 w-3" />} {s.replace(/_/g, ' ')}
                    </div>
                  ))}
                </div>
              )}

              <div className="mt-4 space-y-1 text-xs text-bone-muted">
                {o.items.map((it) => (
                  <div key={it.dish_id} className="flex justify-between">
                    <span>
                      <span className="tabular-mono text-bone">{it.quantity}×</span> {it.name}{' '}
                      <span className="tabular-mono text-[10px] text-bone-dim">({it.dish_id})</span>
                    </span>
                    <span className="tabular-mono text-bone">₹{it.line_total}</span>
                  </div>
                ))}
                <div className="receipt-rule flex justify-between pt-2 font-semibold text-bone">
                  <span>
                    Total (incl. <span className="tabular-mono">₹{o.delivery_fee}</span> delivery) • ETA ~
                    <span className="tabular-mono">{o.eta_minutes}m</span>
                  </span>
                  <span className="tabular-mono text-emeraldv">₹{o.total_amount}</span>
                </div>
              </div>
            </div>
          )
        })
      )}
    </div>
  )
}
