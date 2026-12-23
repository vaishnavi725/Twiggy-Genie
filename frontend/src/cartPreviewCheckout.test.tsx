import '@testing-library/jest-dom/vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { GenieChatPage } from './components/GenieChatPage'
import { I18nProvider } from './i18n'
import { api } from './lib/api'
import type { CartSummary, OrderPreview, Profile } from './types'

const profile: Profile = {
  user_id: 'u1',
  email: 'a@example.com',
  full_name: 'Aarav',
  city: 'Bengaluru',
  diet: 'veg',
  allergens: ['peanut'],
  default_budget: 5000,
  is_eval: false,
}

function makeCart(total: number, highValue: boolean): CartSummary {
  return {
    cart_id: 'c1',
    version: 1,
    restaurant_id: 'R001',
    restaurant_name: 'Chaat Hub 1',
    is_orderable_now: true,
    open_status_reason: 'Open',
    items: [
      {
        id: 'ci1',
        dish_id: 'D0003',
        name: 'Rava Upma',
        veg_type: 'veg',
        jain_friendly: false,
        spice_level: 1,
        allergens_known: true,
        allergens: ['gluten'],
        unit_price: total - 29,
        quantity: 1,
        line_total: total - 29,
        prep_minutes: 15,
        diet_ok: true,
        allergen_ok: true,
        safety_reason: 'OK',
      },
    ],
    item_count: 1,
    subtotal: total - 29,
    delivery_fee: 29,
    total_amount: total,
    distance_km: 2,
    eta_minutes: 20,
    eta_source: 'city_centroid',
    all_checks_passed: true,
    high_value_required: highValue,
    safety_checks: [{ name: 'diet', passed: true, detail: 'OK' }],
  }
}

function makePreview(total: number, highValue: boolean): OrderPreview {
  return {
    confirmation_id: 'cfm-123',
    expires_at: new Date(Date.now() + 300_000).toISOString(),
    cart_version: 1,
    restaurant_id: 'R001',
    restaurant_name: 'Chaat Hub 1',
    items: [
      {
        id: 'ci1',
        dish_id: 'D0003',
        name: 'Rava Upma',
        veg_type: 'veg',
        jain_friendly: false,
        spice_level: 1,
        allergens_known: true,
        allergens: ['gluten'],
        unit_price: total - 29,
        quantity: 1,
        line_total: total - 29,
        prep_minutes: 15,
        diet_ok: true,
        allergen_ok: true,
        safety_reason: 'OK',
      },
    ],
    subtotal: total - 29,
    delivery_fee: 29,
    total_amount: total,
    eta_minutes: 20,
    distance_km: 2,
    eta_source: 'city_centroid',
    delivery_address_text: 'Bengaluru',
    high_value_required: highValue,
    high_value_message: highValue ? 'Order exceeds ₹2,000' : null,
    all_checks_passed: true,
    safety_checks: [{ name: 'diet', passed: true, detail: 'OK' }],
  }
}

describe('BP-07 Live Cart Preview Order button', () => {
  it('only previews on Preview Order click and requires explicit confirmation + >₹2,000 gate', async () => {
    vi.spyOn(api, 'listConversations').mockResolvedValue([])
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({ items: [], total: 0, page: 1, page_size: 6, has_more: false })
    const previewSpy = vi.spyOn(api, 'previewOrder').mockResolvedValue(makePreview(2430, true))
    const placeSpy = vi.spyOn(api, 'placeOrder').mockResolvedValue({} as never)
    vi.spyOn(api, 'getCart').mockResolvedValue(makeCart(2430, true))

    render(
      <I18nProvider>
        <GenieChatPage
          profile={profile}
          cart={makeCart(2430, true)}
          onCartUpdated={() => {}}
          onNavigate={() => {}}
        />
      </I18nProvider>,
    )

    fireEvent.click(screen.getByTestId('cart-preview-order-btn'))

    await waitFor(() => {
      expect(previewSpy).toHaveBeenCalledTimes(1)
      expect(placeSpy).not.toHaveBeenCalled()
      expect(screen.getByTestId('cart-confirm-panel')).toBeInTheDocument()
    })

    // High-value >₹2,000 blocks Confirm & Place until checkbox is checked
    const placeBtn = screen.getByTestId('cart-place-order-btn')
    expect(placeBtn).toBeDisabled()

    fireEvent.click(screen.getByRole('checkbox'))
    expect(placeBtn).not.toBeDisabled()

    fireEvent.click(placeBtn)
    await waitFor(() => {
      expect(placeSpy).toHaveBeenCalledWith('cfm-123', true)
    })

    vi.restoreAllMocks()
  })
})
