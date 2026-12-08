from fastapi.testclient import TestClient
import pytest

from app.main import APP_ROUTES, create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "index.html").write_text("<title>StockPilot</title>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('StockPilot')")
    return TestClient(create_app(tmp_path))


@pytest.mark.parametrize("path", ["/health", "/api/v1/health"])
def test_liveness(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}
    assert response.headers["X-Request-ID"]


@pytest.mark.parametrize("path", ["/ready", "/api/v1/ready"])
def test_unavailable_artifacts(client, path):
    response = client.get(path)
    assert response.status_code == 503
    assert response.json()["forecast_artifacts"] == "unavailable"


@pytest.mark.parametrize("route", sorted(APP_ROUTES))
def test_direct_navigation(client, route):
    assert "<title>StockPilot</title>" in client.get("/" + route).text


def test_asset(client):
    response = client.get("/assets/app.js")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/javascript")


@pytest.mark.parametrize("path", ["/api", "/api/v1/missing", "/assets/missing.js", "/unknown"])
def test_missing_routes_return_json(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert response.json()["request_id"] == response.headers["X-Request-ID"]
