from typing import Literal

from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    version: str


class Readiness(BaseModel):
    status: Literal["not_ready", "ready"] = "not_ready"
    forecast_artifacts: Literal["unavailable", "available"] = "unavailable"
    message: str = "No offline forecast artifact is configured. Seasonal forecasting is available for eligible histories."
