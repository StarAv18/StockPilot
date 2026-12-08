# StockPilot product requirements

StockPilot helps small-retailer inventory planners translate historical sales and operating assumptions into calibrated forecasts, feasible replenishment and repeatable cost and service comparisons.

The release journey starts with a labeled demo or validated CSV, moves through a forecast and a constrained plan, and ends with comparison, stress testing and CSV export. The seven routes are Overview, Data, Forecasts, Replenishment, Scenario Lab, Benchmark and Methodology. Track source provenance and show meaningful empty, loading and error states. Uploaded workspaces expire and are isolated by session ownership.

P0 includes React and FastAPI, a seasonal baseline and pooled quantile LightGBM, seeded demand paths, CP-SAT allocation, simulation, tests, a single Docker deployment, and a reproducibility handbook. Historical sales can be censored by stockouts. Display simulated results with their conditions, units and horizon. Optional transfers and read-only copilot follow the P0 gate. Billing, ERP integration and automated ordering are outside MVP scope.

Day 1 accepts the responsive shell, same-origin status API, SPA serving, local checks and deployment setup. See SPRINT_PLAN.md for the subsequent release gates.
