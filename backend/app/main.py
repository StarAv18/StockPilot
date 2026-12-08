import asyncio
import os
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from app.api.workspaces import WorkspaceError, router, workspace_error
from app.forecasting.service import ForecastArtifact
from app.services.workspaces import WorkspaceStore
from app.schemas.status import Health, Readiness

APP_ROUTES = {"", "data", "forecasts", "replenishment", "scenario-lab", "benchmark", "methodology"}


def create_app(dist: Path | None = None, forecast_path: str | None = None) -> FastAPI:
    try:
        app_version = version("stockpilot")
    except PackageNotFoundError:
        app_version = "0.1.0"
    api = FastAPI(title="StockPilot", version=app_version)
    api.state.workspaces = WorkspaceStore()
    api.state.upload_slots = asyncio.Semaphore(2)
    api.add_exception_handler(WorkspaceError, workspace_error)

    @api.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        details = [{"field": ".".join(map(str, issue["loc"])), "message": issue["msg"]}
                   for issue in error.errors()]
        return workspace_error(request, WorkspaceError(422, "invalid_request", "Check the request fields.", details))

    api.state.forecast_slots = asyncio.Semaphore(1)
    api.state.inventory_slots = asyncio.Semaphore(1)
    api.state.forecast_artifact = ForecastArtifact.load(forecast_path)
    api.include_router(router)
    dist = (dist or Path(os.getenv("STOCKPILOT_DIST", "/app/frontend/dist"))).resolve()

    @api.get("/health", response_model=Health)
    @api.get("/api/v1/health", response_model=Health)
    def health() -> Health:
        return Health(version=app_version)

    @api.get("/ready", response_model=Readiness)
    @api.get("/api/v1/ready", response_model=Readiness)
    def ready():
        if api.state.forecast_artifact:
            return Readiness(status="ready", forecast_artifacts="available", message="Forecast artifact loaded.")
        return JSONResponse(status_code=503, content=Readiness().model_dump())

    @api.get("/{path:path}", include_in_schema=False)
    def frontend(path: str, request: Request):
        candidate = (dist / path).resolve()
        if path.split("/", 1)[0] != "api" and candidate.is_relative_to(dist):
            if candidate.is_file():
                return FileResponse(candidate)
            index = dist / "index.html"
            if path.rstrip("/") in APP_ROUTES and index.is_file():
                return FileResponse(index)
        return JSONResponse(
            status_code=404,
            content={"code": "not_found", "message": "Route not found.", "details": None,
                     "request_id": request.state.request_id},
        )

    @api.middleware("http")
    async def request_id(request: Request, call_next):
        from uuid import uuid4

        request.state.request_id = uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        if request.url.path.startswith("/api/v1/workspaces"):
            response.headers["Cache-Control"] = "no-store"
        return response

    return api


app = create_app(forecast_path=os.getenv("STOCKPILOT_FORECAST_ARTIFACT"))
