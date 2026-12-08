from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.workspace import Identifier, SeriesKey


class ForecastRequest(BaseModel):
    sku_ids: Annotated[list[Identifier], Field(min_length=1, max_length=10)]
    location_id: Identifier | None = None
    horizon: Literal[7, 14, 28]


class ForecastPoint(BaseModel):
    date: date
    p10: float
    p50: float
    p90: float


class SeriesForecast(SeriesKey):
    as_of: date
    method: str
    version: str
    points: list[ForecastPoint]


class EvaluationMetrics(BaseModel):
    n: int
    mae: float
    seasonal_mae: float
    moving_average_mae: float
    pinball: list[float]
    coverage: float
    calibration: list[float]


class Evaluation(BaseModel):
    source: str
    train_end: str
    validation_end: str
    interval_calibration: Literal["none", "validation residual adjustment"] = "none"
    test_end: str
    aggregate: EvaluationMetrics
    by_horizon: dict[str, EvaluationMetrics]


class ForecastResponse(BaseModel):
    source: str
    input_hash: str
    horizon: int
    series: list[SeriesForecast]
    evaluation: Evaluation | None
