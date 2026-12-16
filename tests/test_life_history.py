"""Life-history registry construction and ancestry validation."""

from __future__ import annotations

from anthropos.experiments.life_history import LIFE_HISTORY_SCHEMA_VERSION, validate_ancestry
from anthropos.experiments.runner import run_experiment
from anthropos.experiments.scenarios import resolve_config


def test_registry_includes_deceased_individuals() -> None:
    cfg = resolve_config("baseline", 42, 80, None)
    result = run_experiment(cfg, enforce_response_budget=False)
    reg = result["deterministic"]["life_history"]
    assert reg["schema_version"] == LIFE_HISTORY_SCHEMA_VERSION
    assert reg["registry_complete"] is True
    assert reg["individual_count"] > 0
    catalog = result["deterministic"].get("agent_catalog") or {}
    cat_ids = {int(k) for k in catalog}
    assert cat_ids.issuperset(int(k) for k in reg["individuals"])


def test_validate_ancestry_detects_missing_parent() -> None:
    individuals = {
        1: {
            "id": 1,
            "parent_ids": [99, None],
            "generation": 1,
            "birth_tick": 5,
        },
        2: {"id": 2, "parent_ids": [1, None], "generation": 2, "birth_tick": 10},
    }
    warnings = validate_ancestry(individuals)
    assert any("missing parent 99" in w for w in warnings)