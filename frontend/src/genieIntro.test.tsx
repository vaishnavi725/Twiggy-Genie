import '@testing-library/jest-dom/vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { GenieIntro } from './components/GenieIntro'

describe('GenieIntro word-reveal canvas intro', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('renders canvas intro with immediate Order Now → and Skip controls that dispatch intro:done', () => {
    const onDone = vi.fn()
    const onOrderNow = vi.fn()
    const onIntroDoneEvent = vi.fn()
    window.addEventListener('intro:done', onIntroDoneEvent)

    render(<GenieIntro onDone={onDone} onOrderNow={onOrderNow} />)

    expect(screen.getByTestId('genie-intro-overlay')).toHaveAttribute('data-still-mode', 'false')
    expect(screen.getByRole('img', { name: 'Twiggy Genie food intro' })).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Order Now →' }))
    expect(onOrderNow).toHaveBeenCalledTimes(1)
    expect(onIntroDoneEvent).toHaveBeenCalledTimes(1)

    fireEvent.click(screen.getByRole('button', { name: 'Skip' }))
    expect(onDone).toHaveBeenCalledTimes(1)
    expect(onIntroDoneEvent).toHaveBeenCalledTimes(2)

    window.removeEventListener('intro:done', onIntroDoneEvent)
  })

  it('falls back to onDone when Order Now → is clicked without onOrderNow handler', () => {
    const onDone = vi.fn()
    render(<GenieIntro onDone={onDone} />)

    fireEvent.click(screen.getByRole('button', { name: 'Order Now →' }))
    expect(onDone).toHaveBeenCalledTimes(1)
  })

  it('enables still mode when prefers-reduced-motion is enabled', () => {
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
