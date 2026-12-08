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

## Day 3 gate

- Implemented the 7-, 14- and 28-day workspace forecast API and Forecasts page. The chart shows historical units, P50 and the P10–P90 band. The evaluation table shows aggregate and selected lead metrics from the matching offline artifact.
- Trained two offline bundles. The seeded demo is used for the app, and the authorized 20-series M5 evaluation is local. Both holdouts contain 8,120 origin/lead targets. Demo LightGBM P50 MAE was 3.051 units, versus 3.667 seasonal naive and 3.828 moving average. M5 MAE was 0.670, versus 0.952 and 0.808. Empirical coverage was 72.9% and 90.3%, respectively, for nominal 80% intervals.
- Backend pytest passed 40 checks, frontend Vitest passed three, the TypeScript/production build passed, and six Playwright checks passed with the fallback configuration. The focused browser check also passed against the real LightGBM artifact and captured desktop and 390-pixel mobile screenshots.
- The Cloud CA Docker build passed. With a read-only synthetic artifact mounted, the container returned 200 from /health and /ready, served the Forecasts SPA route, and returned all 28 LightGBM forecast leads and held-out metrics.
- Uploaded histories use seasonal naive with empirical residuals or receive an insufficient-history error. The current gate was verified locally. No Day 3 hosted CI or Render deployment was run.
- [Evaluation methodology and reproduction](learning/DAY_03.md) · [Desktop](docs/screenshots/day-03-forecast-desktop.png) · [Mobile](docs/screenshots/day-03-forecast-mobile.png)

### Day 3 model revision

- Promoted `direct-quantile-v2` for the synthetic demo. On the existing 8,120-target holdout, P50 MAE fell from 3.051 to 2.909 and mean pinball loss from 1.007 to 0.937. Coverage moved from 72.9% to 80.8%. The 28-day lead had slightly higher MAE on 20 targets.
- Retained `direct-quantile-v1` for M5. The v2 comparison increased held-out MAE from 0.670 to 0.694 and coverage from 90.3% to 91.1%, moving farther from the nominal 80%.
- Verified 41 backend tests, three frontend unit tests, the production build, six browser checks, and the dedicated browser check against the calibrated demo artifact. Captures were regenerated with v2. CI now trains the synthetic model before the browser suite.
- [Evaluation and reproduction notes](learning/DAY_03.md#model-revision--weekday-history-and-interval-adjustment)

## Release candidate · Days 4–7

| Check | Result |
| --- | --- |
| Locked backend pytest suite | 48 passed |
| Frontend Vitest and TypeScript/Vite production build | 3 passed, build passed |
| Chromium suite against the built Docker image | 7 passed |
| Release container health and model readiness | HTTP 200 for both |
| Default synthetic replenishment plan | CP-SAT OPTIMAL, 792 units, USD 10,000 purchase outlay, 2,686 receiving volume |
| Default synthetic prospective benchmark | 8 matched paths × 28 days × 20 series. Proposed operating cost 2.15% lower, mean fill rate 46.7% versus 47.6% |
| Container smoke timings | Plan 0.35 seconds, two-policy benchmark 0.78 seconds, export 0.004 seconds |
| Container size and measured memory | Image 547,239,168 bytes. Uvicorn process peak RSS 161,948 KiB during the local smoke run |
| Development proxy and origin checks | Vite same-origin demo creation succeeded. Cross-origin POST returned HTTP 403 |
| GitHub Actions and public deployment | Pending public release authorization and hosted verification |

The browser run covered demo data, artifact-backed Forecasts, Replenishment, Scenario Lab, Benchmark, export contents, session isolation, and a 390-pixel mobile viewport. Final reports distinguish the constrained order-batch limit from actual arrival-day capacity and empirical service estimates from guarantees.

The existing Render endpoint responded to a read-only `/health` probe. This candidate has separate build, runtime and browser evidence. [Existing service](https://stockpilot-awxy.onrender.com)

- [Desktop replenishment](docs/screenshots/replenishment.png)
- [Mobile benchmark](docs/screenshots/benchmark-mobile.png)
- [Reproduction and demonstration](learning/DAY_07.md)

### Release preflight

The reusable HTTP smoke test passed against the local release candidate and is wired into Docker CI. It verifies the real forecast, hard purchase constraints, and both policies in the CSV export. Public `main` was at `cce94dd`; ancestry confirms that publication can use a fast-forward. Git tracks no files under `data/raw` or `data/processed`. The existing Render readiness probe timed out after 12 seconds. Hosted verification remains pending.

### GitHub release

Public `main` advanced to `3b6f83b`. Hosted CI passed, including the Docker release smoke. Render still reported the older build's readiness response. Deployment and public end-to-end verification await access to the existing Render service. [Hosted CI](https://github.com/StarAv18/StockPilot/actions/runs/48072949976)

### Interface refresh and demo v3

The overview now highlights the next workspace action, the mobile layout retains the creator credit, and page controls, status indicators, tables and chart spacing share a revised visual treatment. Updated captures use synthetic data only. The v3 demo reduced holdout P50 MAE from 2.909 to 2.785 and mean pinball loss from 0.937 to 0.880. Across three unseen synthetic seeds, mean P50 MAE decreased from 2.942 to 2.816. Demo interval coverage decreased from 80.8% to 78.5%. M5 retains v1. [Evaluation notes](learning/DAY_03.md#v3--synthetic-training-augmentation)
