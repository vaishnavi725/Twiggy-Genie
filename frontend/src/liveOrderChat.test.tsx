import '@testing-library/jest-dom/vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { GenieChatPage } from './components/GenieChatPage'
import { I18nProvider } from './i18n'
import { api } from './lib/api'
import type { Profile } from './types'

const profile: Profile = {
  user_id: 'u1',
  email: 'a@example.com',
  full_name: 'Aarav',
  city: 'Bengaluru',
  diet: 'veg',
  allergens: ['peanut'],
  default_budget: 500,
  is_eval: false,
}

describe('Step 7 live order updates in chat', () => {
  it('renders live active order status banner from real backend orders', async () => {
    vi.spyOn(api, 'listConversations').mockResolvedValue([])
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({ items: [], total: 0, page: 1, page_size: 6, has_more: false })
    vi.spyOn(api, 'listOrders').mockResolvedValue([
      {
        id: 'ord-1',
        user_id: 'u1',
        restaurant_id: 'R001',
        restaurant_name: 'Chaat Hub 1',
        status: 'PREPARING',
        subtotal: 343,
        delivery_fee: 29,
        total_amount: 372,
        eta_minutes: 24,
        delivery_address_text: 'Bengaluru',
        items: [],
        status_history: [],
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ])

    render(
      <I18nProvider>
        <GenieChatPage profile={profile} cart={null} onCartUpdated={() => {}} onNavigate={() => {}} />
      </I18nProvider>,
    )

    await waitFor(() => {
      const banner = screen.getByTestId('chat-live-order-banner')
      expect(banner).toBeInTheDocument()
      expect(banner).toHaveTextContent('Chaat Hub 1')
      expect(banner).toHaveTextContent('PREPARING')
      expect(banner).toHaveTextContent('ETA ~24m')
    })

    vi.restoreAllMocks()
  })
})
