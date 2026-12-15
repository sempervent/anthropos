"""HTTP API resource limits and validation."""

from __future__ import annotations

from fastapi.testclient import TestClient

from anthropos.api.app import create_app
from anthropos.models.api_override import RunConfigOverride, SimulationConfigOverride
from anthropos.runtime_settings import DEFAULT_MAX_RESPONSE_BYTES


def test_limits_endpoint_default_response_budget() -> None:
    client = TestClient(create_app())
    r = client.get("/api/v1/limits")
    assert r.status_code == 200
    assert r.json()["max_response_bytes"] == DEFAULT_MAX_RESPONSE_BYTES


def test_client_cannot_raise_response_budget_above_server() -> None:
    client = TestClient(create_app())
    body = {
        "scenario": "interactive_demonstration",
        "seed": 1,
        "ticks": 10,
        "config": {
            "run": {
                "export": {"detail_level": "standard", "max_response_bytes": 50_000_000},
            },
        },
    }
    r = client.post("/api/v1/experiments/run", json=body)
    assert r.status_code == 200
    executed = r.json()["deterministic"]["executed_config"]
    assert executed["run"]["export"]["max_response_bytes"] <= DEFAULT_MAX_RESPONSE_BYTES


def test_malformed_json_body() -> None:
    client = TestClient(create_app())
    r = client.post(
        "/api/v1/experiments/run",
        content=b"{not-json",
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code in {400, 422}


def test_reject_excessive_ticks() -> None:
    client = TestClient(create_app())
    body = {"scenario": "baseline", "seed": 1, "ticks": 50_000}
    r = client.post("/api/v1/experiments/run", json=body)
    assert r.status_code == 422


def test_scenario_partial_override_preserves_world() -> None:
    client = TestClient(create_app())
    body = {
        "scenario": "multigenerational_reference",
        "seed": 7,
        "ticks": 25,
        "config": SimulationConfigOverride(
            run=RunConfigOverride(snapshot_interval=5),
        ).model_dump(exclude_none=True),
    }
    r = client.post("/api/v1/experiments/run", json=body)
    assert r.status_code == 200
    det = r.json()["deterministic"]
    cfg = det["executed_config"]
    assert cfg["world"]["width"] < 48


def test_production_security_headers() -> None:
    client = TestClient(create_app())
    r = client.get("/health")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("Referrer-Policy") == "same-origin"
    assert "frame-ancestors 'none'" in (r.headers.get("Content-Security-Policy") or "")


def test_work_budget_rejection() -> None:
    client = TestClient(create_app())
    body = {
        "scenario": "baseline",
        "seed": 1,
        "ticks": 5000,
        "config": {
            "run": {"ticks": 5000, "snapshot_interval": 1},
            "world": {"width": 128, "height": 128},
            "agents": {"initial_population": 300},
        },
    }
    r = client.post("/api/v1/experiments/run", json=body)
    assert r.status_code == 422