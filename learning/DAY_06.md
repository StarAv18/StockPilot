# Day 6 · Verification and production limits

The test suite exercises the public interfaces used by the browser. Python fixtures cover chronology, the leakage sentinel, quantile order, constraint feasibility, infeasible solver timeout handling, deterministic draws, lead-time accounting, stock conservation, empty-demand ratios, export escaping and session isolation. Vitest checks the typed status client. Chromium covers the full decision workflow and the existing upload, refresh, reset, isolation and mobile routes.

The security review followed the data from the browser to response. The API checks workspace ownership before scheduling work and checks again before storing a result. Invalid request errors include field paths rather than submitted values. Inputs are bounded, OR-Tools runs with one worker and a five-second time limit, and inventory calls admit one concurrent run per worker. There is a 12-run-per-minute limit per workspace and a 28,000 series-day limit per simulated policy. Exports are private, expire with the workspace, use an attachment filename, and escape spreadsheet formula prefixes. The Vite proxy preserves the browser Host header so same-origin checks work during development. A cross-origin mutation still returns 403.

For the local default synthetic example (20 series, 28 days, eight paths, seed 42, USD 10,000 budget and 5,000 volume units per review), the CP-SAT plan reached OPTIMAL, ordered 792 units, used USD 10,000 and 2,686 receiving units. One local HTTP run took approximately 0.31 seconds for the plan and 0.66 seconds for the two-policy benchmark. These are single-run development timings.

| Policy | Mean operating cost (USD) | Mean fill rate | Mean purchase outlay (USD) |
| --- | ---: | ---: | ---: |
| Seasonal | 129,750.45 | 47.6% | 34,823.63 |
| Probabilistic | 126,965.06 | 46.7% | 39,988.63 |

In that scenario, the probabilistic policy lowered simulated operating cost by 2.15%, had a lower mean fill rate, and required greater purchase outlay. The tradeoff follows the item-specific costs, constraints and policy behavior. See the release checklist for the container measurements and hosted status.
