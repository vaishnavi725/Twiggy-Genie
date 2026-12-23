import '@testing-library/jest-dom/vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { DiscoverPage } from './components/DiscoverPage'
import { I18nProvider } from './i18n'
import { api } from './lib/api'
import {
  buildMenuSections,
  groupDishesByBase,
} from './lib/menuGrouping'
import type { Dish, Restaurant } from './types'

function makeDish(overrides: Partial<Dish> & { id: string; name: string }): Dish {
  return {
    restaurant_id: 'R001',
    restaurant_name: 'Chaat Hub 1',
    veg_type: 'veg',
    jain_friendly: false,
    spice_level: 2,
    allergens_known: true,
    allergens: [],
    price: 200,
    prep_minutes: 15,
    rating: 4.2,
    allowed_for_user: true,
    safety_reason: 'Safe.',
    diet_ok: true,
    allergen_ok: true,
    unknown_allergens: false,
    is_ambiguous_name: false,
    duplicate_variant_ids: [],
    ...overrides,
  }
}

function makeRestaurant(id: string, name: string, cuisine: string): Restaurant {
  return {
    id,
    name,
    city: 'Bengaluru',
    cuisine,
    description: `${cuisine} favourites.`,
    lat: 12.97,
    lng: 77.59,
    rating: 4.5,
    open_hours: '10:00-23:00',
    is_open: true,
    is_orderable_now: true,
    open_status_reason: 'Open',
    price_band: 2,
    distance_km: 1.5,
    eta_minutes: 20,
    matching_safe_dishes: 10,
    injection_flagged: false,
  }
}

describe('Discover menu grouping, variant selection, sticky tabs, filters & screen uniqueness', () => {
  it('groups X and X (Special) into one card, switches option state & dish_id, filters, sorts, and keeps screen images unique', async () => {
    const restaurants = [
      makeRestaurant('R001', 'Chaat Hub 1', 'South Indian'),
      makeRestaurant('R002', 'Dosa Corner 2', 'South Indian'),
      makeRestaurant('R003', 'Tiffin Plaza 3', 'South Indian'),
      makeRestaurant('R004', 'Idli Spot 4', 'South Indian'), // forces unique fallback beyond 3 cuisine photos!
    ]
    const menuDishes: Dish[] = [
      makeDish({ id: 'D0010', name: 'Masala Dosa', price: 140, rating: 4.1, prep_minutes: 12 }),
      makeDish({
        id: 'D0011',
        name: 'Masala Dosa (Special)',
        price: 220,
        rating: 4.9,
        prep_minutes: 18,
        veg_type: 'egg',
        allergens: ['egg'],
        allowed_for_user: false,
        safety_reason: 'Contains egg (blocked for veg diet).',
      }),
      makeDish({ id: 'D0020', name: 'Gulab Jamun', price: 120, rating: 4.6, prep_minutes: 10 }), // uses placeholder
      makeDish({ id: 'D0030', name: 'Butter Chicken', veg_type: 'nonveg', price: 320, rating: 4.7 }),
    ]

    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({
      items: restaurants,
      total: restaurants.length,
      page: 1,
      page_size: 25,
      has_more: false,
    })
    vi.spyOn(api, 'getMenu').mockResolvedValue({
      restaurant: restaurants[0],
      dishes: menuDishes,
      excluded_count: 1,
      excluded_summary: [],
    })
    const addSpy = vi.spyOn(api, 'addToCart').mockResolvedValue({} as never)

    render(
      <I18nProvider>
        <DiscoverPage defaultCity="Bengaluru" onCartUpdated={() => {}} />
      </I18nProvider>,
    )

    await waitFor(() => expect(screen.getByText('Chaat Hub 1')).toBeInTheDocument())
    fireEvent.click(screen.getByText('Chaat Hub 1'))
    await waitFor(() => expect(screen.getByTestId('dish-card-masala-dosa')).toBeInTheDocument())

    // 1. Sticky tabs: only South Indian, Mains, Desserts exist (empty sections hidden!)
    const tabs = screen.getAllByRole('tab').map((el) => el.textContent?.replace(/\s*\(\d+\)\s*$/, '').trim())
    expect(tabs).toEqual(['Mains', 'South Indian', 'Desserts'])

    // 2. Zero duplicate image `src` values across ALL visible restaurant cards + dish cards!
    const allImgs = Array.from(document.querySelectorAll('img')).map((img) => img.getAttribute('src') || '')
    expect(allImgs.length).toBe(4 + 3) // 4 restaurant cards + 3 base dish cards
    expect(new Set(allImgs).size).toBe(allImgs.length)

    // 3. Variant selection: default picks allowed option (D0010, ₹140)
    expect(screen.getByTestId('dish-card-masala-dosa')).toHaveAttribute('data-active-dish-id', 'D0010')
    expect(screen.getByTestId('dish-price-masala-dosa')).toHaveTextContent('₹140')
    expect(screen.getByTestId('dish-add-masala-dosa')).not.toBeDisabled()

    // Click Add on default -> exact dish_id D0010
    fireEvent.click(screen.getByTestId('dish-add-masala-dosa'))
    await waitFor(() => expect(addSpy).toHaveBeenCalledWith('D0010', 1, false))

    // Select blocked variant D0011 ("Special") -> updates price, rating, blocked reason & disables Add!
    fireEvent.click(screen.getByTestId('variant-masala-dosa-D0011'))
    expect(screen.getByTestId('dish-card-masala-dosa')).toHaveAttribute('data-active-dish-id', 'D0011')
    expect(screen.getByTestId('dish-price-masala-dosa')).toHaveTextContent('₹220')
    expect(screen.getByTestId('dish-rating-masala-dosa')).toHaveTextContent('4.9')
    expect(screen.getByTestId('dish-blocked-reason-masala-dosa')).toHaveTextContent('Contains egg')
    expect(screen.getByTestId('dish-add-masala-dosa')).toBeDisabled()

    // 4. Veg-only filter hides Butter Chicken (and hides now-empty Mains tab!)
    fireEvent.click(screen.getByTestId('menu-veg-only-btn'))
    const vegTabs = screen.getAllByRole('tab').map((el) => el.textContent?.replace(/\s*\(\d+\)\s*$/, '').trim())
    expect(vegTabs).toEqual(['South Indian', 'Desserts'])

    // 5. Menu search narrows to Desserts ("Gulab")
    fireEvent.change(screen.getByTestId('menu-search-input'), { target: { value: 'Gulab' } })
    expect(screen.getByTestId('dish-card-gulab-jamun')).toBeInTheDocument()
    expect(screen.queryByTestId('dish-card-masala-dosa')).not.toBeInTheDocument()

    vi.restoreAllMocks()
  })

  it('sorts base dishes by price asc/desc and rating desc accurately', () => {
    const groups = groupDishesByBase([
      makeDish({ id: 'D1', name: 'Idli Sambar', price: 150, rating: 4.1 }),
      makeDish({ id: 'D2', name: 'Masala Dosa', price: 240, rating: 4.9 }),
      makeDish({ id: 'D3', name: 'Rava Upma', price: 100, rating: 4.5 }),
    ])
    const asc = buildMenuSections(groups, { sort: 'price_asc' })[0].dishes.map((g) => g.baseName)
    const desc = buildMenuSections(groups, { sort: 'price_desc' })[0].dishes.map((g) => g.baseName)
    const top = buildMenuSections(groups, { sort: 'rating_desc' })[0].dishes.map((g) => g.baseName)
    expect(asc).toEqual(['Rava Upma', 'Idli Sambar', 'Masala Dosa'])
    expect(desc).toEqual(['Masala Dosa', 'Idli Sambar', 'Rava Upma'])
    expect(top).toEqual(['Masala Dosa', 'Rava Upma', 'Idli Sambar'])
  })
})
