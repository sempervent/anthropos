#!/usr/bin/env python3
"""Reproducible default experiment benchmark."""

from __future__ import annotations

import json
import platform
import sys
import time
from pathlib import Path

from anthropos.experiments.runner import run_experiment
from anthropos.models.config import SimulationConfig
from anthropos.models.societas import ExportDetailLevel
from anthropos.models.societas import ExportDetailLevel


def main() -> None:
    cfg = SimulationConfig()
    start = time.perf_counter()
    payload = run_experiment(cfg, export_events=False, detail_level=ExportDetailLevel.STANDARD)
    elapsed = time.perf_counter() - start
    det = payload["deterministic"]
    out = Path("experiments/benchmark-latest.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "host": platform.platform(),
        "python": sys.version.split()[0],
        "world_width": cfg.world.width,
        "world_height": cfg.world.height,
        "initial_population": cfg.agents.initial_population,
        "ticks": cfg.run.ticks,
        "seed": cfg.run.seed,
        "snapshot_interval": cfg.run.snapshot_interval,
        "wall_clock_seconds": round(elapsed, 4),
        "approx_output_bytes": len(json.dumps(payload)),
        "termination": det["termination"],
        "final_population": det["metrics"]["final"].get("population"),
    }
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()