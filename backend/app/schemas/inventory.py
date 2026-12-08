from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.workspace import SeriesKey


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    budget: Annotated[float, Field(ge=0, le=1_000_000_000, allow_inf_nan=False)]
    capacity: Annotated[float, Field(ge=0, le=1_000_000_000, allow_inf_nan=False)]
    service_level: Annotated[float, Field(gt=0, lt=1, allow_inf_nan=False)] | None = None
    lead_time_override: Annotated[int, Field(ge=1, le=27)] | None = None
    seed: Annotated[int, Field(ge=0, le=2**32 - 1)] = 42


class SimulationRequest(PlanRequest):
    days: Annotated[int, Field(ge=1, le=28)] = 28
    paths: Annotated[int, Field(ge=1, le=100)] = 10
    demand_multiplier: Annotated[float, Field(ge=0, le=3, allow_inf_nan=False)] = 1
    shortage_cost_multiplier: Annotated[float, Field(ge=0, le=3, allow_inf_nan=False)] = 1
    mode: Literal["prospective", "historical"] = "prospective"


class ScenarioRequest(SimulationRequest):
    policy: Literal["seasonal", "probabilistic"] = "probabilistic"


class Recommendation(SeriesKey):
    lead_time: int
    protection_days: int
    inventory_position: int
    on_hand: int
    inbound: int
    expected_demand: float
    service_target: float
    projected_service: float
    safety_stock: float
    order_up_to: int
    desired: int
    order: int
    purchase_outlay: float
    receiving_volume: float
    unit_purchase_cost: float


class Run(BaseModel):
    run_id: str
    source: str
    input_hash: str
    as_of: str
    currency: str | None
    warnings: list[str]


class PlanResult(Run):
    config: PlanRequest
    solver_status: str
    objective: float | None = None
    best_bound: float | None = None
    purchase_outlay: float
    receiving_volume: float
    recommendations: list[Recommendation]


class Metric(BaseModel):
    mean: float | None
    p10: float | None
    p90: float | None


class TrajectoryPoint(BaseModel):
    day: int
    stock: float
    lost: float


class SimulationResult(Run):
    config: SimulationRequest | ScenarioRequest
    paths_evaluated: int
    policies: dict[str, dict[str, Metric]]
    trajectories: dict[str, list[TrajectoryPoint]]
    operating_cost_delta_pct: float | None = None


class DashboardResult(BaseModel):
    inventory_value: float | None
    plan: PlanResult | None
    comparison: SimulationResult | None
