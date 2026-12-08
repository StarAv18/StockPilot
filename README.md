# StockPilot

Predict demand. Quantify risk. Optimise inventory.

The data milestone adds seeded demo sales, validated CSV workspaces and historical charts. Forecasting and inventory calculations are scheduled for later milestones. See [project status](PROJECT_STATE.md), [handoff](HANDOFF.md), and the [Day 1 learning chapter](learning/DAY_01.md).

## Run locally

Install Python 3.11 via uv and use Node 24.

```sh
(cd frontend && npm ci && npm run build)
cd backend
uv sync --locked
STOCKPILOT_DIST=../frontend/dist uv run uvicorn app.main:app --host 0.0.0.0 --port 8100
```

Open http://localhost:8100. GET /health returns HTTP 200. GET /ready returns HTTP 503 while forecast artifacts are unavailable. Start Vite with `npm run dev` from frontend for hot reload, keeping Uvicorn on 8100.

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
