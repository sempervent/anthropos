#!/usr/bin/env python3
"""Reproducible simulation benchmarks (CELERITAS)."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from anthropos.experiments.export import envelope_bytes
from anthropos.experiments.runner import run_experiment, source_revision
from anthropos.experiments.scenarios import get_scenario
from anthropos.models.decision import DecisionRuleset
from anthropos.models.societas import ExportDetailLevel


@dataclass
class Workload:
    key: str
    scenario: str
    seed: int
    ticks: int
    detail: ExportDetailLevel
    snapshot_interval: int | None = None
    decision_ruleset: DecisionRuleset | None = None


WORKLOADS: list[Workload] = [
    Workload("A", "interactive_demonstration", 7, 120, ExportDetailLevel.STANDARD),
    Workload("B", "baseline", 42, 500, ExportDetailLevel.STANDARD),
    Workload(
        "C",
        "multigenerational_reference",
        102,
        2000,
        ExportDetailLevel.STANDARD,
        snapshot_interval=20,
        decision_ruleset=DecisionRuleset.NORMALIZED,
    ),
    Workload(
        "D",
        "multigenerational_reference",
        102,
        2000,
        ExportDetailLevel.SUMMARY,
        snapshot_interval=20,
        decision_ruleset=DecisionRuleset.NORMALIZED,
    ),
    Workload(
        "E",
        "baseline",
        17,
        320,
        ExportDetailLevel.FULL,
        decision_ruleset=DecisionRuleset.NORMALIZED,
    ),
    Workload("F", "baseline", 88, 1200, ExportDetailLevel.SUMMARY),
]


def _config_hash(cfg_dump: dict[str, Any]) -> str:
    raw = json.dumps(cfg_dump, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _cpu_model() -> str:
    try:
        if sys.platform == "darwin":
            out = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True)
            return out.strip()
        with Path("/proc/cpuinfo").open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    return platform.processor() or "unknown"


def _build_config(w: Workload):
    cfg = get_scenario(w.scenario)
    if w.decision_ruleset is not None:
        cfg.decision_ruleset = w.decision_ruleset
    cfg.run.seed = w.seed
    cfg.run.ticks = w.ticks
    cfg.run.export.detail_level = w.detail
    if w.snapshot_interval is not None:
        cfg.run.snapshot_interval = w.snapshot_interval
    return cfg


def _run_workload(w: Workload, *, budget: bool) -> dict[str, Any]:
    cfg = _build_config(w)
    cfg_dump = cfg.model_dump(mode="json")
    t0 = time.perf_counter()
    c0 = time.process_time()
    peak_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result = run_experiment(cfg, enforce_response_budget=budget)
    wall = time.perf_counter() - t0
    cpu = time.process_time() - c0
    peak_after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    det = result["deterministic"]
    snaps = det.get("snapshots") or []
    events = det.get("events") or []
    lh = det.get("life_history") or {}
    final = det.get("metrics", {}).get("final") or {}
    return {
        "workload": w.key,
        "scenario": w.scenario,
        "seed": w.seed,
        "ticks": w.ticks,
        "export": w.detail.value,
        "snapshot_interval": cfg.run.snapshot_interval,
        "config_hash": _config_hash(cfg_dump),
        "wall_seconds": round(wall, 4),
        "cpu_seconds": round(cpu, 4),
        "peak_rss_kb": max(peak_before, peak_after),
        "termination": det.get("termination"),
        "final_tick": det.get("final_tick"),
        "population_final": final.get("population"),
        "births_cumulative": det.get("metrics", {}).get("cumulative_births"),
        "deaths_cumulative": det.get("metrics", {}).get("cumulative_deaths"),
        "max_generation": final.get("max_generation"),
        "snapshot_count": len(snaps),
        "event_count": len(events),
        "life_history_individuals": lh.get("individual_count"),
        "registry_complete": lh.get("registry_complete"),
        "response_bytes": envelope_bytes(result),
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="ANTHROPOS simulation benchmarks")
    parser.add_argument(
        "--workloads",
        default="A,B,C,D,E,F",
        help="Comma-separated workload keys (default: all)",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=1,
        help="Repeat each workload for median timing",
    )
    parser.add_argument(
        "--no-budget",
        action="store_true",
        help="Skip HTTP response budget enforcement (engine-only timing)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("experiments/celeritas-benchmark/summary.json"),
    )
    args = parser.parse_args()
    keys = {k.strip().upper() for k in args.workloads.split(",") if k.strip()}
    selected = [w for w in WORKLOADS if w.key in keys]

    meta = {
        "source_revision": source_revision(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_model": _cpu_model(),
        "cpu_count": os.cpu_count(),
    }
    rows: list[dict[str, Any]] = []
    for w in selected:
        samples = [
            _run_workload(w, budget=not args.no_budget) for _ in range(max(1, args.runs))
        ]
        wall = [s["wall_seconds"] for s in samples]
        rows.append(
            {
                **samples[-1],
                "runs": len(samples),
                "wall_median": sorted(wall)[len(wall) // 2],
                "wall_min": min(wall),
                "wall_max": max(wall),
            }
        )

    out_doc = {"meta": meta, "results": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out_doc, indent=2), encoding="utf-8")
    print(json.dumps(out_doc, indent=2))


if __name__ == "__main__":
    main()