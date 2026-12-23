import { AlertTriangle, CheckCircle2, ShieldCheck, XCircle } from 'lucide-react'
import type { SafeBasketCheck } from '../types'

interface Props {
  checks: SafeBasketCheck[]
  allPassed: boolean
  highValueRequired?: boolean
}

export function SafeBasketProof({ checks, allPassed, highValueRequired }: Props) {
  return (
    <div
      data-testid="safe-basket-proof"
      className={`rounded-xl border p-3 transition-colors ${
        allPassed
          ? 'border-emeraldv/50 bg-emeraldv-soft shadow-emeraldglow'
          : 'border-hazard/50 bg-hazard-soft'
      }`}
    >
      <div className="mb-2 flex items-center justify-between border-b border-steel pb-1.5">
        <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em]">
          <ShieldCheck className={`h-3.5 w-3.5 ${allPassed ? 'text-emeraldv' : 'text-hazard'}`} />
          <span className={allPassed ? 'text-emeraldv' : 'text-hazard'}>Safe Basket Proof</span>
        </div>
        <span
          className={`industrial-stamp rounded px-2 py-0.5 text-[10px] font-bold ${
            allPassed
              ? 'bg-emeraldv text-canvas'
              : 'bg-hazard text-canvas'
          }`}
        >
          {allPassed ? 'VERIFIED' : 'PENDING CHECK'}
        </span>
      </div>

      <ul className="space-y-1.5 text-[11px] leading-snug">
        {checks.map((c) => (
          <li key={c.name} className="flex items-start gap-1.5">
            {c.passed ? (
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emeraldv" />
            ) : (
              <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-crimsonv" />
            )}
            <div>
              <span className="tabular-mono text-[10px] font-semibold uppercase text-bone">{c.name}:</span>{' '}
              <span className="text-bone-muted">{c.detail}</span>
            </div>
          </li>
        ))}
      </ul>

      {highValueRequired && (
        <div className="mt-2.5 flex items-start gap-2 rounded-lg border border-molten/60 bg-molten-soft p-2 text-[11px] text-bone">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-molten" />
          <span>Order exceeds ₹2,000 — an extra explicit confirmation is required before placing.</span>
        </div>
      )}
    </div>
  )
}
