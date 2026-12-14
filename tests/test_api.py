"""API validation tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from anthropos.api.app import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_scenarios(client: TestClient) -> None:
    r = client.get("/api/v1/scenarios")
    assert r.status_code == 200
    assert len(r.json()) >= 6


def test_invalid_config_rejected(client: TestClient) -> None:
    r = client.post(
        "/api/v1/experiments/run",
        json={"config": {"world": {"width": 1, "height": 1}}},
    )
    assert r.status_code == 422


def test_run_experiment(client: TestClient) -> None:
    r = client.post(
        "/api/v1/experiments/run",
        json={
            "scenario": "baseline",
            "seed": 7,
            "ticks": 25,
            "include_events": True,
            "include_snapshots": True,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["deterministic"]["seed"] == 7
    assert body["deterministic"]["metrics"]["tick"] <= 25