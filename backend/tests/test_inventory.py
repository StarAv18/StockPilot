from datetime import date
from random import Random

from fastapi.testclient import TestClient

from app.forecasting.features import DAY
from app.inventory.allocation import candidate, optimize, scaled, spend_for
from app.inventory.demand import demand_paths
from app.inventory.export import safe_cell
from app.inventory.simulation import fulfill, replay
from app.main import create_app
from app.schemas.workspace import Operations

ORIGIN = date(2025, 3, 1)
CONFIG = {"budget": 5000, "capacity": 2500, "seed": 42}


def operations(**changes):
    data = dict(
        sku_id="A", location_id="X", on_hand=10, lead_time_days=2, review_period_days=1,
        unit_purchase_cost=2.50, holding_cost_per_unit_day=0.1, shortage_cost_per_unit=12,
        fixed_order_cost=1, unit_volume=2, target_cycle_service_level=0.8,
    )
    return Operations(**{**data, **changes})


def test_protection_math_and_hard_constraints():
    ops = operations()
    row = candidate(("A", "X"), ops, [8, 12, 13, 20, 24], 2, 10, 2, 2, 0.8)
    assert (row.protection, row.position, row.target, row.desired) == (3, 12, 20, 8)
    quantities, status, bounds, warning = optimize([row], 11, 6)
    assert status == "OPTIMAL"
    assert quantities == [3]
    assert bounds and warning is None
    assert spend_for([row], quantities) == (scaled(8.50), scaled(6))
    assert optimize([row], 0, 6)[0] == [0]
    values, status, _, warning = optimize([row], 11, 6, timeout=0)
    assert status == "GREEDY_FALLBACK"
    assert warning
    assert values == [3]


def test_residual_paths_are_seeded_and_ignore_future_sales():
    history = {ORIGIN - day * DAY: day % 9 for day in range(40)}
    first = demand_paths(history, ORIGIN, [5] * 9, 5, Random(42))
    assert first == demand_paths({**history, ORIGIN + DAY: 1_000_000}, ORIGIN, [5] * 9, 5, Random(42))
    assert len(first[0]) == 5
    assert all(len(path) == 9 and min(path) >= 0 for path in first[0])


def test_fulfillment_and_lead_time_accounting():
    assert fulfill(10, 12, 0) == (0, 10, 2)
    history = {ORIGIN - day * DAY: 10 for day in range(30)}
    result, path = replay({("A", "X"): (history, operations(), 2)}, ORIGIN,
                          {("A", "X"): [12, 12, 12]}, "seasonal", 1000, 1000, None, 42)
    assert path[0]["stock"] == path[1]["stock"] == 0
    assert path[1]["lost"] == 12
    assert path[2]["lost"] == 0
    assert result["fulfilled"] + result["lost"] == result["demand"]
    assert result["fill_rate"] == result["fulfilled"] / 36


def test_zero_demand_and_scheduled_receiving_breach():
    ops = operations(on_hand=0, inbound=10, inbound_arrival_date=ORIGIN + DAY)
    history = {ORIGIN - day * DAY: 0 for day in range(30)}
    result, path = replay({("A", "X"): (history, ops, 2)}, ORIGIN,
                          {("A", "X"): [0, 0]}, "probabilistic", 0, 5, None, 42)
    assert result["fill_rate"] is None
    assert result["purchase_outlay"] == 0
    assert result["receiving_breach_days"] == 1
    assert [row["stock"] for row in path] == [10, 10]


def test_inventory_routes_seeded_benchmark_and_export_isolation():
    app = create_app()
    owner = TestClient(app)
    demo = owner.post("/api/v1/workspaces/demo").json()
    base = f"/api/v1/workspaces/{demo['id']}"
    plan = owner.post(f"{base}/plan", json=CONFIG)
    assert plan.status_code == 200, plan.text
    result = plan.json()
    assert result["purchase_outlay"] <= CONFIG["budget"]
    assert result["receiving_volume"] <= CONFIG["capacity"]
    assert all(0 <= row["order"] <= row["desired"] for row in result["recommendations"])
    export = f"{base}/export?run_id={result['run_id']}"
    assert owner.get(export).headers["content-type"].startswith("text/csv")
    assert owner.get(export).headers["cache-control"] == "no-store"
    stranger = TestClient(app)
    assert stranger.get(export).status_code == 404
    assert stranger.post(f"{base}/plan", json=CONFIG).status_code == 404
    assert owner.post(f"{base}/plan", json=CONFIG, headers={"Origin": "https://another.test"}).status_code == 403
    assert owner.post(f"{base}/simulate", json={**CONFIG, "paths": 101}).status_code == 422
    config = {**CONFIG, "paths": 2, "days": 4}
    first = owner.post(f"{base}/benchmark", json=config)
    second = owner.post(f"{base}/benchmark", json=config)
    assert first.status_code == second.status_code == 200
    assert first.json()["policies"] == second.json()["policies"]
    policies = first.json()["policies"]
    assert policies["seasonal"]["demand"] == policies["probabilistic"]["demand"]
    dashboard = owner.get(f"{base}/dashboard").json()
    assert dashboard["plan"]["run_id"] == result["run_id"]
    assert dashboard["comparison"]["paths_evaluated"] == 2
    assert owner.delete(base).status_code == 204
    assert owner.get(export).status_code == 404


def test_export_formula_escaping():
    assert safe_cell("  =2+2") == "'  =2+2"
    assert safe_cell("@value") == "'@value"
    assert safe_cell("\tSKU") == "'\tSKU"
    assert safe_cell("SKU-001") == "SKU-001"
    assert safe_cell(-10) == -10


def test_run_rate_limit_and_expiration():
    app = create_app()
    now = [1000.0]
    app.state.workspaces.clock = lambda: now[0]
    client = TestClient(app)
    item = client.post("/api/v1/workspaces/demo").json()
    url = f"/api/v1/workspaces/{item['id']}"
    plan = client.post(url + "/plan", json={**CONFIG, "budget": 0}).json()
    invalid_scenario = {**CONFIG, "mode": "historical", "days": 1}
    for _ in range(11):
        response = client.post(url + "/simulate", json=invalid_scenario)
        assert response.status_code == 422
    rate = client.post(url + "/simulate", json=invalid_scenario)
    assert rate.status_code == 429
    assert rate.json()["code"] == "inventory_rate_limit"
    now[0] += 3601
    assert client.get(url + "/export", params={"run_id": plan["run_id"]}).status_code == 404
