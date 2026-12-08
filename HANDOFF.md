# Handoff

Repository root is /workspace/stockpilot. The build brief is StockPilot_Codex_Build_Spec.pdf under the workspace attachments directory. No historical or operational dataset is present. The original research handbook cited by the PDF was not attached.

- `frontend/src` contains the React routes, status client and dashboard styling.
- `backend/app` contains FastAPI routing and Pydantic schemas.
- `backend/tests` and `frontend/tests` contain verified Day 1 checks.
- `docs/screenshots` holds desktop and mobile Chromium captures.
- `learning` holds the first learning chapter and handbook index.
- `Dockerfile`, `render.yaml` and `.github/workflows/ci.yml` hold deployment and CI configuration.

Use `git rev-parse HEAD` to resolve the active snapshot. Run the commands in README.md. The next authorized milestone after owner approval is Day 2. Check dataset access and terms first. Use the seeded synthetic fallback if M5 cannot be used, and implement canonical CSV validation, workspace isolation and provenance before serving uploads. The repository and Render service are connected. See PROJECT_STATE.md for links and hosted verification evidence.
