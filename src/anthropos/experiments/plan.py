"""Machine-readable experiment plan execution with resumption."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from anthropos.experiments.runner import run_experiment, write_experiment
from anthropos.experiments.scenarios import resolve_config
from anthropos.models.config import SimulationConfig
from anthropos.models.societas import ExportDetailLevel, ModelRuleset
from anthropos.models.vita import (
    DemographyPreset,
    agent_overrides_for_preset,
    apply_demography_preset,
)


class ExperimentVariant(BaseModel):
    name: str
    demography_preset: DemographyPreset | None = None
    model_ruleset: ModelRuleset = ModelRuleset.PHASE2
    mechanism_overrides: dict[str, bool] = Field(default_factory=dict)
    config_overrides: dict[str, Any] = Field(default_factory=dict)


class ExperimentPlan(BaseModel):
    plan_id: str
    schema_version: str = "2.0.0"
    base_scenario: str = "baseline"
    seeds: list[int]
    tick_limits: list[int] = Field(default_factory=lambda: [500])
    variants: list[ExperimentVariant]
    export_detail: ExportDetailLevel = ExportDetailLevel.SUMMARY
    output_dir: str = "experiments/vita-campaign"
    resume: bool = True


def config_hash(cfg: SimulationConfig) -> str:
    blob = json.dumps(cfg.model_dump(mode="json"), sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def build_variant_config(
    plan: ExperimentPlan, variant: ExperimentVariant, seed: int, ticks: int
) -> SimulationConfig:
    cfg = resolve_config(plan.base_scenario, seed, ticks, None)
    cfg.model_ruleset = variant.model_ruleset
    if variant.demography_preset is not None:
        cfg.demography = apply_demography_preset(cfg.demography, variant.demography_preset)
        overrides = agent_overrides_for_preset(variant.demography_preset)
        if overrides:
            cfg.agents = cfg.agents.model_copy(update=overrides)
        cfg.demography.preset = variant.demography_preset
    for key, val in variant.mechanism_overrides.items():
        if hasattr(cfg.mechanisms, key):
            setattr(cfg.mechanisms, key, val)
    if variant.config_overrides:
        merged = cfg.model_dump()
        for path, val in variant.config_overrides.items():
            parts = path.split(".")
            cur: dict[str, Any] = merged
            for p in parts[:-1]:
                cur = cur[p]
            cur[parts[-1]] = val
        cfg = SimulationConfig.model_validate(merged)
    cfg.run.export.detail_level = plan.export_detail
    return cfg


def run_plan(plan: ExperimentPlan) -> dict[str, Any]:
    root = Path(plan.output_dir)
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / "plan_manifest.json"
    completed: dict[str, bool] = {}
    if plan.resume and manifest_path.exists():
        completed = json.loads(manifest_path.read_text()).get("completed", {})

    results: list[dict[str, Any]] = []
    for variant in plan.variants:
        for ticks in plan.tick_limits:
            for seed in plan.seeds:
                cfg = build_variant_config(plan, variant, seed, ticks)
                run_id = f"{variant.name}__t{ticks}__s{seed}"
                key = f"{run_id}:{config_hash(cfg)}"
                out = root / variant.name / f"ticks-{ticks}" / f"seed-{seed}"
                if plan.resume and completed.get(key):
                    results.append({"run_id": run_id, "status": "skipped", "output": str(out)})
                    continue
                payload = run_experiment(cfg, detail_level=plan.export_detail)
                write_experiment(out, payload)
                completed[key] = True
                metrics = payload["deterministic"]["metrics"]
                dem = metrics.get("demographics", {})
                pipe = metrics.get("reproduction_pipeline", {})
                final_agents = payload["deterministic"]["final_state"].get("agents", [])
                final_pop = len([a for a in final_agents if a.get("alive")])
                results.append(
                    {
                        "run_id": run_id,
                        "status": "completed",
                        "output": str(out),
                        "termination": payload["deterministic"]["termination"],
                        "final_population": final_pop,
                        "reproduction_successes": dem.get("reproduction_successes", 0),
                        "max_generation": dem.get("max_generation_observed", 0),
                        "pipeline_succeeded": pipe.get("stages", {}).get("succeeded", 0),
                        "config_hash": config_hash(cfg),
                    }
                )

    summary = {
        "plan_id": plan.plan_id,
        "executed_at": datetime.now(UTC).isoformat(),
        "runs": results,
        "completed_keys": list(completed.keys()),
    }
    (root / "campaign_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    manifest_path.write_text(
        json.dumps({"plan_id": plan.plan_id, "completed": completed}, indent=2),
        encoding="utf-8",
    )
    return summary