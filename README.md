# StockPilot

Predict demand. Quantify risk. Optimise inventory.

**[Open the live StockPilot app](https://stockpilot-awxy.onrender.com/)** · [Download the walkthrough (MP4, 1:13)](https://raw.githubusercontent.com/StarAv18/StockPilot/main/docs/stockpilot-demo.mp4)

Go to **Data → Load demo** to explore demand forecasts, replenishment plans, and inventory scenarios with sample data. The demo requires no account or API key.

For implementation details and evaluation results, see the [project status](PROJECT_STATE.md) and [learning handbook](learning/MASTER_HANDBOOK.md).

## Run locally

Install Python 3.11 via uv and use Node 24.

```sh
(cd frontend && npm ci && npm run build)
cd backend
uv sync --locked
STOCKPILOT_DIST=../frontend/dist uv run uvicorn app.main:app --host 0.0.0.0 --port 8100
```

Open http://localhost:8100. GET /health returns HTTP 200. GET /ready returns HTTP 503 without a configured forecast artifact. Start Vite with `npm run dev` from frontend for hot reload, keeping Uvicorn on 8100.

## Verify

```sh
(cd backend && uv sync --locked && uv run python -m pytest)
(cd frontend && npm ci && npm run test && npm run build && npx playwright install chromium && npx playwright test)
docker build -t stockpilot .
docker run --rm -p 8000:8000 stockpilot
```

Use `PLAYWRIGHT_CHROMIUM_EXECUTABLE` for an installed system Chromium. Set `CAPTURE_SCREENSHOTS=1` to refresh the captures. The mobile screenshot shows the entire scrollable page from a 390×844 viewport.

## Screenshots

| Desktop, 1440×900 | Mobile, 390×844 viewport |
| --- | --- |
| ![Desktop overview](docs/screenshots/desktop.png) | ![Mobile overview](docs/screenshots/mobile.png) |

## Deployment

The provided Render Blueprint expects a connected repository and deploys one Docker web service using /health as the liveness check. See project state for verified deployment status.

On the selected Cloud executor the Docker build used the host CA trust bundle as a build secret. If the executor requires its session proxy CA, run this variant from the repository root.

```sh
mkdir -p /workspace/work
sed -e 's|^RUN npm ci$|RUN --mount=type=secret,id=proxy_ca,required=true NODE_EXTRA_CA_CERTS=/run/secrets/proxy_ca npm ci|' \
    -e 's|^RUN pip install|RUN --mount=type=secret,id=proxy_ca,required=true PIP_CERT=/run/secrets/proxy_ca pip install|' \
    Dockerfile > /workspace/work/StockPilot.Dockerfile
docker --host unix:///var/run/docker.sock build \
    -f /workspace/work/StockPilot.Dockerfile \
    --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t stockpilot .
docker --host unix:///var/run/docker.sock run --rm -p 3000:8000 stockpilot
```

## Data milestone

Open **Data** and choose **Load demo** or upload a sales CSV and optional operations CSV. The [data dictionary](data/README.md) documents both schemas, the synthetic generator and local M5 preprocessing. Workspaces expire after one hour and are scoped to the browser session.

[Day 2 desktop screenshot](docs/screenshots/day-02-data-desktop.png) · [Day 2 mobile screenshot](docs/screenshots/day-02-data-mobile.png) · [Day 2 learning chapter](learning/DAY_02.md)

## Forecasting milestone

With Python 3.11 and the locked backend dependencies installed, train the seeded demo model offline. The default synthetic demo trains v3 on eight seeded trajectories. It uses same-weekday history and intermittency features and calibrates prediction intervals on the seed-specific validation windows. Include `--model-version direct-quantile-v2` to reproduce the previous demo model. Set the artifact path before starting the API:

```sh
cd backend
uv run --locked python -m app.forecasting.training --output ../data/processed/forecast/demo.json
STOCKPILOT_FORECAST_ARTIFACT=../data/processed/forecast/demo.json \
  STOCKPILOT_DIST=../frontend/dist uv run --locked uvicorn app.main:app --host 0.0.0.0 --port 8100
```

Load the demo on Data, then open Forecasts and select a SKU/location and a 7-, 14-, or 28-day horizon. The API applies the configured LightGBM artifact to the matching demo input hash. With no matching artifact, the API uses seasonal naive with empirical intervals when history permits. The readiness endpoint returns 200 with a loaded offline artifact and 503 without one. Use /health for the platform liveness probe.

For authorized local M5 evaluation after preprocessing, add `--sales ../data/processed/m5/m5_sales.csv` and use a separate output such as `../data/processed/forecast/m5.json`. The M5 workflow defaults to v1, which had lower holdout error on the authorized sample. Set `--model-version direct-quantile-v2` to reproduce the M5 comparison. Keep M5 data and artifacts local. The JSON bundle contains the LightGBM model texts, model card and per-lead metrics. The [Day 3 chapter](learning/DAY_03.md) documents the split, results and limitations.

## Inventory workflow

1. Load the synthetic demo or upload sales and an operations CSV.
2. Review the 7-, 14-, or 28-day forecast.
3. Enter your per-review purchase budget and receiving volume. Solve and inspect the projected service, constraint use and order quantities.
4. Compare base and stress conditions in Scenario Lab. Run a matched policy comparison in Benchmark and export any completed run as CSV.

Use sample or non-confidential data. Sessions and runs expire after one hour and reset on service restart. Operational inputs are required for a plan. The model supports protection periods up to 28 days. Receiving volume is an order-batch limit. Dated receiving breaches are reported separately. Operating cost excludes purchase outlay.

```sh
docker build -t stockpilot .
docker run --rm -p 8000:8000 stockpilot
```

This image includes a synthetic forecast artifact. `/health` and `/ready` both return 200 after startup. The local backend without a configured artifact still supports seasonal forecasting and returns 503 from `/ready`. Follow the [learning handbook](learning/MASTER_HANDBOOK.md) for the equations, test evidence, and demonstration.
