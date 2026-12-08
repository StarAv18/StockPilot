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
