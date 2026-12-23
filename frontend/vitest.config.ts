import { fileURLToPath } from 'node:url'
import { dirname } from 'node:path'
import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

const __dirname = dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  root: __dirname,
  plugins: [react()],
  server: {
    fs: {
      strict: true,
      allow: [__dirname],
    },
  },
  test: {
    root: __dirname,
    environment: 'jsdom',
    globals: true,
    include: ['src/**/*.test.{ts,tsx,mjs}'],
    exclude: ['node_modules', 'dist', 'e2e'],
  },
})
