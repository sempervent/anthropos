#!/usr/bin/env python3
"""Demographic diagnosis for seed 42 baseline."""

from __future__ import annotations

import json
from pathlib import Path

from anthropos.models.config import SimulationConfig
from anthropos.simulation.engine import Simulation


def run_once(ticks: int, seed: int = 42) -> dict:
    cfg = SimulationConfig()
    cfg.run.ticks = ticks
    cfg.run.seed = seed
    sim = Simulation(cfg)
    sim.run()
    d = sim.demographics.summary()
    m = sim.metrics_collector_summary()
    return {
        "ticks": ticks,
        "seed": seed,
        "final_population": len(sim._living()),
        "termination": sim.termination.value if sim.termination else None,
        "metrics_deaths": m.get("cumulative_deaths"),
        "death_causes": m.get("death_causes"),
        "demographics": d,
        "reproduction_pipeline": m.get("reproduction_pipeline"),
    }


def main() -> None:
    reports = [run_once(t) for t in (200, 500, 1000)]
    out = Path("experiments/demographic-investigation.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(reports, indent=2), encoding="utf-8")
    print(out.read_text())


if __name__ == "__main__":
    main()