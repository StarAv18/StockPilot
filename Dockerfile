FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.11-slim-bookworm AS runtime
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 PORT=8000 STOCKPILOT_DIST=/app/frontend/dist
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --require-hashes -r requirements.txt
COPY --chown=10001:10001 backend/app ./app
ARG STOCKPILOT_BUILD_REVISION
RUN STOCKPILOT_BUILD_REVISION="$STOCKPILOT_BUILD_REVISION" python -m app.forecasting.training --output /app/forecast/demo.json \
    && chmod 644 /app/forecast/demo.json
ENV STOCKPILOT_FORECAST_ARTIFACT=/app/forecast/demo.json
COPY --from=frontend --chown=10001:10001 /build/dist ./frontend/dist
USER 10001
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --workers 1 --no-access-log"]
