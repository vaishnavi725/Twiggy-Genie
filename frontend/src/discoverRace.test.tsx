import '@testing-library/jest-dom/vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { DiscoverPage } from './components/DiscoverPage'
import { I18nProvider } from './i18n'
import { api } from './lib/api'
import type { Restaurant } from './types'

function makeRestaurant(id: string, name: string, city: string): Restaurant {
  return {
    id,
    name,
    city,
    cuisine: 'South Indian',
    description: 'Fresh',
    lat: 17.4,
    lng: 78.4,
    rating: 4.6,
    open_hours: '18:00-02:00',
    is_open: true,
    is_orderable_now: true,
    open_status_reason: 'Open',
    price_band: 2,
    distance_km: 2.1,
    eta_minutes: 25,
    matching_safe_dishes: 5,
    injection_flagged: false,
  }
}

describe('BP-02 DiscoverPage race condition', () => {
  it('ignores stale earlier city responses that resolve after a newer selection', async () => {
    type ListResp = { items: Restaurant[]; total: number; page: number; page_size: number; has_more: boolean }
    let resolveBlr!: (v: ListResp) => void
    let resolveHyd!: (v: ListResp) => void

    vi.spyOn(api, 'searchRestaurants').mockImplementation((params) => {
      if (params.city === 'Bengaluru') {
        return new Promise<ListResp>((r) => { resolveBlr = r })
      }
      return new Promise<ListResp>((r) => { resolveHyd = r })
    })

    render(
      <I18nProvider>
        <DiscoverPage defaultCity="Bengaluru" onCartUpdated={() => {}} />
      </I18nProvider>,
    )

    // Switch immediately to Hyderabad before Bengaluru finishes
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'Hyderabad' } })

    // Hyderabad resolves FIRST
    resolveHyd({
      items: [makeRestaurant('R040', 'Sweet Express 40', 'Hyderabad')],
      total: 1,
      page: 1,
      page_size: 25,
      has_more: false,
    })

    await waitFor(() => {
      expect(screen.getByText('Sweet Express 40')).toBeInTheDocument()
    })

    // Stale Bengaluru resolves LAST with empty list — must NOT overwrite Hyderabad!
    resolveBlr({ items: [], total: 0, page: 1, page_size: 25, has_more: false })

    await waitFor(() => {
      expect(screen.getByText('Sweet Express 40')).toBeInTheDocument()
      expect(screen.queryByText('No matching restaurants.')).not.toBeInTheDocument()
    })

    // BP-06: Illustrative and ETA badges must NOT share the same bottom-right container
    const illBadge = screen.getByTestId('illustrative-badge-R040')
    const etaBadge = screen.getByTestId('eta-badge-R040')
    expect(illBadge.parentElement).not.toBe(etaBadge.parentElement)
    expect(illBadge.parentElement?.className).toContain('top-2.5')

    // BP-09: Clicking a restaurant displays a clear menu loading indicator instead of blank space
    vi.spyOn(api, 'getMenu').mockReturnValue(new Promise(() => {}) as ReturnType<typeof api.getMenu>)
    fireEvent.click(screen.getByText('Sweet Express 40'))
    await waitFor(() => {
      expect(screen.getByTestId('menu-loading-state')).toBeInTheDocument()
    })

    vi.restoreAllMocks()
  })
})
