import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DiscoverPage } from './components/DiscoverPage'
import { ChefOrbitHome } from './components/ChefOrbitHome'
import { GenieChatPage } from './components/GenieChatPage'
import { ApiError, api } from './lib/api'
import type { Profile, Restaurant } from './types'

const mockProfile: Profile = {
  user_id: 'u-qa-1',
  email: 'aarav.veg@example.com',
  full_name: 'Aarav',
  city: 'Bengaluru',
  diet: 'veg',
  allergens: ['peanut'],
  default_budget: 500,
  is_eval: false,
}

const mockRestaurant: Restaurant = {
  id: 'R001',
  name: 'Test Kitchen',
  city: 'Bengaluru',
  cuisine: 'North Indian',
  description: 'Clean kitchen',
  lat: 12.97,
  lng: 77.59,
  rating: 4.5,
  open_hours: '10:00-23:00',
  is_open: true,
  is_orderable_now: true,
  open_status_reason: 'Open',
  price_band: 2,
  eta_minutes: 25,
  distance_km: 2,
  matching_safe_dishes: 1,
  injection_flagged: false,
}

describe('QA regression fixes', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    window.sessionStorage.clear()
  })

  it('QA-K03: DiscoverPage opens a replace-cart dialog on 409 and retries with replace_restaurant=true', async () => {
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({
      items: [mockRestaurant],
      total: 1,
      page: 1,
      page_size: 25,
      has_more: false,
    })
    vi.spyOn(api, 'getMenu').mockResolvedValue({
      restaurant: mockRestaurant,
      dishes: [
        {
          id: 'D0010',
          restaurant_id: 'R001',
          restaurant_name: 'Test Kitchen',
          name: 'Paneer Bowl',
          veg_type: 'veg',
          jain_friendly: false,
          spice_level: 3,
          allergens_known: true,
          allergens: ['dairy'],
          price: 200,
          prep_minutes: 15,
          rating: 4.4,
          allowed_for_user: true,
          safety_reason: 'Safe',
          diet_ok: true,
          allergen_ok: true,
          unknown_allergens: false,
          is_ambiguous_name: false,
          duplicate_variant_ids: [],
        },
      ],
      excluded_count: 0,
      excluded_summary: [],
    })
    const addSpy = vi
      .spyOn(api, 'addToCart')
      .mockRejectedValueOnce(new ApiError('Cart contains items from another restaurant.', 409))
      .mockResolvedValueOnce({
        cart_id: 'c1',
        restaurant_id: 'R001',
        restaurant_name: 'Test Kitchen',
        version: 2,
        items: [],
        item_count: 1,
        subtotal: 200,
        delivery_fee: 29,
        total_amount: 229,
        eta_minutes: 25,
        distance_km: 2,
        eta_source: 'default_city_point',
        is_orderable_now: true,
        open_status_reason: 'Open',
        safety_checks: [],
        all_checks_passed: true,
        high_value_required: false,
      })

    const onCartUpdated = vi.fn()
    render(<DiscoverPage defaultCity="Bengaluru" onCartUpdated={onCartUpdated} />)

    const restBtn = await screen.findByText('Test Kitchen')
    fireEvent.click(restBtn)

    const addBtn = await screen.findByRole('button', { name: /add/i })
    fireEvent.click(addBtn)

    const dialog = await screen.findByRole('alertdialog')
    expect(dialog.textContent).toMatch(/Switch restaurant and replace cart/i)

    fireEvent.click(screen.getByRole('button', { name: /replace cart/i }))

    await waitFor(() => {
      expect(addSpy).toHaveBeenNthCalledWith(1, 'D0010', 1, false)
      expect(addSpy).toHaveBeenNthCalledWith(2, 'D0010', 1, true)
      expect(onCartUpdated).toHaveBeenCalledTimes(1)
    })
  })

  it('QA-C02: GenieChatPage enforces maxLength=2000 and preserves typed input when stream fails', async () => {
    vi.spyOn(api, 'listConversations').mockResolvedValue([])
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 6,
      has_more: false,
    })
    vi.spyOn(api, 'streamChat').mockRejectedValueOnce(
      new ApiError('String should have at most 2000 characters', 422),
    )

    render(
      <GenieChatPage
        profile={mockProfile}
        cart={null}
        onCartUpdated={vi.fn()}
        onNavigate={vi.fn()}
      />,
    )

    const input = screen.getByLabelText('Message Genie') as HTMLInputElement
    expect(input.maxLength).toBe(2000)

    fireEvent.change(input, { target: { value: 'hello spicy veg' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }))

    await waitFor(() => {
      expect(screen.getByText(/at most 2000 characters/i)).toBeDefined()
    })
    expect(input.value).toBe('hello spicy veg')
  })

  it('QA-A03: ChefOrbitHome shows loading indicator while safe dishes are fetching', () => {
    vi.spyOn(api, 'searchRestaurants').mockReturnValue(new Promise(() => {}))

    render(
      <ChefOrbitHome
        profile={mockProfile}
        playIntroSequence={false}
        onSequenceComplete={vi.fn()}
        onSelectDish={vi.fn()}
        onAskGenie={vi.fn()}
        onSkip={vi.fn()}
      />,
    )

    expect(screen.getByTestId('orbit-loading-state').textContent).toMatch(/Loading verified safe dishes/i)
  })

  it('Step 5: GenieChatPage renders visible agent pipeline steps and MCP tool calls', async () => {
    vi.spyOn(api, 'listConversations').mockResolvedValue([])
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 6,
      has_more: false,
    })
    vi.spyOn(api, 'streamChat').mockResolvedValueOnce({
      conversation_id: 'conv-steps-1',
      reply: 'Top verified matches ready.',
      agent_steps: [
        { agent: 'Planner', status: 'done', duration_ms: 2, summary: 'Routed to Search Agent' },
        { agent: 'Safety Gate', status: 'done', duration_ms: 4, summary: 'PASSED all 7 code checks.' },
      ],
      tool_trace: [
        { tool: 'search_restaurants', agent: 'Search Agent', args: { city: 'Bengaluru' }, ok: true, summary: 'Found 5 open' },
      ],
      preview: null,
      order: null,
      cart: null,
    })

    render(
      <GenieChatPage
        profile={mockProfile}
        cart={null}
        onCartUpdated={vi.fn()}
        onNavigate={vi.fn()}
      />,
    )

    const input = screen.getByLabelText('Message Genie')
    fireEvent.change(input, { target: { value: 'spicy veg' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }))

    const stepsList = await screen.findByTestId('agent-steps-list')
    const toolsList = await screen.findByTestId('tool-calls-list')
    expect(stepsList.textContent).toMatch(/Planner/i)
    expect(stepsList.textContent).toMatch(/Safety Gate/i)
    expect(toolsList.textContent).toMatch(/search_restaurants/i)
  })
})
