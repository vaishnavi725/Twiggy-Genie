import '@testing-library/jest-dom/vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { GenieIntro } from './components/GenieIntro'

describe('GenieIntro full-screen food hero', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('renders headline, subline, immediate Order Now and Skip controls', () => {
    const onDone = vi.fn()
    const onOrderNow = vi.fn()
    render(<GenieIntro onDone={onDone} onOrderNow={onOrderNow} />)

    expect(screen.getByRole('heading', { name: 'Twiggy Genie' })).toBeInTheDocument()
    expect(screen.getByText("Tell me what you're craving.")).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Order Now' }))
    expect(onOrderNow).toHaveBeenCalledTimes(1)

    fireEvent.click(screen.getByRole('button', { name: 'Skip' }))
    expect(onDone).toHaveBeenCalledTimes(1)
  })

  it('cycles across all 4 food scenes every ~2.5 seconds', () => {
    vi.useFakeTimers()
    render(<GenieIntro onDone={() => {}} />)

    const overlay = screen.getByTestId('genie-intro-overlay')
    expect(overlay).toHaveAttribute('data-active-scene', '0')

    act(() => { vi.advanceTimersByTime(2500) })
    expect(overlay).toHaveAttribute('data-active-scene', '1')

    act(() => { vi.advanceTimersByTime(2500) })
    expect(overlay).toHaveAttribute('data-active-scene', '2')

    act(() => { vi.advanceTimersByTime(2500) })
    expect(overlay).toHaveAttribute('data-active-scene', '3')

    act(() => { vi.advanceTimersByTime(2500) })
    expect(overlay).toHaveAttribute('data-active-scene', '0')
  })

  it('shows a still photo when prefers-reduced-motion is enabled', () => {
    vi.stubGlobal('matchMedia', () => ({
      matches: true,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    }))
    render(<GenieIntro onDone={() => {}} />)
    expect(screen.getByTestId('genie-intro-overlay')).toHaveAttribute('data-still-mode', 'true')
  })
})
