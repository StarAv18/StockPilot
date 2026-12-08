"""Verify a running StockPilot release using a fresh, seeded demo session."""

import argparse
import csv
import http.cookiejar
import io
import json
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener


def verify(base_url):
    client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def request(path, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        with client.open(Request(base_url + path, data=body, headers=headers), timeout=30) as response:
            return response.read()

    page = request("/").decode()
    assert "/assets/" in page, "Frontend bundle unavailable"
    assert json.loads(request("/health"))["status"] == "ok", "Liveness check failed"
    assert json.loads(request("/ready"))["forecast_artifacts"] == "available", "Model unavailable"
    demo = json.loads(request("/api/v1/workspaces/demo", {}))
    workspace = f"/api/v1/workspaces/{demo['id']}"
    try:
        assert demo["source"] == "Synthetic demo" and demo["row_count"] == 3600
        series = demo["series"][0]
        forecast = json.loads(request(workspace + "/forecast", {
            "sku_ids": [series["sku_id"]], "location_id": series["location_id"], "horizon": 28,
        }))
        prediction = forecast["series"][0]
        assert prediction["version"] == "direct-quantile-v3", "Unexpected demo model"
        assert len(prediction["points"]) == 28 and forecast["evaluation"]["aggregate"]["n"] > 0
        config = {"budget": 10000, "capacity": 5000, "seed": 42}
        plan = json.loads(request(workspace + "/plan", config))
        assert plan["solver_status"] in {"OPTIMAL", "FEASIBLE"}, "No solver incumbent"
        assert plan["purchase_outlay"] <= config["budget"]
        assert plan["receiving_volume"] <= config["capacity"]
        benchmark = json.loads(request(workspace + "/benchmark", {**config, "days": 28, "paths": 2}))
        query = urlencode({"run_id": benchmark["run_id"]})
        rows = csv.DictReader(io.StringIO(request(workspace + "/export?" + query).decode()))
        assert {row["policy"] for row in rows if row["metric"] == "operating_cost"} == {
            "seasonal", "probabilistic",
        }, "Benchmark export omitted a policy"
        print("Passed liveness, readiness, demo forecast, constrained plan and benchmark CSV.")
    finally:
        with client.open(Request(base_url + workspace, method="DELETE"), timeout=30):
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", help="Base URL of the running service")
    verify(parser.parse_args().base_url.rstrip("/"))
