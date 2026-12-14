#!/usr/bin/env python3
"""Frozen multigenerational candidate validation (seeds 101-110 @ 2000 ticks)."""

from __future__ import annotations

import json
from pathlib import Path

from anthropos.experiments.scenarios import get_scenario
from anthropos.experiments.runner import run_experiment
from anthropos.models.decision import DecisionRuleset
from anthropos.models.societas import ExportDetailLevel


def frozen_candidate():
    cfg = get_scenario("multigenerational_reference")
    cfg.decision_ruleset = DecisionRuleset.NORMALIZED
    cfg.demography.legacy_competitor_cap = False
    cfg.demography.drive.opportunity_utility_bonus = 0.0
    cfg.run.ticks = 2000
    cfg.run.export.detail_level = ExportDetailLevel.SUMMARY
    return cfg


def main() -> None:
    out = Path("experiments/stabilitas-validation/summary.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for seed in range(101, 111):
        cfg = frozen_candidate()
        cfg.run.seed = seed
        payload = run_experiment(cfg)
        det = payload["deterministic"]
        m = det["metrics"]
        dem = m.get("demographics", {})
        rows.append(
            {
                "seed": seed,
                "decision_ruleset": det["config"].get("decision_ruleset"),
                "termination": det["termination"],
                "final_population": det.get("final_state", {}).get("population"),
                "reproduction_successes": dem.get("reproduction_successes"),
                "max_generation": dem.get("max_generation_observed"),
                "juvenile_deaths": dem.get("juvenile_deaths"),
                "living_max_generation": dem.get("max_generation_observed")
                if det.get("final_state", {}).get("population")
                else 0,
            }
        )
        out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(out.read_text())


if __name__ == "__main__":
    main()