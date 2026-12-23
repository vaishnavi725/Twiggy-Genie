import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import { I18nProvider, SUPPORTED_LOCALES, useI18n } from './i18n'
import { LanguageSwitcher } from './components/LanguageSwitcher'
import { en } from './i18n/locales/en'
import { hi } from './i18n/locales/hi'
import { kn } from './i18n/locales/kn'
import { ta } from './i18n/locales/ta'
import { te } from './i18n/locales/te'
import { mr } from './i18n/locales/mr'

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
  return mock
}

function Probe() {
  const { locale, t } = useI18n()
  return (
    <div>
      <LanguageSwitcher />
      <span data-testid="locale-code">{locale}</span>
      <span data-testid="probe-title">{t('welcomeBack')}</span>
    </div>
  )
}

describe('i18n 6-language completeness & switcher', () => {
  beforeEach(() => {
    installMemoryStorage()
  })

  it('has all 6 verified languages enabled in the switcher', () => {
    expect(SUPPORTED_LOCALES.map((l) => l.code)).toEqual(['en', 'hi', 'kn', 'ta', 'te', 'mr'])
  })

  it('every locale file provides 100% of keys from en.ts', () => {
    const expectedKeys = Object.keys(en).sort()
    for (const [code, dict] of Object.entries({ hi, kn, ta, te, mr })) {
      expect(Object.keys(dict).sort(), `Missing keys in ${code}.ts`).toEqual(expectedKeys)
    }
  })

  it('persists selected language in localStorage and updates <html lang>', () => {
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    )
    const select = screen.getByTestId('language-switcher') as HTMLSelectElement
    fireEvent.change(select, { target: { value: 'kn' } })
    expect(screen.getByTestId('locale-code').textContent).toBe('kn')
    expect(screen.getByTestId('probe-title').textContent).toBe(kn.welcomeBack)
    expect(window.localStorage.getItem('twiggy_genie_lang')).toBe('kn')
    expect(document.documentElement.lang).toBe('kn')
  })
})
