import '@testing-library/jest-dom/vitest'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { CookingTracker, TRACKER_STAGES } from './components/CookingTracker'

vi.mock('framer-motion', async () => {
  const actual = await vi.importActual<typeof import('framer-motion')>('framer-motion')
  return {
    ...actual,
    useReducedMotion: () => mockReducedMotion,
  }
})

let mockReducedMotion = false

describe('CookingTracker original SVG tracker', () => {
  const expectedProgress: Record<string, number> = {
    PLACED: 20,
    ACCEPTED: 40,
    PREPARING: 60,
    OUT_FOR_DELIVERY: 80,
    DELIVERED: 100,
  }

  for (let idx = 0; idx < TRACKER_STAGES.length; idx++) {
    const stage = TRACKER_STAGES[idx]
    it(`renders ${stage} accurately without marking unreached stages complete`, () => {
      mockReducedMotion = false
      const { container } = render(
        <CookingTracker status={stage} etaMinutes={28} restaurantName="Test Kitchen" />,
      )

      const tracker = screen.getByTestId('cooking-tracker')
      expect(tracker).toHaveAttribute('data-status', stage)
      expect(tracker).toHaveAttribute('data-animated', 'true')

      const bar = screen.getByRole('progressbar')
      expect(bar).toHaveAttribute('aria-valuenow', String(expectedProgress[stage]))

      TRACKER_STAGES.forEach((s, i) => {
        const node = container.querySelector(`[data-stage="${s}"]`)
        expect(node).toHaveAttribute('data-reached', i <= idx ? 'true' : 'false')
      })

      if (stage !== 'DELIVERED') {
        expect(screen.getByText(/ETA ~28 min/i)).toBeInTheDocument()
      }
    })
  }

  it('stops all animations and shows clear message on CANCELLED', () => {
    mockReducedMotion = false
    render(<CookingTracker status="CANCELLED" etaMinutes={28} restaurantName="Test Kitchen" />)

    const tracker = screen.getByTestId('cooking-tracker')
    expect(tracker).toHaveAttribute('data-status', 'CANCELLED')
    expect(tracker).toHaveAttribute('data-animated', 'false')
    expect(screen.queryByRole('progressbar')).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: /Order cancelled/i })).toBeInTheDocument()
    expect(screen.getByText(/animations are stopped/i)).toBeInTheDocument()
  })

  it('stays still when prefers-reduced-motion is enabled', () => {
    mockReducedMotion = true
    render(<CookingTracker status="PREPARING" etaMinutes={20} restaurantName="Test Kitchen" />)

    const tracker = screen.getByTestId('cooking-tracker')
    expect(tracker).toHaveAttribute('data-animated', 'false')
  })

  it('renders compact chat card with exact live status and ETA', () => {
    mockReducedMotion = false
    render(
      <CookingTracker
        compact
        status="OUT_FOR_DELIVERY"
        etaMinutes={14}
        restaurantName="Masala Cafe"
      />,
    )
    const card = screen.getByTestId('cooking-tracker-compact')
    expect(card).toHaveTextContent('Masala Cafe')
    expect(card).toHaveTextContent('OUT FOR DELIVERY')
    expect(card).toHaveTextContent('~14m')
  })
})
