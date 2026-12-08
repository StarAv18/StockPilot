from fastapi.testclient import TestClient
import pytest

from app.main import create_app
from app.services import sales
from app.services.demo import synthetic_csvs
from app.services.workspaces import TTL

BASE = "/api/v1/workspaces"
HEADER = "date,sku_id,location_id,units_sold,selling_price,currency\n"
GOOD = HEADER + "2025-01-03,Widget,Shop,9,2.00,USD\n2025-01-01,Widget,Shop,0,,USD\n"
OPERATIONS = (
    "sku_id,location_id,on_hand,inbound,inbound_arrival_date,backorders,lead_time_days,"
    "review_period_days,unit_purchase_cost,holding_cost_per_unit_day,shortage_cost_per_unit,"
    "fixed_order_cost,unit_volume,target_cycle_service_level\n"
    "Widget,Shop,10,3,2025-01-04,0,2,7,4,0.02,6,2,1,0.95\n"
)


@pytest.fixture
def client():
    return TestClient(create_app(), base_url="https://testserver")


def upload(client, contents=GOOD, operation_data=None, **kwargs):
    files = {"sales": ("sales.csv", contents, "text/csv")}
    if operation_data is not None:
        files["operations"] = ("operations.csv", operation_data, "text/csv")
    return client.post(f"{BASE}/upload", files=files, **kwargs)


def read_series(client, workspace):
    return client.get(f"{BASE}/{workspace}/series", params={"sku_id": "Widget", "location_id": "Shop"})


def test_sorted_rows_gaps_zeroes_and_operations(client):
    result = upload(client, operation_data=OPERATIONS)
    assert result.status_code == 201, result.text
    assert "HttpOnly" in result.headers["set-cookie"]
    assert "Secure" in result.headers["set-cookie"]
    assert "SameSite=strict" in result.headers["set-cookie"]
    summary = result.json()
    assert summary["missing_dates"] == 1
    assert summary["sku_count"] == summary["operations_count"] == 1
    assert summary["operations_provenance"] == "user-entered"
    assert summary["series"][0]["zero_sales_days"] == 1
    detail = read_series(client, summary["id"])
    assert detail.headers["cache-control"] == "no-store"
    assert [row["date"] for row in detail.json()["rows"]] == ["2025-01-01", "2025-01-03"]
    assert detail.json()["operations"]["inbound_arrival_date"] == "2025-01-04"


@pytest.mark.parametrize(("row", "field"), [
    ("2025-01-01,Widget,Shop,2,1,USD\n", "date"),
    ("2025-02-30,Widget,Shop,3,1,USD\n", "date"),
    ("20250104,Widget,Shop,3,1,USD\n", "date"),
    ("2025-01-04,Widget,Shop,-1,1,USD\n", "units_sold"),
    ("2025-01-04,Widget,Shop,1.0,1,USD\n", "units_sold"),
    ("2025-01-04,Widget,Shop,NaN,1,USD\n", "units_sold"),
    ("2025-01-04,Widget,Shop,1,NaN,USD\n", "selling_price"),
    ("2025-01-04,Widget,Shop,1,1,EUR\n", "currency"),
])
def test_validation_does_not_replace_workspace(client, row, field):
    previous = upload(client).json()["id"]
    result = upload(client, GOOD + row, headers={"X-Replace-Workspace": previous})
    assert result.status_code == 422
    assert result.json()["details"][0]["column"] == field
    assert result.json()["details"][0]["row"] == 4
    assert client.get(f"{BASE}/{previous}/summary").status_code == 200


def test_operations_fail_for_unknown_key_and_missing_arrival(client):
    unknown = upload(client, operation_data=OPERATIONS.replace("Widget,Shop", "Other,Shop"))
    no_arrival = upload(client, operation_data=OPERATIONS.replace("2025-01-04", ""))
    assert unknown.json()["details"][0]["column"] == "sku_id"
    assert no_arrival.json()["details"][0]["column"] == "inbound_arrival_date"


def test_default_location_and_replacement(client):
    previous = upload(client).json()["id"]
    result = upload(client, "date,sku_id,units_sold\n2025-01-01,Widget,2\n",
                    headers={"X-Replace-Workspace": previous})
    assert result.json()["series"][0]["location_id"] == "LOC-1"
    assert client.get(f"{BASE}/{previous}/summary").status_code == 404


def test_isolation_delete_and_origin(client):
    workspace = upload(client).json()["id"]
    stranger = TestClient(client.app, base_url="https://testserver")
    assert stranger.get(f"{BASE}/{workspace}/summary").status_code == 404
    assert read_series(stranger, workspace).status_code == 404
    assert stranger.delete(f"{BASE}/{workspace}").status_code == 404
    assert client.delete(f"{BASE}/{workspace}", headers={"Origin": "https://example.org"}).status_code == 403
    assert client.delete(f"{BASE}/{workspace}", headers={"Origin": "https://testserver"}).status_code == 204
    assert client.get(f"{BASE}/{workspace}/summary").status_code == 404


def test_expiry(client):
    now = [100]
    client.app.state.workspaces.clock = lambda: now[0]
    workspace = upload(client).json()["id"]
    now[0] += TTL
    assert client.get(f"{BASE}/{workspace}/summary").status_code == 404


def test_data_and_resource_limits(client, monkeypatch):
    assert upload(client, b"x" * (5 * 1024 * 1024 + 1)).status_code == 413
    assert upload(client, b"x" * (11 * 1024 * 1024)).status_code == 413
    monkeypatch.setattr(sales, "MAX_SERIES", 1)
    assert upload(client, GOOD + "2025-01-01,Other,Shop,2,1,USD\n").status_code == 422
    monkeypatch.setattr(sales, "MAX_ROWS", 1)
    assert upload(client).status_code == 422


def test_invalid_header_and_non_csv(client):
    assert upload(client, "date,sku_id,date\n2025-01-01,Widget,2\n").status_code == 422
    assert upload(client, b"\xff").status_code == 422
    assert client.post(f"{BASE}/upload", files={"sales": ("script.exe", GOOD)}).status_code == 422


def test_demo_reproducibility_and_caps(client):
    assert synthetic_csvs() == synthetic_csvs()
    first = client.post(f"{BASE}/demo").json()
    second = client.post(f"{BASE}/demo").json()
    assert first["id"] != second["id"]
    assert first["input_hash"] == second["input_hash"]
    assert first["row_count"] == 3600
    assert first["source"] == "Synthetic demo"
    assert len(first["series"]) == 20
    assert first["missing_dates"] == 0
    assert client.post(f"{BASE}/demo").status_code == 201
    assert client.post(f"{BASE}/demo").status_code == 429
