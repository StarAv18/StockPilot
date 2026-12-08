# Handoff

Repository root is /workspace/StockPilot in the current cloud workspace. The build brief is StockPilot_Codex_Build_Spec.pdf under the workspace attachments directory. The approved local M5 inputs and derived artifacts are in Git-ignored data directories when present. Use the seeded demo for a clean checkout. The original research handbook cited by the PDF was not attached.

- `frontend/src` contains the React routes, status client and dashboard styling.
- `backend/app` contains FastAPI routing and Pydantic schemas.
- `backend/tests` and `frontend/tests` cover the application and forecasting workflows.
- `docs/screenshots` holds desktop and mobile Chromium captures.
- `learning` holds the learning chapters and handbook index.
- `Dockerfile`, `render.yaml` and `.github/workflows/ci.yml` hold deployment and CI configuration.

Use `git rev-parse HEAD` to resolve the active snapshot. Follow README.md to train the demo artifact and start the forecasting API. Local M5 training is documented in the Day 3 learning chapter. The local release includes inventory planning, scenarios, benchmarks and exports. Check the release checklist in PROJECT_STATE.md for publication and hosted smoke status. See PROJECT_STATE.md for tested outcomes and hosted deployment history.
