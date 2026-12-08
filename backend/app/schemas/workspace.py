from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Identifier = Annotated[str, Field(min_length=1, max_length=80)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
Count = Annotated[int, Field(ge=0, le=1_000_000)]
Nonnegative = Annotated[float, Field(ge=0, le=1_000_000, allow_inf_nan=False)]
Positive = Annotated[float, Field(gt=0, le=1_000_000, allow_inf_nan=False)]


class SalesRow(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: date
    sku_id: Identifier
    location_id: Identifier = "LOC-1"
    units_sold: Count
    selling_price: Nonnegative | None = None
    currency: Currency | None = None


class SeriesKey(BaseModel):
    sku_id: Identifier
    location_id: Identifier


class Operations(SeriesKey):
    model_config = ConfigDict(frozen=True)

    on_hand: Count
    inbound: Count = 0
    inbound_arrival_date: date | None = None
    backorders: Literal[0] = 0
    lead_time_days: Annotated[int, Field(ge=1, le=365)]
    review_period_days: Annotated[int, Field(ge=1, le=365)]
    unit_purchase_cost: Positive
    holding_cost_per_unit_day: Nonnegative
    shortage_cost_per_unit: Nonnegative
    fixed_order_cost: Nonnegative
    unit_volume: Positive
    target_cycle_service_level: Annotated[float, Field(gt=0, lt=1)]


class SeriesInfo(SeriesKey):
    row_count: int
    start_date: date
    end_date: date
    missing_dates: int
    total_units: int
    zero_sales_days: int


class Summary(BaseModel):
    id: str
    source: Literal["Synthetic demo", "Uploaded sales"]
    sales_provenance: Literal["simulated", "observed sales"]
    operations_provenance: Literal["simulated", "user-entered", "not supplied"]
    created_at: str
    expires_at: str
    input_hash: str
    seed: int | None
    currency: Currency | None
    row_count: int
    rejected_rows: Literal[0] = 0
    sku_count: int
    location_count: int
    start_date: date
    end_date: date
    missing_dates: int
    operations_count: int
    series: list[SeriesInfo]


class SeriesDetail(BaseModel):
    series: SeriesInfo
    rows: list[SalesRow]
    operations: Operations | None
