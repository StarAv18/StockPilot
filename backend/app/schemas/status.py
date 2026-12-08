from typing import Literal

from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    version: str


class Readiness(BaseModel):
    status: Literal["not_ready"] = "not_ready"
    forecast_artifacts: Literal["unavailable"] = "unavailable"
    message: str = "Forecast artifacts are scheduled for the forecasting milestone."
