#!/usr/bin/env python3
"""Stage C reference runs for STABILITAS reporting."""

from __future__ import annotations

import json
from pathlib import Path

from anthropos.experiments.scenarios import get_scenario
from anthropos.models.config import SimulationConfig
from anthropos.simulation.engine import Simulation


def run_cfg(cfg: SimulationConfig, label: str) -> dict:
    sim = Simulation(cfg)
    sim.run()
    pipe = sim.reproduction_pipeline.summary()
    dem = sim.demographics.summary(sim.tick)
    return {
        "label": label,
        "seed": cfg.run.seed,
        "ticks": cfg.run.ticks,
        "termination": sim.termination.value if sim.termination else None,
        "final_population": len(sim._living()),
        "reproduction_successes": dem.get("reproduction_successes"),
        "max_generation": dem.get("max_generation_observed"),
        "reproduction_pipeline": pipe,
        "death_causes": sim.metrics_collector.death_causes,
    }


def main() -> None:
    out_dir = Path("experiments/stabilitas-reference")
    out_dir.mkdir(parents=True, exist_ok=True)
    reports = []

    base = SimulationConfig()
    base.run.seed = 42
    base.run.ticks = 500
    reports.append(run_cfg(base, "societas_baseline_42_500"))

    for seed in (1, 8, 20):
        mg = get_scenario("multigenerational_reference")
        mg.run.seed = seed
        mg.run.ticks = 1000
        reports.append(run_cfg(mg, f"multigen_reference_s{seed}_1000"))

    path = out_dir / "reference_runs.json"
    path.write_text(json.dumps(reports, indent=2), encoding="utf-8")
    print(path.read_text())


if __name__ == "__main__":
    main()