import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { en, type TranslationDict, type TranslationKey } from './locales/en'
import { hi } from './locales/hi'
import { kn } from './locales/kn'
import { ta } from './locales/ta'
import { te } from './locales/te'
import { mr } from './locales/mr'

export type LocaleCode = 'en' | 'hi' | 'kn' | 'ta' | 'te' | 'mr'

export interface LocaleOption {
  code: LocaleCode
  nativeLabel: string
  englishName: string
}

/** Only languages that have passed all 7 end-to-end tests are enabled here. */
export const SUPPORTED_LOCALES: LocaleOption[] = [
  { code: 'en', nativeLabel: 'English', englishName: 'English' },
  { code: 'hi', nativeLabel: 'हिन्दी', englishName: 'Hindi' },
  { code: 'kn', nativeLabel: 'ಕನ್ನಡ', englishName: 'Kannada' },
  { code: 'ta', nativeLabel: 'தமிழ்', englishName: 'Tamil' },
  { code: 'te', nativeLabel: 'తెలుగు', englishName: 'Telugu' },
  { code: 'mr', nativeLabel: 'मराठी', englishName: 'Marathi' },
]

const DICTIONARIES: Record<LocaleCode, Partial<TranslationDict>> = {
  en,
  hi,
  kn,
  ta,
  te,
  mr,
}

const STORAGE_KEY = 'twiggy_genie_lang'

function isSupported(code: string | null | undefined): code is LocaleCode {
  return Boolean(code && SUPPORTED_LOCALES.some((l) => l.code === code))
}

function readInitialLocale(): LocaleCode {
  if (typeof window === 'undefined') return 'en'
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (isSupported(saved)) return saved
  } catch {
    // ignore storage errors
  }
  return 'en'
}

interface I18nContextValue {
  locale: LocaleCode
  setLocale: (code: LocaleCode) => void
  t: (key: TranslationKey, vars?: Record<string, string | number>) => string
}

const I18nContext = createContext<I18nContextValue>({
  locale: 'en',
  setLocale: () => {},
  t: (key, vars) => interpolate(en[key], vars),
})

function interpolate(template: string, vars?: Record<string, string | number>): string {
  if (!vars) return template
  return template.replace(/\{(\w+)\}/g, (_, k) => String(vars[k] ?? `{${k}}`))
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<LocaleCode>(readInitialLocale)

  const setLocale = (code: LocaleCode) => {
    const next = isSupported(code) ? code : 'en'
    setLocaleState(next)
    try {
      window.localStorage.setItem(STORAGE_KEY, next)
    } catch {
      // ignore storage errors
    }
  }

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.lang = locale
    }
  }, [locale])

  const t = (key: TranslationKey, vars?: Record<string, string | number>) => {
    const dict = DICTIONARIES[locale] || en
    const raw = dict[key] ?? en[key] ?? key
    return interpolate(raw, vars)
  }

  return <I18nContext.Provider value={{ locale, setLocale, t }}>{children}</I18nContext.Provider>
}

export function useI18n(): I18nContextValue {
  return useContext(I18nContext)
}
