from datetime import date, timedelta

import numpy as np
from fastapi.testclient import TestClient
import pytest

from app.forecasting.features import DAY, LEGACY_VERSION, V2_VERSION, VERSION, adjust_interval, feature_row, ordered, seasonal, supervised
from app.forecasting.service import ForecastArtifact, forecast_series
from app.forecasting.training import train
from app.main import create_app
from app.schemas.workspace import SalesRow

START = date(2025, 1, 1)


def history(length):
    return {START + offset * DAY: 10 + offset % 7 for offset in range(length)}


def rows(length):
    return [SalesRow(date=day, sku_id="A", location_id="X", units_sold=value)
            for day, value in history(length).items()]


def test_features_exclude_changed_future_and_use_exact_calendar_lags():
    observed = history(80)
    origin = START + 29 * DAY
    before = feature_row(observed, origin, 28, 0)
    changed = {day: (9999 if day > origin else value) for day, value in observed.items()}
    assert before == feature_row(changed, origin, 28, 0)
    same_weekday = [observed[origin - offset * DAY] for offset in (0, 7, 14, 21)]
    assert before[13] == sum(same_weekday) / 4
    assert before[14] == observed[origin]
    assert len(feature_row(observed, origin, 28, 0, LEGACY_VERSION)) == 13
    assert before[5:9] == [observed[origin - (lag - 1) * DAY] for lag in (1, 7, 14, 28)]
    del changed[origin - DAY]
    assert feature_row(changed, origin, 28, 0) is None


def test_split_contains_only_labels_in_that_window():
    observed = {START + offset * DAY: offset for offset in range(100)}
    records = list(supervised([observed], START + 40 * DAY, START + 67 * DAY))
    assert len(records) == sum(range(1, 29))
    for features, target, naive, average in records:
        horizon = features[1]
        assert 40 <= target <= 67
        assert features[5] == target - horizon
        assert 1 <= horizon <= 28
        assert naive == seasonal(observed, START + (target - horizon) * DAY, horizon)
        assert np.isfinite(average)


def test_quantile_order_and_deterministic_fallback():
    assert ordered([9, -3, 2]) == [0, 2, 9]
    assert adjust_interval([1, 3, 4], 2) == (0, 3, 6)
    assert adjust_interval([1, 3, 4], -4) == (3, 3, 3)
    forecast = forecast_series(rows(45), ("A", "X"), 28)
    assert forecast == forecast_series(rows(45), ("A", "X"), 28)
    assert len(forecast["points"]) == 28
    for step, point in enumerate(forecast["points"], 1):
        assert point["date"] == forecast["as_of"] + timedelta(days=step)
        assert point["p10"] <= point["p50"] <= point["p90"]
    with pytest.raises(ValueError, match="at least 14"):
        forecast_series(rows(14), ("A", "X"), 7)


@pytest.mark.parametrize("version", [LEGACY_VERSION, V2_VERSION, VERSION])
def test_offline_model_round_trip_and_ready_status(tmp_path, version):
    path = tmp_path / "model.json"
    grouped = {("A", "X"): rows(105)}
    card, metrics = train(grouped, "Synthetic demo", "fixture", path, version)
    artifact = ForecastArtifact.load(str(path))
    assert artifact.card == card
    assert metrics["n"] == 406
    assert 0 <= metrics["coverage"] <= 1
    first = forecast_series(grouped[("A", "X")], ("A", "X"), 7, artifact)
    second_path = tmp_path / "repeat.json"
    _, repeat_metrics = train(grouped, "Synthetic demo", "fixture", second_path, version)
    assert metrics == repeat_metrics
    assert first == forecast_series(grouped[("A", "X")], ("A", "X"), 7, ForecastArtifact.load(str(second_path)))
    assert first["method"] == "LightGBM quantiles"
    assert first["version"] == version
    if version == VERSION:
        artifact.interval_adjustment = 0.0
        original = forecast_series(grouped[("A", "X")], ("A", "X"), 7, artifact)
        for point, raw in zip(first["points"], original["points"]):
            assert (point["p10"], point["p50"], point["p90"]) == adjust_interval(
                (raw["p10"], raw["p50"], raw["p90"]), card["interval_adjustment"],
            )
    assert TestClient(create_app(forecast_path=str(path))).get("/ready").status_code == 200


def test_forecast_endpoint_validates_scope_and_horizon():
    app = create_app()
    client = TestClient(app)
    workspace = client.post("/api/v1/workspaces/demo").json()
    series = workspace["series"][0]
    path = f"/api/v1/workspaces/{workspace['id']}/forecast"
    request = {"sku_ids": [series["sku_id"]], "location_id": series["location_id"], "horizon": 14}
    result = client.post(path, json=request)
    assert result.status_code == 200, result.text
    assert len(result.json()["series"][0]["points"]) == 14
    assert result.json()["evaluation"] is None
    assert client.post(path, json={**request, "horizon": 30}).status_code == 422
    assert client.post(path, json={**request, "location_id": "other"}).status_code == 404
    assert TestClient(app).post(path, json=request).status_code == 404

def test_uploaded_series_falls_back_and_short_upload_is_refused():
    client = TestClient(create_app())
    request = {"sku_ids": ["A"], "location_id": "X", "horizon": 7}
    for count in (45, 7):
        contents = "date,sku_id,location_id,units_sold\n" + "".join(
            f"{row.date},A,X,{row.units_sold}\n" for row in rows(count)
        )
        upload = client.post("/api/v1/workspaces/upload", files={"sales": ("sales.csv", contents, "text/csv")})
        assert upload.status_code == 201, upload.text
        result = client.post(f"/api/v1/workspaces/{upload.json()['id']}/forecast", json=request)
        if count == 45:
            assert result.status_code == 200
            assert result.json()["source"] == "Uploaded sales"
            assert result.json()["series"][0]["method"].startswith("Seasonal naive")
        else:
            assert result.status_code == 422
            assert result.json()["code"] == "insufficient_history"
