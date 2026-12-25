import '@testing-library/jest-dom/vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { GroupOrderPage } from './components/GroupOrderPage'
import { MarketplaceHome } from './components/MarketplaceHome'
import { api } from './lib/api'
import type { GroupOrder, Profile } from './types'

const mockProfile: Profile = {
  user_id: 'u-bonus-1',
  email: 'aarav.veg@example.com',
  full_name: 'Aarav',
  city: 'Bengaluru',
  diet: 'veg',
  allergens: ['peanut'],
  default_budget: 500,
  is_eval: false,
}

const mockGroup: GroupOrder = {
  id: 'grp-1',
  share_code: 'TEAM42',
  share_path: '/group/TEAM42',
  title: 'Friday Lunch',
  restaurant_id: 'R001',
  restaurant_name: 'Chaat Hub 1',
  restaurant_city: 'Bengaluru',
  is_orderable_now: true,
  open_status_reason: 'Open',
  status: 'OPEN',
  is_expired: false,
  is_host: true,
  items: [
    {
      id: 'gi-1',
      participant_name: 'Aarav',
      is_mine: true,
      dish_id: 'D0003',
      dish_name: 'Rava Upma',
      unit_price: 343,
      quantity: 1,
      line_total: 343,
    },
  ],
  participants: [
    {
      name: 'Aarav',
      item_count: 1,
      subtotal: 343,
      items: [
        {
          id: 'gi-1',
          participant_name: 'Aarav',
          is_mine: true,
          dish_id: 'D0003',
          dish_name: 'Rava Upma',
          unit_price: 343,
          quantity: 1,
          line_total: 343,
        },
      ],
    },
  ],
  item_count: 1,
  subtotal: 343,
  delivery_fee: 29,
  total_amount: 372,
  expires_at: '2026-12-25T12:00:00Z',
  created_at: '2026-12-25T10:00:00Z',
}

describe('Bonus features: Contextual Suggestions & Group Orders', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('MarketplaceHome renders time-of-day & weather suggestions and switches weather pill', async () => {
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 40,
      has_more: false,
    })
    const sugSpy = vi.spyOn(api, 'getSuggestions').mockResolvedValue({
      city: 'Bengaluru',
      ist_time: '17:30',
      daypart: 'snacks',
      daypart_label: 'Evening Snacks',
      weather_condition: 'rainy',
      temperature_c: 24,
      weather_source: 'user_selected',
      headline: 'Rainy weather — hot & spicy comfort picks',
      reason: 'Evening Snacks • Filtered for veg',
      is_after_hours: false,
      suggestions: [
        {
          dish_id: 'D0010',
          dish_name: 'Veg Hakka Noodles',
          restaurant_id: 'R002',
          restaurant_name: 'Wok Express',
          cuisine: 'Chinese',
          veg_type: 'veg',
          jain_friendly: false,
          spice_level: 3,
          price: 220,
          estimated_total: 249,
          rating: 4.6,
          eta_minutes: 25,
          is_orderable_now: true,
          why: 'Suits rainy weather',
        },
      ],
    })

    render(
      <MarketplaceHome
        profile={mockProfile}
        onOpenRestaurant={vi.fn()}
        onAskGenie={vi.fn()}
      />,
    )

    const section = await screen.findByTestId('contextual-suggestions-section')
    expect(section).toHaveTextContent('Evening Snacks • 17:30 IST')
    expect(section).toHaveTextContent('Veg Hakka Noodles')

    fireEvent.click(screen.getByTestId('weather-pill-rainy'))
    await waitFor(() => {
      expect(sugSpy).toHaveBeenCalledWith({ city: 'Bengaluru', weather: 'rainy', limit: 4 })
    })
  })

  it('GroupOrderPage creates a group order, displays shareable link, and imports to host cart', async () => {
    vi.spyOn(api, 'listGroupOrders').mockResolvedValue([])
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({
      items: [
        {
          id: 'R001',
          name: 'Chaat Hub 1',
          city: 'Bengaluru',
          cuisine: 'South Indian',
          description: '',
          lat: 12.97,
          lng: 77.59,
          rating: 4.5,
          open_hours: '10:00-23:00',
          is_open: true,
          is_orderable_now: true,
          open_status_reason: 'Open',
          price_band: 2,
          eta_minutes: 20,
          distance_km: 1,
          matching_safe_dishes: 5,
          injection_flagged: false,
        },
      ],
      total: 1,
      page: 1,
      page_size: 30,
      has_more: false,
    })
    vi.spyOn(api, 'createGroupOrder').mockResolvedValueOnce(mockGroup)
    vi.spyOn(api, 'getGroupOrder').mockResolvedValueOnce(mockGroup)
    vi.spyOn(api, 'getMenu').mockResolvedValueOnce({
      restaurant: {
        id: 'R001',
        name: 'Chaat Hub 1',
        city: 'Bengaluru',
        cuisine: 'South Indian',
        description: '',
        lat: 12.97,
        lng: 77.59,
        rating: 4.5,
        open_hours: '10:00-23:00',
        is_open: true,
        is_orderable_now: true,
        open_status_reason: 'Open',
        price_band: 2,
        eta_minutes: 20,
        distance_km: 1,
        matching_safe_dishes: 5,
        injection_flagged: false,
      },
      dishes: [],
      excluded_count: 0,
      excluded_summary: [],
    })
    const onImported = vi.fn()
    vi.spyOn(api, 'importGroupToCart').mockResolvedValueOnce({
      group: { ...mockGroup, status: 'LOCKED' },
      cart: {
        cart_id: 'c1',
        version: 2,
        restaurant_id: 'R001',
        restaurant_name: 'Chaat Hub 1',
        is_orderable_now: true,
        open_status_reason: 'Open',
        items: [],
        item_count: 1,
        subtotal: 343,
        delivery_fee: 29,
        total_amount: 372,
        distance_km: 1,
        eta_minutes: 20,
        eta_source: 'default_city_point',
        all_checks_passed: true,
        high_value_required: false,
        safety_checks: [],
      },
    })

    render(
      <GroupOrderPage
        profile={mockProfile}
        onCartImported={onImported}
        onShareCodeChange={vi.fn()}
      />,
    )

    fireEvent.click(await screen.findByTestId('group-create-btn'))

    const shareInput = await screen.findByTestId('group-share-url')
    expect((shareInput as HTMLInputElement).value).toContain('/group/TEAM42')
    expect(screen.getByText('Rava Upma', { exact: false })).toBeInTheDocument()

    fireEvent.click(screen.getByTestId('group-import-btn'))
    await waitFor(() => {
      expect(onImported).toHaveBeenCalledTimes(1)
    })
  })

  it('GroupOrderPage extracts share code from pasted full URL and labels closed safe dishes clearly', async () => {
    const closedGroup: GroupOrder = {
      ...mockGroup,
      is_orderable_now: false,
      open_status_reason: 'Outside hours',
      participants: [
        { participant_key: 'pk-1', name: 'Priya', item_count: 1, subtotal: 343, items: mockGroup.items },
        { participant_key: 'pk-2', name: 'Priya', item_count: 1, subtotal: 343, items: [{ ...mockGroup.items[0], id: 'gi-2', is_mine: false }] },
      ],
    }
    vi.spyOn(api, 'listGroupOrders').mockResolvedValue([])
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 30,
      has_more: false,
    })
    const getSpy = vi.spyOn(api, 'getGroupOrder').mockResolvedValueOnce(closedGroup)
    vi.spyOn(api, 'getMenu').mockResolvedValueOnce({
      restaurant: {
        id: 'R001',
        name: 'Chaat Hub 1',
        city: 'Bengaluru',
        cuisine: 'South Indian',
        description: '',
        lat: 12.97,
        lng: 77.59,
        rating: 4.5,
        open_hours: '10:00-23:00',
        is_open: true,
        is_orderable_now: false,
        open_status_reason: 'Outside hours',
        price_band: 2,
        eta_minutes: 20,
        distance_km: 1,
        matching_safe_dishes: 1,
        injection_flagged: false,
      },
      dishes: [
        {
          id: 'D0003',
          restaurant_id: 'R001',
          restaurant_name: 'Chaat Hub 1',
          name: 'Rava Upma',
          veg_type: 'veg',
          jain_friendly: false,
          spice_level: 1,
          allergens_known: true,
          allergens: [],
          price: 343,
          prep_minutes: 10,
          rating: 4.3,
          allowed_for_user: true,
          safety_reason: '',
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

    render(
      <GroupOrderPage
        profile={mockProfile}
        onCartImported={vi.fn()}
        onShareCodeChange={vi.fn()}
      />,
    )

    fireEvent.change(screen.getByLabelText(/Have a share code/i), {
      target: { value: 'https://twiggy-genie-w6zy.vercel.app/group/TEAM42' },
    })
    fireEvent.click(screen.getByRole('button', { name: /^Open$/i }))

    await waitFor(() => {
      expect(getSpy).toHaveBeenCalledWith('TEAM42')
    })
    expect(await screen.findByText('GROUP OPEN')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Closed now/i })).toBeDisabled()
    expect(screen.getAllByText('Priya')).toHaveLength(2)
  })
})
