import csv
import io
import re
from collections import defaultdict
from datetime import date
from hashlib import sha256

from pydantic import ValidationError

from app.schemas.workspace import Operations, SalesRow, SeriesInfo

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 100_000
MAX_SERIES = 50
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
UNSIGNED = re.compile(r"[0-9]+")
SALES_REQUIRED = {"date", "sku_id", "units_sold"}
OPERATIONS_REQUIRED = {
    name for name, field in Operations.model_fields.items() if field.is_required()
}
INTEGER_FIELDS = {
    "units_sold", "on_hand", "inbound", "backorders", "lead_time_days", "review_period_days",
}
ERROR_LIMIT = 20


class DataError(ValueError):
    def __init__(self, details: list[dict], message: str = "CSV validation failed."):
        super().__init__(message)
        self.details = details


def issue(kind: str, row: int, column: str, message: str) -> dict:
    return {"file": kind, "row": row, "column": column, "message": message}


def records(payload: bytes, kind: str, allowed: set[str], required: set[str], maximum: int):
    if b"\x00" in payload:
        raise DataError([issue(kind, 1, "", "CSV must contain UTF-8 text.")])
    try:
        reader = csv.reader(io.StringIO(payload.decode("utf-8-sig"), newline=""), strict=True)
    except UnicodeDecodeError:
        raise DataError([issue(kind, 1, "", "CSV must be encoded as UTF-8.")]) from None
    try:
        raw_header = next(reader, [])
        header = [column.strip() for column in raw_header]
        missing = sorted(required.difference(header))
        extra = sorted(set(header).difference(allowed))
        if not header or len(set(header)) != len(header) or missing or extra:
            raise DataError([issue(kind, 1, "", f"Invalid header. Missing: {', '.join(missing) or 'none'}. "
                                   f"Unknown: {', '.join(extra) or 'none'}. Column names must be unique.")])
        count = 0
        while True:
            line = reader.line_num + 1
            values = next(reader, None)
            if values is None:
                break
            if not values:
                continue
            count += 1
            if count > maximum:
                raise DataError([issue(kind, line, "", f"At most {maximum:,} records are supported.")])
            yield line, dict(zip(header, (value.strip() for value in values))) if len(values) == len(header) else None
        if count == 0:
            raise DataError([issue(kind, 2, "", "At least one record is required.")])
    except csv.Error:
        raise DataError([issue(kind, reader.line_num or 1, "", "Malformed CSV record or oversized field.")]) from None


def parse_model(values: dict, model):
    values = {key: value for key, value in values.items() if value or model.model_fields[key].is_required()}
    for field in ("date", "inbound_arrival_date"):
        if field in values:
            if not DATE_PATTERN.fullmatch(values[field]):
                raise DataError([{"column": field, "message": "Use a real ISO date (YYYY-MM-DD)."}])
            try:
                values[field] = date.fromisoformat(values[field])
            except ValueError:
                raise DataError([{"column": field, "message": "Use a real ISO date (YYYY-MM-DD)."}]) from None
    for field in INTEGER_FIELDS.intersection(values):
        if len(values[field]) > 12 or not UNSIGNED.fullmatch(values[field]):
            raise DataError([{"column": field, "message": "Use a nonnegative whole number."}])
        values[field] = int(values[field])
    return model.model_validate(values)


def parse_sales(payload: bytes) -> tuple[dict[tuple[str, str], list[SalesRow]], str | None]:
    grouped = defaultdict(list)
    seen = set()
    currency = None
    errors = []
    for line, values in records(payload, "sales", set(SalesRow.model_fields), SALES_REQUIRED, MAX_ROWS):
        try:
            if values is None:
                raise DataError([{"column": "", "message": "Field count differs from the header."}])
            row = parse_model(values, SalesRow)
            key = row.sku_id, row.location_id
            row_key = (*key, row.date)
            if row_key in seen:
                raise DataError([{"column": "date", "message": "Duplicate date, SKU and location."}])
            if key not in grouped and len(grouped) == MAX_SERIES:
                raise DataError([{"column": "sku_id", "message": f"At most {MAX_SERIES} series are supported."}])
            if row.currency and currency and row.currency != currency:
                raise DataError([{"column": "currency", "message": "Use one currency per workspace."}])
            currency = row.currency or currency
            grouped[key].append(row)
            seen.add(row_key)
        except ValidationError as error:
            errors.extend(issue("sales", line, str(item["loc"][0]), item["msg"]) for item in error.errors())
        except DataError as error:
            errors.extend(issue("sales", line, item["column"], item["message"]) for item in error.details)
        if len(errors) >= ERROR_LIMIT:
            break
    if errors:
        raise DataError(errors[:ERROR_LIMIT])
    for series in grouped.values():
        series.sort(key=lambda row: row.date)
    return dict(sorted(grouped.items())), currency


def parse_operations(payload: bytes, grouped: dict) -> dict[tuple[str, str], Operations]:
    operations = {}
    errors = []
    for line, values in records(payload, "operations", set(Operations.model_fields), OPERATIONS_REQUIRED, MAX_SERIES):
        try:
            if values is None:
                raise DataError([{"column": "", "message": "Field count differs from the header."}])
            row = parse_model(values, Operations)
            key = row.sku_id, row.location_id
            if key not in grouped or key in operations:
                raise DataError([{"column": "sku_id", "message": "Provide one operations record per existing series."}])
            if row.inbound and (
                row.inbound_arrival_date is None or row.inbound_arrival_date <= grouped[key][-1].date
            ):
                raise DataError([{"column": "inbound_arrival_date",
                                  "message": "Outstanding inbound requires an arrival date after the last sales date."}])
            operations[key] = row
        except ValidationError as error:
            errors.extend(issue("operations", line, str(item["loc"][0]), item["msg"]) for item in error.errors())
        except DataError as error:
            errors.extend(issue("operations", line, item["column"], item["message"]) for item in error.details)
        if len(errors) >= ERROR_LIMIT:
            break
    if errors:
        raise DataError(errors[:ERROR_LIMIT])
    return operations


def describe(rows: list[SalesRow]) -> SeriesInfo:
    first, last = rows[0], rows[-1]
    return SeriesInfo(
        sku_id=first.sku_id, location_id=first.location_id, row_count=len(rows),
        start_date=first.date, end_date=last.date,
        missing_dates=(last.date - first.date).days + 1 - len(rows),
        total_units=sum(row.units_sold for row in rows),
        zero_sales_days=sum(row.units_sold == 0 for row in rows),
    )


def fingerprint(sales: bytes, operations: bytes | None) -> str:
    return sha256(sha256(sales).digest() + sha256(operations or b"").digest()).hexdigest()
