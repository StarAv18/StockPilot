# StockPilot architecture

## Implemented on Day 1

React and TypeScript render seven routes using Vite, Tailwind CSS and local Inter. Browser navigation uses ordinary links and native dialog behavior for the mobile drawer. FastAPI exposes root and versioned health/readiness routes. In development Vite proxies /api to Uvicorn. The production image uses Node to build the assets, then serves them through one Python 3.11 worker running as an unprivileged user.

```mermaid
flowchart LR
    B[Browser] -->|Page and assets| F[FastAPI]
    B -->|Same-origin status JSON| F
    F --> S[Pydantic status schemas]
    F --> D[Vite build]
```

FastAPI registers API endpoints first. The final GET route serves files under the configured build directory and only falls back to index.html for application routes. Unknown API and asset paths return JSON 404 with request identifiers.

## Subsequent milestones

Keep schema validation and session ownership at the API boundary. Route validated data through pure forecasting, inventory, optimisation and simulation functions. Load approved offline artifacts read-only. Store uploaded workspaces ephemerally with session ownership, TTL and compute caps. Retain source, input hash, version, seed, units and timestamp on outputs. Train and score on chronological splits, then construct joint protection-period demands from residual blocks. Apply equivalent constraints and common demand paths to the policies under comparison.

## Implemented on Day 2

The workspace routes parse bounded multipart requests and validate canonical sales and optional operations before mutating in-memory state. Session ownership combines an unguessable workspace ID with an independent HttpOnly SameSite cookie. The store caps total rows and workspace count, evicts expired records, and swaps an active workspace only when replacement succeeds. Reads return source and validation summaries and bounded pages of historical sales. Production access logging is disabled so upload-series query strings do not appear in Uvicorn access logs.

The Data and Overview routes share a historical chart. Missing observations produce gaps at their actual calendar positions. The chart library loads when history is available. M5 preprocessing runs locally, and the public demo uses deterministically simulated data.

## Implemented on Day 3

The offline trainer sends chronological sales windows and direct-lead features to three LightGBM quantile models, compares them against two baselines, and writes metrics and model provenance beside the serialized trees in a local JSON bundle. The runtime loads a configured artifact once. Session ownership and the source/hash match guard forecasts. Uploaded or unmatched histories fall back to seasonal naive with empirical residual intervals. The Forecasts page fetches recent observations and the requested leads in parallel.

The demo uses the v2 forecast artifact, which adds target-weekday and intermittency features and an interval adjustment estimated during validation. The runtime selects the feature layout from the version stored in the bundle. Existing v1 artifacts remain loadable, and uploaded workspaces continue to use the seasonal fallback.

## Inventory workflows and release

The session-owned workspace routes call the pure demand and replay routines through a bounded worker. CP-SAT chooses a purchase allocation from protection-demand samples. Benchmark and Scenario Lab use dated receipts and common demand paths, with a shared feasible allocator for the two replay policies. Results are immutable run snapshots retained in the session workspace, with at most eight recent runs. The workspace ID and session cookie gate both dashboard data and CSV export. The production image trains the synthetic artifact at build time and serves it read-only. M5 inputs and derived artifacts stay outside the image.
