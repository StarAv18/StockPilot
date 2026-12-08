# Day 1 · From browser to live API

A planner needs to know when input data or a calculation is unavailable. The first slice proves that the app can report these conditions without populating charts or KPIs with fabricated values.

## Execution trace

```mermaid
sequenceDiagram
    participant U as Planner
    participant R as React
    participant F as FastAPI
    U->>R: Open Overview
    par Health
        R->>F: GET /api/v1/health
        F-->>R: 200 with version
    and Readiness
        R->>F: GET /api/v1/ready
        F-->>R: 503, forecast artifacts unavailable
    end
    R-->>U: API connected and empty metrics
```

The effect in [main.tsx](../frontend/src/main.tsx#L18) starts both checks through [readStatus](../frontend/src/api/status.ts). The Python [status schemas](../backend/app/schemas/status.py) serialize the responses registered in [create_app](../backend/app/main.py#L13). The client checks the response shape, updates the live region and exposes a retry on transport or server failure. A native modal dialog gives mobile users Escape dismissal and focus restoration.

## Worked example

Suppose a later workspace has 30 units on hand at 2 USD per unit and 10 units on hand at 5 USD per unit. Inventory value is the sum of quantity times purchase cost, or 110 USD. That example is tutorial data. Day 1 has no workspace inputs, so the value displays as “Not calculated.”

## Tradeoffs and tests

A single HTTP origin simplifies local and deployed request paths. A separate frontend service would provide independent scaling and require additional routing and configuration. The Dockerfile separates the Node build toolchain from the Python runtime.

Pytest verified 16 route, status and asset cases. Vitest verified three client cases. Playwright verified three real browser cases covering routing, mobile keyboard behavior and network recovery. See the [project status](../PROJECT_STATE.md) for the exact commands.

**Interview question.** Why does the app show “API connected” when /ready returns 503? The process responded and gave the expected typed response. The forecast dependency is absent.

**Exercise.** Inspect /api/v1/health in browser DevTools. Find the request identifier and compare it to the body and header of a request to /api/v1/missing. Replay a failed liveness request and confirm that Retry restores the live status.

Sources [FastAPI](https://fastapi.tiangolo.com/), [Vite](https://vite.dev/), [Playwright](https://playwright.dev/).
