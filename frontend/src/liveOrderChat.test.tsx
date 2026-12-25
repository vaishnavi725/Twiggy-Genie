import '@testing-library/jest-dom/vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { GenieChatPage } from './components/GenieChatPage'
import { I18nProvider } from './i18n'
import { api } from './lib/api'
import type { OrderRecord, Profile } from './types'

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

function makeOrder(status: OrderRecord['status'], id = 'ord-1'): OrderRecord {
  return {
    id,
    user_id: 'u1',
    restaurant_id: 'R001',
    restaurant_name: 'Chaat Hub 1',
    status,
    subtotal: 343,
    delivery_fee: 29,
    total_amount: 372,
    eta_minutes: 24,
    delivery_address_text: 'Bengaluru',
    items: [],
    status_history: [],
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  }
}

describe('Live order updates in chat over SSE', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(api, 'listConversations').mockResolvedValue([])
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({ items: [], total: 0, page: 1, page_size: 6, has_more: false })
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('pushes snapshot and live order_update over SSE without polling', async () => {
    const listSpy = vi.spyOn(api, 'listOrders').mockResolvedValue([])
    let pushUpdate: ((o: OrderRecord) => void) | null = null

    vi.spyOn(api, 'streamOrders').mockImplementation(async ({ onOpen, onSnapshot, onOrderUpdate }) => {
      onOpen?.()
      onSnapshot([makeOrder('PLACED')])
      pushUpdate = onOrderUpdate
      return new Promise(() => {})
    })

    render(
      <I18nProvider>
        <GenieChatPage profile={profile} cart={null} onCartUpdated={() => {}} onNavigate={() => {}} />
      </I18nProvider>,
    )

    await waitFor(() => {
      const banner = screen.getByTestId('chat-live-order-banner')
      expect(banner).toHaveTextContent('Chaat Hub 1')
      expect(banner).toHaveTextContent('PLACED')
      expect(banner).toHaveTextContent('ETA ~24m')
    })

    act(() => {
      pushUpdate?.(makeOrder('PREPARING'))
    })

    await waitFor(() => {
      expect(screen.getByTestId('chat-live-order-banner')).toHaveTextContent('PREPARING')
    })
    expect(listSpy).not.toHaveBeenCalled()
  })

  it('shows tracking immediately when an order is placed in chat', async () => {
    const listSpy = vi.spyOn(api, 'listOrders').mockResolvedValue([])
    vi.spyOn(api, 'streamOrders').mockImplementation(async ({ onOpen, onSnapshot }) => {
      onOpen?.()
      onSnapshot([])
      return new Promise(() => {})
    })
    vi.spyOn(api, 'streamChat').mockResolvedValueOnce({
      conversation_id: 'conv-order-1',
      reply: 'Order placed!',
      agent_steps: [],
      tool_trace: [],
      preview: null,
      order: makeOrder('PLACED', 'ord-new-1'),
      cart: null,
    })

    render(
      <I18nProvider>
        <GenieChatPage profile={profile} cart={null} onCartUpdated={() => {}} onNavigate={() => {}} />
      </I18nProvider>,
    )

    expect(screen.queryByTestId('chat-live-order-banner')).not.toBeInTheDocument()

    const input = screen.getByLabelText('Message Genie')
    fireEvent.change(input, { target: { value: 'yes' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }))

    await waitFor(() => {
      const banner = screen.getByTestId('chat-live-order-banner')
      expect(banner).toBeInTheDocument()
      expect(banner).toHaveTextContent('PLACED')
      expect(banner).toHaveTextContent('Chaat Hub 1')
    })
    expect(listSpy).not.toHaveBeenCalled()
  })

  it('falls back to 10s polling on SSE disconnect and reconnects automatically', async () => {
    vi.useFakeTimers()
    const listSpy = vi.spyOn(api, 'listOrders').mockResolvedValue([makeOrder('ACCEPTED')])
    let attempts = 0
    vi.spyOn(api, 'streamOrders').mockImplementation(async ({ onOpen, onSnapshot }) => {
      attempts += 1
      if (attempts === 1) {
        throw new Error('Network disconnected')
      }
      onOpen?.()
      onSnapshot([makeOrder('OUT_FOR_DELIVERY')])
      return new Promise(() => {})
    })

    render(
      <I18nProvider>
        <GenieChatPage profile={profile} cart={null} onCartUpdated={() => {}} onNavigate={() => {}} />
      </I18nProvider>,
    )

    await act(async () => {
      await Promise.resolve()
      await Promise.resolve()
    })
    expect(attempts).toBe(1)
    expect(listSpy).toHaveBeenCalledTimes(1)
    expect(screen.getByTestId('chat-live-order-banner')).toHaveTextContent('ACCEPTED')

    // After 1s backoff, SSE reconnects and updates status to OUT_FOR_DELIVERY
    await act(async () => {
      vi.advanceTimersByTime(1100)
      await Promise.resolve()
      await Promise.resolve()
    })
    expect(attempts).toBe(2)
    expect(screen.getByTestId('chat-live-order-banner')).toHaveTextContent('OUT FOR DELIVERY')
  })
})
