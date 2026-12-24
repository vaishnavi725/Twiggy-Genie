/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // Warm porcelain & tangerine food-delivery identity for Twiggy Genie
        canvas: '#FFFBF5',
        surface: {
          DEFAULT: '#FFFFFF',
          raised: '#F5EFE6',
        },
        steel: '#E7DDD0',
        bone: {
          DEFAULT: '#1F1812',
          muted: '#5C5046',
          dim: '#837568',
        },
        molten: {
          DEFAULT: '#EA580C',
          dark: '#C2410C',
          soft: '#FFF1E6',
        },
        emeraldv: {
          DEFAULT: '#15803D',
          soft: '#ECFDF3',
        },
        hazard: {
          DEFAULT: '#B45309',
          soft: '#FFFBEB',
        },
        crimsonv: {
          DEFAULT: '#BE123C',
          soft: '#FFF1F2',
        },
      },
      fontFamily: {
        display: [
          '"Space Grotesk"',
          '"Noto Sans Devanagari"',
          '"Noto Sans Kannada"',
          '"Noto Sans Tamil"',
          '"Noto Sans Telugu"',
          'system-ui',
          'sans-serif',
        ],
        sans: [
          '"Plus Jakarta Sans"',
          '"Noto Sans Devanagari"',
          '"Noto Sans Kannada"',
          '"Noto Sans Tamil"',
          '"Noto Sans Telugu"',
          'system-ui',
          '-apple-system',
          'sans-serif',
        ],
        mono: [
          '"JetBrains Mono"',
          '"Noto Sans Devanagari"',
          '"Noto Sans Kannada"',
          '"Noto Sans Tamil"',
          '"Noto Sans Telugu"',
          'ui-monospace',
          'SFMono-Regular',
          'monospace',
        ],
      },
      boxShadow: {
        core: '0 18px 40px -20px rgba(234, 88, 12, 0.35), 0 0 0 1px rgba(231, 221, 208, 0.9)',
        panel: '0 8px 24px -14px rgba(31, 24, 18, 0.14), 0 1px 2px rgba(31, 24, 18, 0.04)',
        emeraldglow: '0 6px 18px -10px rgba(21, 128, 61, 0.35)',
        fab: '0 12px 28px -8px rgba(234, 88, 12, 0.5)',
      },
    },
  },
  plugins: [],
}
