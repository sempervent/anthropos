#!/usr/bin/env python3
"""cProfile driver for hot-path investigation (CELERITAS)."""

from __future__ import annotations

import cProfile
import io
import pstats
import sys
from pathlib import Path

from anthropos.experiments.runner import run_experiment
from anthropos.experiments.scenarios import get_scenario
from anthropos.models.decision import DecisionRuleset
from anthropos.models.societas import ExportDetailLevel


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", default="multigenerational_reference")
    parser.add_argument("--seed", type=int, default=102)
    parser.add_argument("--ticks", type=int, default=2000)
    parser.add_argument("--detail", default="standard", choices=["summary", "standard", "full"])
    parser.add_argument("--snapshot-interval", type=int, default=20)
    parser.add_argument("--sort", default="cumulative")
    parser.add_argument("--lines", type=int, default=40)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("experiments/celeritas-benchmark/profile-multigen.txt"),
    )
    args = parser.parse_args()

    cfg = get_scenario(args.scenario)
    cfg.decision_ruleset = DecisionRuleset.NORMALIZED
    cfg.run.seed = args.seed
    cfg.run.ticks = args.ticks
    cfg.run.snapshot_interval = args.snapshot_interval
    cfg.run.export.detail_level = ExportDetailLevel(args.detail)

    profiler = cProfile.Profile()
    profiler.enable()
    run_experiment(cfg, enforce_response_budget=False)
    profiler.disable()

    stream = io.StringIO()
    stats = pstats.Stats(profiler, stream=stream)
    stats.sort_stats(args.sort)
    stats.print_stats(args.lines)
    text = stream.getvalue()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()