# Seven-day implementation plan

| Day | Deliverable | Evidence at the gate |
| --- | --- | --- |
| 1 | Repository, responsive shell, live FastAPI slice, Docker and CI | Routes, status, browser checks, local container, public health if deployment access exists |
| 2 | Audit M5 permissions and access, then ingest approved data or produce labeled seeded synthetic data. Implement CSV upload and isolated workspaces | Schema, duplicates, missing days, size and isolation tests. Computed charts with provenance |
| 3 | Train pooled direct-horizon quantile LightGBM and baseline models offline | Cutoffs, leakage sentinel, quantile ordering, fallback, metrics, model card and forecast UI |
| 4 | Build protection demand paths, inventory policy, CP-SAT and simulator | Manual fixtures, constrained plan, dated receipts, conservation and repeatable policy replay |
| 5 | Connect all P0 UI, exports, scenario and benchmark | Full browser journey, failure states and desktop/mobile review |
| 6 | Freeze P0, harden, measure and verify CI | Security regression tests, timing/memory, automated suites and deploy candidate |
| 7 | Deploy and smoke test, finalize learning handbook and demonstration | Public HTTPS, release commit, release checklist, recorded limits and reproducibility |

Record commands and outcomes at each gate. Advance after owner authorization.
