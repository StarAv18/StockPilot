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
