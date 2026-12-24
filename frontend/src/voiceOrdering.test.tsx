import '@testing-library/jest-dom/vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { GenieChatPage } from './components/GenieChatPage'
import { I18nProvider } from './i18n'
import { api } from './lib/api'
import { buildPreviewSpeechText, stripMarkdownForSpeech } from './lib/voice'
import type { OrderPreview, Profile } from './types'

const mockProfile: Profile = {
  user_id: 'u-voice-1',
  email: 'aarav.veg@example.com',
  full_name: 'Aarav',
  city: 'Bengaluru',
  diet: 'veg',
  allergens: ['peanut'],
  default_budget: 500,
  is_eval: false,
}

const mockPreview: OrderPreview = {
  confirmation_id: 'conf-voice-1',
  expires_at: '2026-12-24T15:30:00Z',
  cart_version: 1,
  restaurant_id: 'R001',
  restaurant_name: 'Tiffin Express',
  items: [
    {
      id: 'ci-1',
      dish_id: 'D0003',
      name: 'Rava Upma',
      veg_type: 'veg',
      jain_friendly: true,
      spice_level: 1,
      allergens_known: true,
      allergens: [],
      unit_price: 343,
      quantity: 1,
      line_total: 343,
      prep_minutes: 12,
      diet_ok: true,
      allergen_ok: true,
      safety_reason: 'Safe',
    },
  ],
  subtotal: 343,
  delivery_fee: 29,
  total_amount: 372,
  eta_minutes: 20,
  distance_km: 2,
  eta_source: 'default_city_point',
  delivery_address_text: 'Bengaluru default city point',
  high_value_required: false,
  high_value_message: null,
  all_checks_passed: true,
  safety_checks: [],
}

interface MockRecInstance {
  lang: string
  continuous: boolean
  interimResults: boolean
  maxAlternatives: number
  onstart: (() => void) | null
  onresult: ((ev: unknown) => void) | null
  onerror: ((ev: { error: string }) => void) | null
  onend: (() => void) | null
  start: ReturnType<typeof vi.fn>
  stop: ReturnType<typeof vi.fn>
  abort: ReturnType<typeof vi.fn>
}

function installMemoryStorage(target: 'localStorage' | 'sessionStorage') {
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
  Object.defineProperty(window, target, { value: mock, configurable: true })
  return mock
}

describe('Voice ordering in GenieChatPage', () => {
  let latestRec: MockRecInstance | null = null
  let speakSpy: ReturnType<typeof vi.fn>
  let cancelSpy: ReturnType<typeof vi.fn>

  function installSpeechRecognition() {
    class MockSpeechRecognition {
      lang = ''
      continuous = false
      interimResults = false
      maxAlternatives = 1
      onstart: (() => void) | null = null
      onresult: ((ev: unknown) => void) | null = null
      onerror: ((ev: { error: string }) => void) | null = null
      onend: (() => void) | null = null
      start = vi.fn(() => {
        this.onstart?.()
      })
      stop = vi.fn(() => {
        this.onend?.()
      })
      abort = vi.fn()
      constructor() {
        latestRec = this
      }
    }
    Object.defineProperty(window, 'SpeechRecognition', {
      configurable: true,
      writable: true,
      value: MockSpeechRecognition,
    })
  }

  function installSpeechSynthesis() {
    speakSpy = vi.fn()
    cancelSpy = vi.fn()
    Object.defineProperty(window, 'speechSynthesis', {
      configurable: true,
      writable: true,
      value: { speak: speakSpy, cancel: cancelSpy },
    })
    class MockUtterance {
      text: string
      lang = ''
      rate = 1
      constructor(text: string) {
        this.text = text
      }
    }
    vi.stubGlobal('SpeechSynthesisUtterance', MockUtterance)
  }

  beforeEach(() => {
    latestRec = null
    installMemoryStorage('localStorage')
    installMemoryStorage('sessionStorage')
    vi.restoreAllMocks()
    vi.spyOn(api, 'listConversations').mockResolvedValue([])
    vi.spyOn(api, 'listOrders').mockResolvedValue([])
    vi.spyOn(api, 'searchRestaurants').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 6,
      has_more: false,
    })
    installSpeechSynthesis()
  })

  afterEach(() => {
    delete (window as unknown as { SpeechRecognition?: unknown }).SpeechRecognition
    delete (window as unknown as { webkitSpeechRecognition?: unknown }).webkitSpeechRecognition
    vi.unstubAllGlobals()
  })

  it('hides the mic button when Web Speech API is unsupported and keeps typing available', () => {
    delete (window as unknown as { SpeechRecognition?: unknown }).SpeechRecognition
    delete (window as unknown as { webkitSpeechRecognition?: unknown }).webkitSpeechRecognition

    render(
      <I18nProvider>
        <GenieChatPage profile={mockProfile} cart={null} onCartUpdated={vi.fn()} onNavigate={vi.fn()} />
      </I18nProvider>,
    )

    expect(screen.queryByTestId('voice-mic-btn')).not.toBeInTheDocument()
    const input = screen.getByLabelText('Message Genie') as HTMLInputElement
    fireEvent.change(input, { target: { value: 'spicy veg under 300' } })
    expect(input.value).toBe('spicy veg under 300')
    expect(screen.getByRole('button', { name: 'Send message' })).not.toBeDisabled()
  })

  it('captures transcript in selected language into input without auto-sending or auto-placing', async () => {
    window.localStorage.setItem('twiggy_genie_lang', 'hi')
    installSpeechRecognition()
    const streamSpy = vi.spyOn(api, 'streamChat')

    render(
      <I18nProvider>
        <GenieChatPage profile={mockProfile} cart={null} onCartUpdated={vi.fn()} onNavigate={vi.fn()} />
      </I18nProvider>,
    )

    const mic = screen.getByTestId('voice-mic-btn')
    fireEvent.click(mic)

    expect(latestRec).not.toBeNull()
    expect(latestRec!.lang).toBe('hi-IN')
    expect(screen.getByTestId('voice-status-banner')).toHaveAttribute('data-voice-status', 'listening')

    act(() => {
      latestRec!.onresult?.({
        results: [{ length: 1, isFinal: true, 0: { transcript: 'yes' } }],
      })
      latestRec!.onend?.()
    })

    const input = screen.getByLabelText('Message Genie') as HTMLInputElement
    expect(input.value).toBe('yes')
    // Must NEVER auto-send or place an order from voice
    expect(streamSpy).not.toHaveBeenCalled()

    // User can edit the transcript before sending
    fireEvent.change(input, { target: { value: 'show my cart' } })
    expect(input.value).toBe('show my cart')
  })

  it('shows permission-denied and error states while keeping typing usable', () => {
    installSpeechRecognition()
    render(
      <I18nProvider>
        <GenieChatPage profile={mockProfile} cart={null} onCartUpdated={vi.fn()} onNavigate={vi.fn()} />
      </I18nProvider>,
    )

    const mic = screen.getByTestId('voice-mic-btn')
    fireEvent.click(mic)
    act(() => {
      latestRec!.onerror?.({ error: 'not-allowed' })
      latestRec!.onend?.()
    })
    const deniedBanner = screen.getByTestId('voice-status-banner')
    expect(deniedBanner).toHaveAttribute('data-voice-status', 'denied')
    expect(deniedBanner.textContent).toMatch(/permission denied/i)

    fireEvent.click(mic)
    act(() => {
      latestRec!.onerror?.({ error: 'no-speech' })
      latestRec!.onend?.()
    })
    const errBanner = screen.getByTestId('voice-status-banner')
    expect(errBanner).toHaveAttribute('data-voice-status', 'error')
    expect(errBanner.textContent).toMatch(/no speech detected/i)

    const input = screen.getByLabelText('Message Genie') as HTMLInputElement
    fireEvent.change(input, { target: { value: 'checkout' } })
    expect(input.value).toBe('checkout')
  })

  it('starts muted by default and speaks replies + order preview only when unmuted', async () => {
    installSpeechRecognition()
    vi.spyOn(api, 'streamChat')
      .mockResolvedValueOnce({
        conversation_id: 'c-voice',
        reply: '**Hello!** Safe options ready.',
        agent_steps: [],
        tool_trace: [],
        preview: null,
        order: null,
        cart: null,
      })
      .mockResolvedValueOnce({
        conversation_id: 'c-voice',
        reply: 'Preview ready. Say yes to confirm.',
        agent_steps: [],
        tool_trace: [],
        preview: mockPreview,
        order: null,
        cart: null,
      })

    render(
      <I18nProvider>
        <GenieChatPage profile={mockProfile} cart={null} onCartUpdated={vi.fn()} onNavigate={vi.fn()} />
      </I18nProvider>,
    )

    const muteBtn = screen.getByTestId('voice-mute-btn')
    expect(muteBtn).toHaveAttribute('aria-pressed', 'true')

    const input = screen.getByLabelText('Message Genie')
    fireEvent.change(input, { target: { value: 'hi' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }))
    await waitFor(() => expect(screen.getByText(/Safe options ready/i)).toBeInTheDocument())
    expect(speakSpy).not.toHaveBeenCalled()

    // Unmute -> next reply with order preview is read aloud
    fireEvent.click(muteBtn)
    expect(muteBtn).toHaveAttribute('aria-pressed', 'false')

    fireEvent.change(input, { target: { value: 'checkout' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }))
    await waitFor(() => expect(speakSpy).toHaveBeenCalledTimes(1))

    const spokenText = speakSpy.mock.calls[0][0].text as string
    expect(spokenText).toContain('Order preview from Tiffin Express')
    expect(spokenText).toContain('372 rupees')
    expect(spokenText).toContain('send yes')

    // Re-muting cancels active speech
    fireEvent.click(muteBtn)
    expect(muteBtn).toHaveAttribute('aria-pressed', 'true')
    expect(cancelSpy).toHaveBeenCalled()
  })

  it('strips markdown cleanly and flags high-value orders in preview speech', () => {
    expect(stripMarkdownForSpeech('**Paneer** `D001` — ₹350 (~25 min)')).toBe('Paneer D001 — rupees 350 (about 25 min)')
    const hv = buildPreviewSpeechText({ ...mockPreview, total_amount: 2430, high_value_required: true })
    expect(hv).toContain('exceeds 2,000 rupees')
  })
})
