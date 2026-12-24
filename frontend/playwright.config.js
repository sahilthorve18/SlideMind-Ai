import { defineConfig, devices } from '@playwright/test'

const python = process.env.PYTHON || 'python'

export default defineConfig({
  testDir: 'e2e',
  workers: 2,
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: 'list',
  use: {
    baseURL: 'http://localhost:4173',
    channel: 'chrome', // the Chrome already on this computer (GitHub's machines have it too)
    trace: 'retain-on-failure',
    contextOptions: { reducedMotion: 'reduce' }, // no moving background: test machines draw it without a graphics card
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1280, height: 800 } } },
    { name: 'phone', use: { ...devices['Pixel 7'], channel: 'chrome' } },
  ],
  // Tests the production build: run "npm run build" first
  webServer: [
    { command: `${python} e2e/server.py`, url: 'http://127.0.0.1:5000/api/health', timeout: 60_000 },
    { command: 'npx vite preview --port 4173 --strictPort', url: 'http://localhost:4173', timeout: 30_000 },
  ],
})
