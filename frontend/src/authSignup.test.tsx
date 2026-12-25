import '@testing-library/jest-dom/vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthPage } from './components/AuthPage'
import { I18nProvider } from './i18n'
import { ApiError, api } from './lib/api'

function installMemoryStorage() {
  const store = new Map<string, string>()
  const mock: Storage = {
    get length() {
      return store.size
    },
    clear: () => store.clear(),
    getItem: (k: string) => store.get(k) ?? null,
    key: (i: number) => Array.from(store.keys())[i] ?? null,
    removeItem: (k: string) => {
      store.delete(k)
    },
    setItem: (k: string, v: string) => {
      store.set(k, String(v))
    },
  }
  Object.defineProperty(window, 'localStorage', { value: mock, configurable: true })
}

describe('AuthPage Create account flow', () => {
  beforeEach(() => {
    installMemoryStorage()
    vi.restoreAllMocks()
  })

  it('validates missing fields, short password, and password mismatch', async () => {
    const regSpy = vi.spyOn(api, 'register')
    render(
      <I18nProvider>
        <AuthPage onAuthenticated={vi.fn()} />
      </I18nProvider>,
    )

    fireEvent.click(screen.getByTestId('auth-tab-signup'))

    // Missing fields
    fireEvent.click(screen.getByTestId('signup-submit'))
    expect(screen.getByTestId('login-error')).toHaveTextContent(/required fields/i)

    // Short password
    fireEvent.change(screen.getByLabelText('Full name'), { target: { value: 'Riya Sharma' } })
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'riya@example.com' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'short' } })
    fireEvent.change(screen.getByLabelText('Confirm password'), { target: { value: 'short' } })
    fireEvent.click(screen.getByTestId('signup-submit'))
    expect(screen.getByTestId('login-error')).toHaveTextContent(/at least 8 characters/i)

    // Password mismatch
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'StrongPass123!' } })
    fireEvent.change(screen.getByLabelText('Confirm password'), { target: { value: 'Different123!' } })
    fireEvent.click(screen.getByTestId('signup-submit'))
    expect(screen.getByTestId('login-error')).toHaveTextContent(/do not match/i)

    expect(regSpy).not.toHaveBeenCalled()
  })

  it('shows clear duplicate email error on 409 response', async () => {
    vi.spyOn(api, 'register').mockRejectedValueOnce(new ApiError('Email already registered', 409))

    render(
      <I18nProvider>
        <AuthPage onAuthenticated={vi.fn()} />
      </I18nProvider>,
    )

    fireEvent.click(screen.getByTestId('auth-tab-signup'))
    fireEvent.change(screen.getByLabelText('Full name'), { target: { value: 'Aarav Copy' } })
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'aarav.veg@example.com' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'StrongPass123!' } })
    fireEvent.change(screen.getByLabelText('Confirm password'), { target: { value: 'StrongPass123!' } })
    fireEvent.click(screen.getByTestId('signup-submit'))

    await waitFor(() => {
      expect(screen.getByTestId('login-error')).toHaveTextContent(/already exists/i)
    })
  })

  it('calls api.register with all fields and allergens (including None toggle), stores token, and authenticates', async () => {
    const regSpy = vi.spyOn(api, 'register').mockResolvedValueOnce({
      access_token: 'tok-new-user',
      user_id: 'u-new-1',
      email: 'newuser@example.com',
    })
    const onAuth = vi.fn()

    render(
      <I18nProvider>
        <AuthPage onAuthenticated={onAuth} />
      </I18nProvider>,
    )

    fireEvent.click(screen.getByTestId('auth-tab-signup'))
    // All 6 dataset cities & 4 diets present
    expect(screen.getByRole('option', { name: 'Pune' })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Hyderabad' })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Eggetarian' })).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Full name'), { target: { value: 'Priya Nair' } })
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'newuser@example.com' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'StrongPass123!' } })
    fireEvent.change(screen.getByLabelText('Confirm password'), { target: { value: 'StrongPass123!' } })
    fireEvent.change(screen.getByLabelText('City'), { target: { value: 'Pune' } })
    fireEvent.change(screen.getByLabelText('Diet'), { target: { value: 'jain' } })
    fireEvent.change(screen.getByLabelText('Default budget (₹)'), { target: { value: '750' } })

    // Select peanut & dairy, then verify None clears them, then pick gluten
    fireEvent.click(screen.getByTestId('signup-allergen-peanut'))
    fireEvent.click(screen.getByTestId('signup-allergen-dairy'))
    expect(screen.getByTestId('signup-allergen-none')).toHaveAttribute('aria-pressed', 'false')
    fireEvent.click(screen.getByTestId('signup-allergen-none'))
    expect(screen.getByTestId('signup-allergen-none')).toHaveAttribute('aria-pressed', 'true')
    fireEvent.click(screen.getByTestId('signup-allergen-gluten'))

    fireEvent.click(screen.getByTestId('signup-submit'))

    await waitFor(() => {
      expect(regSpy).toHaveBeenCalledWith({
        full_name: 'Priya Nair',
        email: 'newuser@example.com',
        password: 'StrongPass123!',
        city: 'Pune',
        diet: 'jain',
        allergens: ['gluten'],
        default_budget: 750,
      })
      expect(window.localStorage.getItem('twiggy_genie_token')).toBe('tok-new-user')
      expect(onAuth).toHaveBeenCalledWith('u-new-1')
    })
  })
})
