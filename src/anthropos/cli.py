"""Command-line interface for headless experiments."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from anthropos.experiments.plan import ExperimentPlan, run_plan
from anthropos.experiments.runner import run_batch, run_experiment, write_experiment
from anthropos.experiments.scenarios import list_scenarios, resolve_config
from anthropos.models.config import SimulationConfig


def parse_seed_range(spec: str) -> list[int]:
    """
    Supported forms:
    - 42
    - 1,2,3
    - 1:10  (inclusive)
  """
    spec = spec.strip()
    if re.fullmatch(r"\d+", spec):
        return [int(spec)]
    if "," in spec:
        return [int(s.strip()) for s in spec.split(",")]
    m = re.fullmatch(r"(\d+):(\d+)", spec)
    if m:
        start, end = int(m.group(1)), int(m.group(2))
        if end < start:
            msg = "Invalid seed range: end < start"
            raise ValueError(msg)
        return list(range(start, end + 1))
    msg = f"Unsupported seed syntax: {spec}"
    raise ValueError(msg)


def cmd_run(args: argparse.Namespace) -> int:
    cfg = resolve_config(args.scenario, args.seed, args.ticks, None)
    if args.config:
        overrides = SimulationConfig.model_validate_json(Path(args.config).read_text())
        cfg = resolve_config(args.scenario, args.seed, args.ticks, overrides)
    payload = run_experiment(cfg)
    out = Path(args.output)
    write_experiment(out, payload)
    print(json.dumps({"output": str(out), "termination": payload["deterministic"]["termination"]}))
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    seeds = parse_seed_range(args.seeds)
    summary = run_batch(
        args.scenario,
        seeds,
        args.ticks,
        Path(args.output),
        None,
        workers=max(1, args.workers),
    )
    print(json.dumps(summary, indent=2))
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    plan = ExperimentPlan.model_validate_json(Path(args.plan).read_text())
    summary = run_plan(plan)
    print(json.dumps({"runs": len(summary["runs"]), "output": plan.output_dir}))
    return 0


def cmd_scenarios(_: argparse.Namespace) -> int:
    print(json.dumps([s.model_dump() for s in list_scenarios()], indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="anthropos", description="ANTHROPOS experiment CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run a single experiment")
    p_run.add_argument("--scenario", default="baseline")
    p_run.add_argument("--seed", type=int, default=42)
    p_run.add_argument("--ticks", type=int, default=500)
    p_run.add_argument("--output", required=True)
    p_run.add_argument("--config", help="Optional JSON config file")
    p_run.set_defaults(func=cmd_run)

    p_batch = sub.add_parser("batch", help="Run experiments across seeds")
    p_batch.add_argument("--scenario", default="baseline")
    p_batch.add_argument("--seeds", default="1:10")
    p_batch.add_argument("--ticks", type=int, default=500)
    p_batch.add_argument("--output", required=True)
    p_batch.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Parallel worker processes for independent seeds (default: 1)",
    )
    p_batch.set_defaults(func=cmd_batch)

    p_sc = sub.add_parser("scenarios", help="List built-in scenarios")
    p_sc.set_defaults(func=cmd_scenarios)

    p_plan = sub.add_parser("plan", help="Execute a JSON experiment plan")
    p_plan.add_argument("--plan", required=True, help="Path to experiment plan JSON")
    p_plan.set_defaults(func=cmd_plan)

    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())