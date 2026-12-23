import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { SafeBasketProof } from './components/SafeBasketProof'

describe('SafeBasketProof', () => {
  it('shows VERIFIED badge only when all backend checks pass', () => {
    render(
      <SafeBasketProof
        allPassed={true}
        checks={[
          { name: 'diet', passed: true, detail: 'Veg ok' },
          { name: 'allergens', passed: true, detail: 'No peanut' },
        ]}
      />,
    )
    expect(screen.getByText('VERIFIED')).toBeDefined()
  })

  it('shows PENDING CHECK and high-value warning when applicable', () => {
    render(
      <SafeBasketProof
        allPassed={false}
        highValueRequired={true}
        checks={[{ name: 'budget', passed: false, detail: 'Exceeds budget' }]}
      />,
    )
    expect(screen.getByText('PENDING CHECK')).toBeDefined()
    expect(screen.getByText(/exceeds ₹2,000/i)).toBeDefined()
  })
})
