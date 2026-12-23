/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // Obsidian & Saffron industrial color system
        canvas: '#0E1012',
        surface: {
          DEFAULT: '#171A1F',
          raised: '#1E2229',
        },
        steel: '#2A2F38',
        bone: {
          DEFAULT: '#F2F4F7',
          muted: '#B3BAC5',
          dim: '#7A8392',
        },
        molten: {
          DEFAULT: '#FF5C1A',
          dark: '#D9460B',
          soft: 'rgba(255, 92, 26, 0.14)',
        },
        emeraldv: {
          DEFAULT: '#00D084',
          soft: 'rgba(0, 208, 132, 0.14)',
        },
        hazard: {
          DEFAULT: '#FFB020',
          soft: 'rgba(255, 176, 32, 0.14)',
        },
        crimsonv: {
          DEFAULT: '#FF3B5C',
          soft: 'rgba(255, 59, 92, 0.14)',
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
        core: '0 24px 60px -24px rgba(255, 92, 26, 0.25), 0 0 0 1px rgba(42, 47, 56, 0.9)',
        panel: '0 8px 30px -16px rgba(0, 0, 0, 0.65)',
        emeraldglow: '0 0 16px -4px rgba(0, 208, 132, 0.5)',
      },
    },
  },
  plugins: [],
}
