"""Headless experiment execution and export."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from anthropos import SIMULATION_SCHEMA_VERSION, __version__
from anthropos.experiments.export import (
    build_deterministic_payload,
    enforce_result_size_limit,
)
from anthropos.experiments.scenarios import resolve_config
from anthropos.models.config import SimulationConfig
from anthropos.models.societas import ExportDetailLevel
from anthropos.simulation.engine import Simulation


def _git_revision() -> str | None:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def source_revision() -> str | None:
    env = os.environ.get("ANTHROPOS_SOURCE_REVISION", "").strip()
    if env:
        return env
    return _git_revision()


def run_experiment(
    config: SimulationConfig,
    export_events: bool | None = None,
    detail_level: ExportDetailLevel | None = None,
    *,
    enforce_response_budget: bool = True,
) -> dict[str, Any]:
    if detail_level is not None:
        config = config.model_copy(deep=True)
        config.run.export.detail_level = detail_level
    if export_events is not None:
        config = config.model_copy(deep=True)
        config.run.export.include_events = export_events
    sim = Simulation(config)
    sim.run()
    det = build_deterministic_payload(
        sim,
        config.model_dump(mode="json"),
        SIMULATION_SCHEMA_VERSION,
        __version__,
        source_revision(),
        export_events if export_events is not None else config.run.export.include_events,
        config.run.export.include_decision_traces,
    )
    result: dict[str, Any] = {
        "deterministic": det,
        "nondeterministic_metadata": {
            "exported_at": datetime.now(UTC).isoformat(),
            "host": platform.platform(),
            "python": sys.version,
        },
    }
    if not enforce_response_budget:
        return result
    return enforce_result_size_limit(
        result,
        config.run.export.max_response_bytes,
        snapshot_interval=config.run.snapshot_interval,
    )


def write_experiment(output_dir: Path, payload: dict[str, Any]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "experiment.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    det = payload["deterministic"]
    (output_dir / "metrics.json").write_text(
        json.dumps(det["metrics"], indent=2), encoding="utf-8"
    )
    events = det.get("events", [])
    if events:
        with (output_dir / "events.jsonl").open("w", encoding="utf-8") as f:
            for ev in events:
                f.write(json.dumps(ev) + "\n")


def batch_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    pops: list[int] = []
    deaths: list[int] = []
    exchanges: list[int] = []
    for r in results:
        m = r["deterministic"]["metrics"]
        final = m.get("final") or {}
        pops.append(int(final.get("population", 0)))
        deaths.append(int(m.get("cumulative_deaths", 0)))
        exchanges.append(int(m.get("exchange_success", 0)))
    n = len(results)
    if n == 0:
        return {"runs": 0}
    return {
        "runs": n,
        "population": {
            "mean": sum(pops) / n,
            "min": min(pops),
            "max": max(pops),
            "values": pops,
        },
        "cumulative_deaths": {
            "mean": sum(deaths) / n,
            "min": min(deaths),
            "max": max(deaths),
            "values": deaths,
        },
        "exchange_success": {
            "mean": sum(exchanges) / n,
            "min": min(exchanges),
            "max": max(exchanges),
            "values": exchanges,
        },
    }


def _run_batch_seed(
    scenario: str | None,
    seed: int,
    ticks: int | None,
    output_root: str,
) -> tuple[int, dict[str, Any]]:
    cfg = resolve_config(scenario, seed, ticks, None)
    payload = run_experiment(cfg)
    out = Path(output_root) / f"seed-{seed}"
    write_experiment(out, payload)
    return seed, payload


def run_batch(
    scenario: str | None,
    seeds: list[int],
    ticks: int | None,
    output_root: Path,
    base_config: SimulationConfig | None = None,
    *,
    workers: int = 1,
) -> dict[str, Any]:
    if base_config is not None:
        workers = 1
    workers = max(1, workers)
    results_by_seed: dict[int, dict[str, Any]] = {}
    output_root.mkdir(parents=True, exist_ok=True)
    if workers == 1:
        for seed in seeds:
            cfg = resolve_config(scenario, seed, ticks, base_config)
            payload = run_experiment(cfg)
            write_experiment(output_root / f"seed-{seed}", payload)
            results_by_seed[seed] = payload
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(
                    _run_batch_seed,
                    scenario,
                    seed,
                    ticks,
                    str(output_root),
                ): seed
                for seed in seeds
            }
            for fut in as_completed(futures):
                seed, payload = fut.result()
                results_by_seed[seed] = payload
    results = [results_by_seed[s] for s in seeds if s in results_by_seed]
    summary = batch_summary(results)
    summary["workers"] = workers
    (output_root / "batch_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary