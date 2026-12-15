#!/usr/bin/env python3
"""Record deterministic metric digests for regression (simulation state, not export wrappers)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from anthropos.experiments.scenarios import get_scenario
from anthropos.experiments.runner import run_experiment
from anthropos.models.decision import DecisionRuleset
from anthropos.models.societas import ExportDetailLevel


def _digest(label: str, payload: dict) -> dict:
    det = payload["deterministic"]
    core = {
        "label": label,
        "seed": det["seed"],
        "termination": det["termination"],
        "final_tick": det["final_tick"],
        "metrics_final": det["metrics"].get("final"),
        "demographics": det["metrics"].get("demographics"),
    }
    raw = json.dumps(core, sort_keys=True, separators=(",", ":"))
    return {"label": label, "sha256": hashlib.sha256(raw.encode()).hexdigest(), "core": core}


def main() -> None:
    rows = []
    base_cfg = get_scenario("baseline")
    base_cfg.run.seed = 42
    base_cfg.run.ticks = 80
    base_cfg.run.export.detail_level = ExportDetailLevel.SUMMARY
    rows.append(_digest("legacy_baseline_42", run_experiment(base_cfg)))

    mg = get_scenario("multigenerational_reference")
    mg.decision_ruleset = DecisionRuleset.NORMALIZED
    mg.run.seed = 102
    mg.run.ticks = 120
    mg.run.export.detail_level = ExportDetailLevel.SUMMARY
    rows.append(_digest("normalized_multigen_102", run_experiment(mg)))

    out = Path("experiments/digest-baseline/simulation_digests.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(out.read_text())


if __name__ == "__main__":
    main()