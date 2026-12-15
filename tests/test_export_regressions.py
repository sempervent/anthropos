"""RESTITUTIO export and response-size regressions."""

from __future__ import annotations

import json

from anthropos.experiments.export import (
    enforce_http_experiment_envelope,
    strip_resource_grids,
)
from anthropos.experiments.runner import run_experiment
from anthropos.experiments.scenarios import resolve_config


def test_strip_resource_grids_from_every_snapshot() -> None:
    snaps = [
        {"tick": 0, "agents": [], "food": [[1]], "fuel": [[0]]},
        {"tick": 5, "agents": [], "food": [[2]], "fuel": [[1]]},
    ]
    assert strip_resource_grids(snaps) is True
    for snap in snaps:
        assert "food" not in snap
        assert "fuel" not in snap


def test_default_demo_respects_scenario_snapshot_interval() -> None:
    from anthropos.models.api_override import RunConfigOverride, SimulationConfigOverride

    override = SimulationConfigOverride(
        run=RunConfigOverride(seed=7, ticks=120, export=None),
    )
    cfg = resolve_config("interactive_demonstration", 7, 120, override)
    assert cfg.run.snapshot_interval == 2


def test_default_demo_through_worker_path_fits_budget() -> None:
    from anthropos.models.api_override import RunConfigOverride, SimulationConfigOverride

    override = SimulationConfigOverride(
        decision_ruleset="normalized",
        run=RunConfigOverride(seed=7, ticks=120, export=None),
    )
    cfg = resolve_config("interactive_demonstration", 7, 120, override)
    result = run_experiment(cfg, enforce_response_budget=False)
    envelope = {
        **result,
        "deterministic": {
            **result["deterministic"],
            "executed_config": cfg.model_dump(mode="json"),
        },
    }
    out = enforce_http_experiment_envelope(
        envelope,
        10_000_000,
        snapshot_interval=cfg.run.snapshot_interval,
    )
    size = len(json.dumps(out, separators=(",", ":")).encode("utf-8"))
    assert size <= 10_000_000
    frames = out["deterministic"]["snapshots"]
    assert len(frames) >= 60
    assert frames[0]["tick"] <= frames[-1]["tick"]
    living = frames[10]["agents"]
    assert any(a.get("reproductive_drive") is not None for a in living)