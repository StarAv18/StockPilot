import { defineConfig } from '@playwright/test';

const external = process.env.PLAYWRIGHT_BASE_URL;
export default defineConfig({
  testDir: './tests/browser',
  use: {
    baseURL: external || 'http://127.0.0.1:8101',
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE },
  },
  webServer: external ? undefined : {
    command: 'cd ../backend && STOCKPILOT_DIST=../frontend/dist uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8101',
    url: 'http://127.0.0.1:8101/health',
  },
});
