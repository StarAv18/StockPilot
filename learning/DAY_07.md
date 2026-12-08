# Day 7 · Release and demonstration

The Docker image builds the TypeScript frontend and installs the pinned Python dependencies with hashes. It trains only the seeded synthetic model during image build and serves the read-only artifact from the runtime filesystem. The service runs as an unprivileged user with one Uvicorn worker. Render uses the free Docker service and probes `/health`. The readiness endpoint checks that the forecast artifact loaded.

## Five-minute demonstration

| Time | Demonstrate |
| --- | --- |
| 0:00 | Load the synthetic demo and check source, dates and operating inputs. |
| 0:45 | Select a SKU, change the forecast horizon, and read interval coverage and MAE. |
| 1:30 | Solve a constrained order plan. Reduce the budget and inspect the service gap and solver status. |
| 2:30 | Apply a demand increase with the same seed. Compare stock trajectories and separate operating costs from purchase outlay. |
| 3:30 | Run the common-path benchmark. Explain any cost and service tradeoff and download the CSV. |
| 4:30 | Review the known limits on Methodology. Reproduce the run with the model version, seed, and configuration. |

## Design review questions

- **Why use direct horizons?** Each lead is predicted from one origin's available features. This avoids feeding later observed sales back into a multi-step forecast.
- **How do you size safety stock?** Take the service quantile of simulated cumulative protection demand and subtract expected protection demand, floored at zero.
- **Why do fill rate and cycle service differ?** Fill rate weights missing units. Cycle service counts complete review intervals with no shortage.
- **What does CP-SAT optimize?** A bounded stochastic shortage and excess proxy, plus ordering charges, subject to budget and order-batch receiving volume.
- **Why can a cheaper policy serve fewer units?** The objective weighs item-specific lost-sales and operating costs. The benchmark reports both outcomes.
- **What survives a cold start?** The built demo model and static references are available. Uploads, sessions and results are ephemeral and expire or disappear on restart.

## References

- [Forecasting: Principles and Practice](https://otexts.com/fpp3/)
- [LightGBM documentation](https://lightgbm.readthedocs.io/)
- [OR-Tools CP-SAT](https://developers.google.com/optimization/cp/cp_solver)
- [M5 competition data and rules](https://www.kaggle.com/competitions/m5-forecasting-uncertainty/rules)
- [Render Free service limits](https://render.com/docs/free)

See [README](../README.md) for commands and [release evidence](../PROJECT_STATE.md) for test outcomes, model revision and deployment status.

## Release preflight

The [release smoke script](../scripts/smoke_release.py) checks a running deployment from a fresh cookie session. It requires a loaded v2 artifact and a valid 28-day demo forecast, checks the solver's budget and receiving bounds, verifies that the exported benchmark contains both policies, and deletes its temporary workspace. It runs against the Docker image in CI and can be reused against a deployed URL.

```sh
python3 scripts/smoke_release.py http://127.0.0.1:8000
```

The preflight passed against the local release image. Public `main` was at `cce94dd`, an ancestor of the release candidate. The candidate can advance that branch without rewriting history. The existing Render readiness request timed out after 12 seconds, so hosted readiness needs verification after an authorized release.

## Hosted release verification

GitHub advanced `main` to release commit `3b6f83b` by fast-forward. The hosted workflow passed the backend, frontend, browser, Docker build, and release smoke checks in 1 minute 32 seconds. [GitHub Actions run](https://github.com/StarAv18/StockPilot/actions/runs/48072949976)

The existing Render service returned HTTP 503 from `/ready` with the older build's unavailable-artifact response. A successful GitHub run verifies the release image on the CI runner. The live service must also pass the same smoke script after deployment. Render dashboard sign-in is required to inspect or trigger the rollout. [Render service](https://stockpilot-awxy.onrender.com)

### Live acceptance check

Render now returns HTTP 200 for both liveness and model readiness. Its frontend asset names matched the verified release image. The public HTTPS smoke test passed with the synthetic demo, including a 28-day v2 forecast, an optimal 792-unit replenishment plan within the USD 10,000 budget, a stress scenario, a historical benchmark, and session-protected CSV export. A separate two-row dummy CSV uploaded successfully. A duplicate-row replacement returned 422 and preserved the valid workspace. All seven public routes served the application.

The public-browser rerun was blocked in the Cloud test runner by proxy certificate trust in Chromium and profile startup in Firefox. The deployed HTTPS checks succeeded with certificate verification enabled. The release's Chromium suite had already passed in hosted CI. [Shareable StockPilot app](https://stockpilot-awxy.onrender.com)

The [captioned walkthrough](../docs/stockpilot-demo.mp4) shows the synthetic demo from data loading through forecasting, replenishment, scenario testing, and benchmark CSV export.
