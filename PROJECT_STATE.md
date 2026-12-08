# Project state

## Day 1 gate

Implemented a seven-route responsive React shell, live typed health/readiness requests, real API loading/error/retry behavior, empty-state KPI cards, same-origin SPA serving, a multi-stage Docker build, a Render Blueprint and a GitHub Actions workflow. No model metrics were generated.

| Command | Result |
| --- | --- |
| `cd backend && uv sync --locked && uv run python -m pytest` | 16 passed on Python 3.11.18 |
| `cd frontend && npm ci && npm run test` | Clean dependency install, 3 Vitest checks passed |
| `cd frontend && npm run build` | TypeScript check and Vite production build passed |
| `cd frontend && CAPTURE_SCREENSHOTS=1 PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium npm run e2e` | 3 checks passed with a real backend. Desktop and mobile captures inspected |

Live status returns HTTP 200 and version 0.1.0. Readiness returns HTTP 503 until forecast artifacts become available. Browser tests confirmed direct links and all seven sidebar destinations, native mobile drawer keyboard interaction and no horizontal overflow at 390px, API failure and retry, and a JSON 404 for missing API routes.

Data demo, CSV validation, forecast training and evaluation, optimisation, simulation, comparison and export are later milestones per SPRINT_PLAN.md.

## Runtime evidence

- Vite development proxy served the app and forwarded health (200) and readiness (503).
- Docker built with the Cloud CA secret variant documented in README.md. Image `sha256:1256f7fe2360fb99c083ef74fb192ff3270f29304d8b75e15ba50b28c6cb107a` reported 146,754,159 bytes. The standard build initially failed under the Cloud proxy. See DEBUGGING_LOG.md.
- `docker run -d --rm --name stockpilot-preview -p 3000:8000 stockpilot` served the built UI and healthy API. `curl` verified /health (200), /ready (503) and /forecasts (200 with the application title). The first probe raced startup and succeeded on retry.
- `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000 PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium npx playwright test` passed all three checks against the running container in 4.9 seconds.
- Port 3000 is mapped to this workspace's owner-only Cloud preview.

## Hosted verification

- Source repository [StarAv18/StockPilot](https://github.com/StarAv18/StockPilot). See [GitHub Actions](https://github.com/StarAv18/StockPilot/actions) for the exact status and logs of each commit.
- The first Render deployment reached live on the Free plan at [stockpilot-awxy.onrender.com](https://stockpilot-awxy.onrender.com). The deployed commit was `1651cf8fabf8fe61faf07dab2c36369cc099b57a` and public GET /health returned HTTP 200 with version 0.1.0.
- The existing Render service uses an HTTP platform probe at /health through the manually synced Blueprint. Deployment commit `201a281` reached live and passed the public probe.
- Render Free can spin down when idle and has ephemeral storage. The application may take longer to respond on a cold start.

## Day 2 gate

- Day 1 entry checks passed. GitHub Actions run 48033376852 succeeded and the Render service had `/health` configured with a public 200 response.
- The demo is explicitly synthetic. Seed 42 yields 3,600 observations for 20 series, 10 SKUs and two locations, with 180 consecutive days per series and 20 simulated operating-input rows. M5 remains gated by Kaggle credential and terms acceptance. Its local conversion was checked with reproducible fixtures, including missing prices and duplicate price-key rejection.
- Canonical upload validation now covers sales and optional operations. Failed uploads retain the previous workspace. The Data and Overview pages render real historical observations by SKU and location. Workspace summaries show source, coverage and validation counts. A session cookie and workspace ID gate every read and delete.
- `cd backend && uv run --locked python -m pytest` passed 34 checks. `cd frontend && npm ci && npm run test && npm run build` passed all three unit checks and built the production assets.
- `cd frontend && CAPTURE_SCREENSHOTS=1 PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium npx playwright test` passed all five browser checks, including a second browser context's denied access, malformed replacement, template download, navigation, refresh, reset and mobile width.
- Forecast artifacts remain unavailable. Day 3 is the next gated milestone.
