import { defineConfig } from '@playwright/test'

const baseURL = process.env.ANTHROPOS_E2E_BASE_URL ?? 'http://127.0.0.1:18080'

export default defineConfig({
  testDir: './e2e',
  testMatch: ['production.spec.ts', 'acceptance.spec.ts', 'genealogia.spec.ts'],
  timeout: 120_000,
  use: {
    baseURL,
    trace: 'on-first-retry',
  },
})