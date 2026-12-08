# Decisions

- Serve Vite through FastAPI in production. This provides one origin and one container. Vite remains independent during development so asset edits retain hot reload.
- Signal unavailable forecast artifacts with HTTP 503 on /ready. Use /health for the deployment probe so the working shell can be previewed before model training.
- Use Postgres-free, stateless status endpoints for Day 1. The data milestone introduces the session-backed workspace store.
- Use uv's lock and a generated, hash-checked pip export for Docker. Keep npm's package-lock for repeatable Vite builds.
