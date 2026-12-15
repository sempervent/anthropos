#!/usr/bin/env python3
"""STABILITAS iteration-2 screening (seeds 1, 8, 20 @ 1000 ticks)."""

from __future__ import annotations

import json
from pathlib import Path

from anthropos.experiments.scenarios import get_scenario
from anthropos.models.config import SimulationConfig
from anthropos.models.decision import DecisionRuleset
from anthropos.models.societas import ExportDetailLevel
from anthropos.experiments.runner import run_experiment


def _summary(label: str, payload: dict) -> dict:
    det = payload["deterministic"]
    m = det["metrics"]
    dem = m.get("demographics", {})
    pipe = m.get("reproduction_pipeline", {})
    return {
        "label": label,
        "seed": det["config"]["run"]["seed"],
        "decision_ruleset": det["config"].get("decision_ruleset"),
        "termination": det["termination"],
        "final_population": det.get("final_state", {}).get("population")
        or len([a for a in det.get("final_state", {}).get("agents", []) if a.get("alive")]),
        "reproduction_successes": dem.get("reproduction_successes"),
        "max_generation": dem.get("max_generation_observed"),
        "juvenile_deaths": dem.get("juvenile_deaths"),
        "by_generation": pipe.get("by_generation", {}),
    }


def main() -> None:
    seeds = [1, 8, 20]
    out = Path("experiments/stabilitas-screening/summary.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for seed in seeds:
        base = SimulationConfig()
        base.run.seed = seed
        base.run.ticks = 1000
        base.run.export.detail_level = ExportDetailLevel.SUMMARY
        rows.append(_summary("societas_legacy", run_experiment(base)))

        mg = get_scenario("multigenerational_reference")
        mg.run.seed = seed
        mg.run.ticks = 1000
        mg.run.export.detail_level = ExportDetailLevel.SUMMARY
        rows.append(_summary("vita_multigen", run_experiment(mg)))

        norm = get_scenario("multigenerational_reference")
        norm.decision_ruleset = DecisionRuleset.NORMALIZED
        norm.demography.legacy_competitor_cap = False
        norm.demography.drive.opportunity_utility_bonus = 0.0
        norm.run.seed = seed
        norm.run.ticks = 1000
        norm.run.export.detail_level = ExportDetailLevel.SUMMARY
        rows.append(_summary("normalized_multigen", run_experiment(norm)))

    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(out.read_text())


if __name__ == "__main__":
    main()