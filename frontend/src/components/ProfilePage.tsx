import { useEffect, useState } from 'react'
import { MapPin, Save, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { useI18n } from '../i18n'
import type { Address, Profile } from '../types'

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']
const ALLERGENS = ['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut']

interface Props {
  profile: Profile
  onUpdated: (p: Profile) => void
}

export function ProfilePage({ profile, onUpdated }: Props) {
  const { t } = useI18n()
  const [diet, setDiet] = useState(profile.diet)
  const [city, setCity] = useState(profile.city)
  const [budget, setBudget] = useState(profile.default_budget)
  const [allergens, setAllergens] = useState<string[]>(profile.allergens)
  const [addresses, setAddresses] = useState<Address[]>([])
  const [line1, setLine1] = useState('')
  const [label, setLabel] = useState('Home')
  const [status, setStatus] = useState('')

  const loadAddresses = async () => setAddresses(await api.listAddresses())
  useEffect(() => {
    loadAddresses()
  }, [])

  const toggleAllergen = (a: string) =>
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]))

  const saveProfile = async () => {
    const updated = await api.updateMe({ diet, city, default_budget: budget, allergens })
    onUpdated(updated)
    setStatus(t('profileSaved'))
    setTimeout(() => setStatus(''), 2500)
  }

  const addAddr = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!line1.trim()) return
    await api.addAddress({ label, line1, city, is_default: true })
    setLine1('')
    await loadAddresses()
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5 p-4 pb-24 md:p-6 md:pb-24">
      <div className="border-b border-steel pb-3">
        <div className="tabular-mono text-[10px] uppercase tracking-[0.12em] text-bone-dim">
          {t('profileEyebrow')}
        </div>
        <h1 className="font-display text-3xl font-bold text-bone">{t('profileTitle')}</h1>
      </div>

      {status && (
        <div className="rounded-lg border border-emeraldv bg-emeraldv-soft px-4 py-2 text-xs font-semibold text-emeraldv">
          {status}
        </div>
      )}

      <div className="space-y-4 rounded-2xl border border-steel bg-surface p-5 shadow-panel">
        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-bone-dim">
              {t('dietLabel')}
            </label>
            <select
              value={diet}
              onChange={(e) => setDiet(e.target.value as Profile['diet'])}
              className="mt-1 w-full rounded-lg border border-steel bg-canvas px-3 py-2 text-sm text-bone"
            >
              <option value="veg">Veg</option>
              <option value="jain">Jain</option>
              <option value="eggetarian">Eggetarian</option>
              <option value="nonveg">Non-veg</option>
            </select>
          </div>
          <div>
            <label className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-bone-dim">
              {t('cityLabel')}
            </label>
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="mt-1 w-full rounded-lg border border-steel bg-canvas px-3 py-2 text-sm text-bone"
            >
              {CITIES.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-bone-dim">
              {t('defaultBudgetLabel')}
            </label>
            <input
              type="number"
              min={50}
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
              className="tabular-mono mt-1 w-full rounded-lg border border-steel bg-canvas px-3 py-2 text-sm text-bone"
            />
          </div>
        </div>

        <div>
          <label className="tabular-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-bone-dim">
            {t('declaredAllergensLabel')}
          </label>
          <div className="mt-2 flex flex-wrap gap-2">
            {ALLERGENS.map((a) => (
              <button
                key={a}
                type="button"
                onClick={() => toggleAllergen(a)}
                className={`industrial-stamp rounded-md border px-3 py-1 text-[10px] font-semibold ${
                  allergens.includes(a)
                    ? 'border-molten bg-molten text-canvas'
                    : 'border-steel bg-canvas text-bone-muted hover:border-bone-dim'
                }`}
              >
                {a.replace('_', ' ')}
              </button>
            ))}
          </div>
        </div>

        <button
          onClick={saveProfile}
          className="inline-flex items-center gap-2 rounded-lg bg-molten px-5 py-2.5 text-xs font-bold uppercase tracking-[0.08em] text-canvas hover:bg-molten-dark"
        >
          <Save className="h-3.5 w-3.5" /> {t('saveSafetyRules')}
        </button>
      </div>

      <div className="space-y-3 rounded-2xl border border-steel bg-surface p-5 shadow-panel">
        <h2 className="flex items-center gap-2 font-display text-xl font-bold text-bone">
          <MapPin className="h-4 w-4 text-molten" /> {t('deliveryAddressesTitle')}
        </h2>
        <form onSubmit={addAddr} className="flex flex-wrap gap-2">
          <input
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder={t('addressLabelPlaceholder')}
            className="w-28 rounded-lg border border-steel bg-canvas px-3 py-2 text-xs text-bone"
          />
          <input
            value={line1}
            onChange={(e) => setLine1(e.target.value)}
            placeholder={t('streetAddressPlaceholder')}
            className="flex-1 rounded-lg border border-steel bg-canvas px-3 py-2 text-xs text-bone"
          />
          <button className="rounded-lg bg-molten px-4 py-2 text-[11px] font-bold uppercase tracking-[0.08em] text-canvas hover:bg-molten-dark">
            {t('add')}
          </button>
        </form>
        {addresses.length === 0 ? (
          <p className="text-xs text-bone-muted">
            {t('noSavedAddress', { city })}
          </p>
        ) : (
          <div className="divide-y divide-dashed divide-steel">
            {addresses.map((a) => (
              <div key={a.id} className="flex items-center justify-between py-2.5 text-xs">
                <span className="text-bone-muted">
                  <strong className="text-bone">{a.label}:</strong> {a.line1}, {a.city}{' '}
                  {a.is_default ? <span className="tabular-mono text-[10px] text-emeraldv">{t('defaultBadge')}</span> : null}
                </span>
                <button
                  onClick={async () => {
                    await api.deleteAddress(a.id)
                    loadAddresses()
                  }}
                  className="text-crimsonv hover:opacity-80"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
