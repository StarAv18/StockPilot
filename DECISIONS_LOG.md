# Decisions

- Serve Vite through FastAPI in production. This provides one origin and one container. Vite remains independent during development so asset edits retain hot reload.
- Signal unavailable forecast artifacts with HTTP 503 on /ready. Use /health for the deployment probe so the working shell can be previewed before model training.
- Use Postgres-free, stateless status endpoints for Day 1. The data milestone introduces the session-backed workspace store.
- Use uv's lock and a generated, hash-checked pip export for Docker. Keep npm's package-lock for repeatable Vite builds.
- Use seed 42 synthetic demo data. The unauthenticated M5 download returned 401 and no authorized data or local credentials were present. Maintain a separately tested, local M5 ingestion tool.
- Require independent session ownership for both demo and uploaded workspaces. Store no raw uploads permanently. Send summary and bounded history by series to the browser, and avoid logging request query strings in production.
- Treat missing observations as gaps. Keep reported zero sales and the missing-date count separately so later models can choose documented handling.
