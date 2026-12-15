#!/usr/bin/env python3
"""Sample candidate utility distributions across decision rulesets (seed 8, 120 ticks)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from statistics import median

from anthropos.experiments.scenarios import get_scenario
from anthropos.models.config import SimulationConfig
from anthropos.models.decision import DecisionRuleset
from anthropos.simulation.engine import Simulation


def _collect(ruleset: DecisionRuleset, label: str) -> dict:
    if ruleset == DecisionRuleset.SOCIETAS_LEGACY:
        cfg = SimulationConfig()
    else:
        cfg = get_scenario("multigenerational_reference")
        cfg.decision_ruleset = ruleset
        if ruleset == DecisionRuleset.NORMALIZED:
            cfg.demography.legacy_competitor_cap = False
            cfg.demography.drive.opportunity_utility_bonus = 0.0
    cfg.run.seed = 8
    cfg.run.ticks = 120
    sim = Simulation(cfg)
    by_action: dict[str, list[float]] = defaultdict(list)
    winners: dict[str, int] = defaultdict(int)
    sim.run()
    for agent in sim.agents.values():
        if not agent.alive:
            continue
        for row in agent.last_decision_utilities or []:
            by_action[row["action"]].append(float(row["utility"]))
        if agent.last_decision_utilities:
            winners[agent.last_decision_utilities[0]["action"]] += 1
    summary: dict[str, object] = {"label": label, "ruleset": ruleset.value, "actions": {}}
    for action, vals in sorted(by_action.items()):
        s = sorted(vals)
        summary["actions"][action] = {
            "candidates": len(s),
            "min": round(s[0], 4),
            "p50": round(median(s), 4),
            "max": round(s[-1], 4),
            "selections": winners.get(action, 0),
        }
    return summary


def main() -> None:
    out = Path("experiments/stabilitas-screening/utility_audit_seed8.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        _collect(DecisionRuleset.SOCIETAS_LEGACY, "societas_legacy"),
        _collect(DecisionRuleset.VITA_EXPERIMENTAL, "vita_experimental"),
        _collect(DecisionRuleset.NORMALIZED, "normalized"),
    ]
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(out.read_text())


if __name__ == "__main__":
    main()