# Debugging log

## Day 1, 2026-12-08

- Attachment access initially failed with `download_file requires a single ready execution workspace`. The workspace was starting. Waited for the selected workspace and retried successfully. Extracted all 16 pages with `pdftotext -layout`.
- The first `uv run python -m pytest` passed 16 checks and emitted `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` FastAPI's TestClient selected the compatibility client because httpx was the only client installed. Updated the development dependency in backend/pyproject.toml, refreshed the uv lock and reran the same suite. The repeat passed 16 checks without the warning.
- The default `docker build -t stockpilot .` failed during pip install with `SSLCertVerificationError: self-signed certificate in certificate chain`. The Cloud executor trusts its session proxy CA and the build images start with their own trust stores. A temporary Dockerfile added a BuildKit secret for the host CA bundle to the npm and pip install steps. The retry retained TLS verification and kept the CA out of the image layers.
- The first image built successfully but exited at startup with `PermissionError: [Errno 13] Permission denied: '/app/app/main.py'`. This executor creates directories with mode 0700 and files with mode 0600. Docker copied the restrictive files as root while Uvicorn ran as UID 10001. Set explicit ownership on the backend and frontend COPY steps. Startup and browser checks exercise both copies under the unprivileged runtime.
- The first GitHub Actions run passed all unit/browser tests and built the Docker image, then failed the first HTTP probe with `curl: (56) Recv failure: Connection reset by peer`. Docker had already bound the port, but the probe raced Uvicorn startup. The old retry option only covered refused connections. CI now retries transient HTTP and transport failures up to ten times, and prints the container log on exit for future diagnosis.

## Day 2, 2026-12-08

- The unauthenticated Kaggle M5 download returned HTTP 401. Checked for supplied files and configured credentials and found neither. Used the seeded synthetic fallback, and tested the M5 conversion against a local fixture.
- The initial Vite production build emitted a JavaScript chunk size warning after adding Recharts. Split the chart library into a lazy-loaded module so the basic shell and data controls load independently.

## Day 3 verification

- The first focused forecast browser capture could navigate before demo creation finished because it waited for text that was visible in the empty Data page. It now waits for the successful demo-loaded message. The rerun passed in both artifact and fallback modes.
- A screenshot taken during chart animation showed only part of the historical line and forecast band. The chart now renders without draw animation, the browser check asserts that the forecast band is visible, and both viewport captures were regenerated.
- The first Docker health attempt connected before Uvicorn was ready. The bounded readiness retry succeeded and the subsequent forecast request returned 28 LightGBM points.

## Release integration

- The first inventory UI build failed because React 19 requires an initial ref value. Initializing the controller ref to undefined fixed the type error. The final production build and Docker Chromium suite passed.
- Vite's string proxy configuration used the target Host header, causing legitimate same-origin writes to fail. Preserving the incoming Host fixed demo creation; a separate cross-origin mutation still returned 403.
- The first health probes raced container startup. The bounded retry recovered, and both readiness and the application smoke passed. Docker's aggregate memory view reported the shared machine limit, so the release records Uvicorn's process peak RSS separately.
