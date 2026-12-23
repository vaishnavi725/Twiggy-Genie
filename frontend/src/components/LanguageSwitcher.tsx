import { Globe } from 'lucide-react'
import { SUPPORTED_LOCALES, useI18n, type LocaleCode } from '../i18n'

interface Props {
  variant?: 'light' | 'dark'
  className?: string
}

export function LanguageSwitcher({ variant = 'dark', className = '' }: Props) {
  const { locale, setLocale, t } = useI18n()

  const shellClass =
    variant === 'light'
      ? 'border-[#E5D3C4] bg-white text-[#1F1A17] shadow-sm'
      : 'border-steel bg-canvas text-bone'

  return (
    <label
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-2 py-1 text-[11px] font-medium ${shellClass} ${className}`}
    >
      <Globe className="h-3.5 w-3.5 shrink-0 text-molten" aria-hidden="true" />
      <select
        data-testid="language-switcher"
        aria-label={t('languageLabel')}
        value={locale}
        onChange={(e) => setLocale(e.target.value as LocaleCode)}
        className="max-w-[78px] cursor-pointer bg-transparent text-[11px] font-semibold outline-none sm:max-w-none"
      >
        {SUPPORTED_LOCALES.map((opt) => (
          <option key={opt.code} value={opt.code} className="bg-surface text-bone">
            {opt.nativeLabel}
          </option>
        ))}
      </select>
    </label>
  )
}
