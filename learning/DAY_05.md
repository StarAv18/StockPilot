# Day 5 · From data to an exportable decision

The release journey starts at Data. Load the synthetic demo or upload sales and operating inputs. Forecasts displays daily uncertainty and held-out metrics when the artifact matches the input hash. Replenishment takes a budget and receiving capacity and returns a searchable order table. Scenario Lab compares base and stress conditions with a common seed. Benchmark compares the two policies on a forecast path set or on the final 28 days of observed sales.

[`Inventory.tsx`](../frontend/src/pages/Inventory.tsx) owns form and result state. It sends typed requests through [the workspace client](../frontend/src/api/workspaces.ts). A loading state blocks duplicate submissions, a request timeout bounds the wait, and changing workspace cancels the outstanding request and clears its display. Each result shows the saved configuration. Input edits take effect on the next submission.

The [workspace API](../backend/app/api/workspaces.py) stores at most eight runs with the same expiry and ownership as their input workspace. An export resolves a run inside that workspace. The CSV includes result provenance, seed, time range or origin, and the reported decisions or metrics. Formula-like string cells are escaped. The Overview uses the most recent plan and policy comparison, and a separate forecast visual for the initial series.

The browser journey checks forecast, plan, filtering, scenario, historical benchmark, CSV contents, a second browser session's denied export, and mobile width. The tables scroll within their panels at narrow widths. [Desktop replenishment](../docs/screenshots/replenishment.png) · [Mobile benchmark](../docs/screenshots/benchmark-mobile.png)
