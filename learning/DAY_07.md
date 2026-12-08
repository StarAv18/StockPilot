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
