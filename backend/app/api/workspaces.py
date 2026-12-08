import asyncio
import re
from secrets import token_urlsafe
from urllib.parse import urlsplit

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException

from app.forecasting.service import forecast_series
from app.schemas.forecast import Evaluation, ForecastRequest, ForecastResponse
from app.schemas.workspace import SeriesDetail, Summary
from app.services.demo import SEED, demo_data
from app.services.sales import MAX_BYTES, DataError, fingerprint, parse_operations, parse_sales
from app.services.workspaces import TTL, WorkspaceStore

COOKIE = "stockpilot_session"
MAX_REQUEST = 2 * MAX_BYTES + 64 * 1024
SESSION_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
router = APIRouter(prefix="/api/v1/workspaces")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "testserver"}


class WorkspaceError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def workspace_error(request: Request, error: WorkspaceError):
    return JSONResponse(status_code=error.status, content={
        "code": error.code, "message": error.message, "details": error.details,
        "request_id": request.state.request_id,
    })


def check_origin(request: Request):
    origin = request.headers.get("origin")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise WorkspaceError(403, "origin_forbidden", "Use a same-origin request.")
    if origin is None:
        return
    host = request.url.hostname
    try:
        parsed = urlsplit(origin)
        valid = parsed.netloc == request.url.netloc and (
            parsed.scheme == "https" or (host in LOCAL_HOSTS and parsed.scheme == "http")
        )
    except ValueError:
        valid = False
    if not valid:
        raise WorkspaceError(403, "origin_forbidden", "Use a same-origin request.")


def session(request: Request) -> str | None:
    value = request.cookies.get(COOKIE, "")
    return value if SESSION_PATTERN.fullmatch(value) else None


def store(request: Request) -> WorkspaceStore:
    return request.app.state.workspaces


def owned(request: Request, workspace_id: str):
    item = store(request).get(workspace_id, session(request))
    if item is None:
        raise WorkspaceError(404, "workspace_missing", "Workspace expired or unavailable.")
    return item


def create(request: Request, response: Response, rows, operations, currency, input_hash, seed=None):
    owner = session(request) or token_urlsafe(32)
    try:
        item = store(request).create(owner, rows, operations, currency, input_hash, seed,
                                     request.headers.get("x-replace-workspace"))
    except OverflowError as error:
        raise WorkspaceError(429, "workspace_limit", str(error)) from None
    response.set_cookie(COOKIE, owner, httponly=True, samesite="strict", max_age=TTL,
                        secure=request.url.scheme == "https" or request.url.hostname not in LOCAL_HOSTS)
    return item.summary


@router.post("/demo", response_model=Summary, status_code=201)
async def demo(request: Request, response: Response):
    check_origin(request)
    rows, currency, operations, input_hash = await run_in_threadpool(demo_data)
    return create(request, response, rows, operations, currency, input_hash, SEED)


async def bounded_form(request: Request):
    content_type = request.headers.get("content-type", "")
    if content_type.partition(";")[0].strip().lower() != "multipart/form-data":
        raise WorkspaceError(422, "invalid_upload", "Send sales and optional operations as multipart CSV files.")
    try:
        length = int(request.headers.get("content-length", "0"))
    except ValueError:
        raise WorkspaceError(400, "invalid_upload", "Invalid upload length.") from None
    if length > MAX_REQUEST:
        raise WorkspaceError(413, "file_too_large", "Each CSV must be at most 5 MB.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_REQUEST:
            raise WorkspaceError(413, "file_too_large", "Each CSV must be at most 5 MB.")
        body.extend(chunk)

    async def receive():
        return {"type": "http.request", "body": bytes(body), "more_body": False}

    return Request(request.scope, receive)


async def csv_file(form, key: str, required: bool = False) -> bytes | None:
    value = form.get(key)
    if value is None and not required:
        return None
    if not isinstance(value, UploadFile) or not (value.filename or "").lower().endswith(".csv"):
        raise WorkspaceError(422, "invalid_upload", f"Choose a .csv file for {key}.")
    contents = await value.read(MAX_BYTES + 1)
    if len(contents) > MAX_BYTES:
        raise WorkspaceError(413, "file_too_large", "Each CSV must be at most 5 MB.")
    return contents


@router.post("/upload", response_model=Summary, status_code=201)
async def upload(request: Request, response: Response):
    check_origin(request)
    slots = request.app.state.upload_slots
    if slots.locked():
        raise WorkspaceError(429, "upload_busy", "Upload capacity reached. Try again shortly.")
    async with slots:
        try:
            bounded = await asyncio.wait_for(bounded_form(request), timeout=15)
            async with bounded.form(max_files=2, max_fields=0) as form:
                keys = [key for key, _ in form.multi_items()]
                if len(set(keys)) != len(keys) or set(keys).difference({"sales", "operations"}):
                    raise WorkspaceError(422, "invalid_upload", "Provide one sales CSV and at most one operations CSV.")
                sales = await csv_file(form, "sales", required=True)
                operation_data = await csv_file(form, "operations")
            rows, currency = await run_in_threadpool(parse_sales, sales)
            operations = await run_in_threadpool(parse_operations, operation_data, rows) if operation_data is not None else {}
        except DataError as error:
            raise WorkspaceError(422, "invalid_csv", str(error), error.details) from None
        except HTTPException:
            raise WorkspaceError(422, "invalid_upload", "Malformed multipart upload.") from None
        except TimeoutError:
            raise WorkspaceError(408, "upload_timeout", "The upload took too long. Try again.") from None
    return create(request, response, rows, operations, currency, fingerprint(sales, operation_data))


@router.get("/{workspace_id}/summary", response_model=Summary)
async def summary(request: Request, workspace_id: str):
    return owned(request, workspace_id).summary


@router.get("/{workspace_id}/series", response_model=SeriesDetail)
async def series(request: Request, workspace_id: str, sku_id: str = Query(max_length=80),
                 location_id: str = Query(max_length=80), limit: int = Query(default=366, ge=1, le=2000)):
    item = owned(request, workspace_id)
    key = sku_id, location_id
    rows = item.rows.get(key)
    if rows is None:
        raise WorkspaceError(404, "series_missing", "SKU and location are unavailable in this workspace.")
    info = next(entry for entry in item.summary.series if (entry.sku_id, entry.location_id) == key)
    return SeriesDetail(series=info, rows=rows[-limit:], operations=item.operations.get(key))


@router.delete("/{workspace_id}", status_code=204)
async def delete(request: Request, workspace_id: str):
    check_origin(request)
    item = owned(request, workspace_id)
    del store(request).entries[item.summary.id]


@router.post("/{workspace_id}/forecast", response_model=ForecastResponse)
async def forecast(request: Request, workspace_id: str, inputs: ForecastRequest):
    check_origin(request)
    item = owned(request, workspace_id)
    sku_ids = set(inputs.sku_ids)
    keys = [key for key in item.rows if key[0] in sku_ids and
            (inputs.location_id is None or key[1] == inputs.location_id)]
    if {key[0] for key in keys} != sku_ids:
        raise WorkspaceError(404, "series_missing", "Requested series is unavailable in this workspace.")
    if len(keys) > 20:
        raise WorkspaceError(422, "too_many_series", "Forecast at most 20 series per request.")
    artifact = request.app.state.forecast_artifact
    if artifact and (artifact.card["source"] != item.summary.source or
                     artifact.card["input_sha256"] != item.summary.input_hash):
        artifact = None

    def compute():
        return [forecast_series(item.rows[key], key, inputs.horizon, artifact) for key in keys]

    slots = request.app.state.forecast_slots
    if slots.locked():
        raise WorkspaceError(429, "forecast_busy", "Forecast capacity reached. Try again shortly.")
    async with slots:
        try:
            results = await run_in_threadpool(compute)
        except ValueError as error:
            raise WorkspaceError(422, "insufficient_history", str(error)) from None
    evaluation = Evaluation.model_validate({**artifact.card, **artifact.metrics}) if artifact else None
    return ForecastResponse(
        source=item.summary.source, input_hash=item.summary.input_hash,
        horizon=inputs.horizon, series=results, evaluation=evaluation,
    )
