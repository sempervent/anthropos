#!/usr/bin/env python3
"""Bounded Phase II experimental campaign (summary-only)."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from anthropos.experiments.runner import run_experiment
from anthropos.models.config import SimulationConfig
from anthropos.models.societas import ExportDetailLevel, ModelRuleset, MechanismSwitches


def _run_variant(name: str, cfg: SimulationConfig, seeds: list[int], ticks: int) -> dict:
    pops: list[int] = []
    deaths: list[int] = []
    repro_success: list[int] = []
    for seed in seeds:
        c = cfg.model_copy(deep=True)
        c.run.seed = seed
        c.run.ticks = ticks
        c.run.export.detail_level = ExportDetailLevel.SUMMARY
        c.run.export.include_events = False
        c.run.export.include_snapshots = False
        out = run_experiment(c)
        m = out["deterministic"]["metrics"]
        pops.append(int(m.get("final", {}).get("population", 0)))
        deaths.append(int(m.get("cumulative_deaths", 0)))
        repro_success.append(int(m.get("demographics", {}).get("reproduction_successes", 0)))
    return {
        "variant": name,
        "ticks": ticks,
        "seeds": seeds,
        "population": {
            "mean": statistics.mean(pops),
            "median": statistics.median(pops),
            "stdev": statistics.pstdev(pops) if len(pops) > 1 else 0.0,
            "values": pops,
        },
        "deaths": {"mean": statistics.mean(deaths), "values": deaths},
        "reproduction_success": {"mean": statistics.mean(repro_success), "values": repro_success},
        "extinction_rate": sum(1 for p in pops if p == 0) / len(pops),
    }


def main() -> None:
    seeds = list(range(1, 11))
    ticks_list = [500, 1000]
    out_dir = Path("experiments/phase2-campaign")
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []

    base_p2 = SimulationConfig()
    base_p2.mechanisms = MechanismSwitches(
        social_memory=False,
        individual_learning=False,
        knowledge_sharing=False,
        parental_instruction=False,
        cooperative_gathering=False,
    )
    results.append(_run_variant("A_phase2_hardening_only", base_p2, seeds, 500))

    legacy = SimulationConfig(model_ruleset=ModelRuleset.PHASE1_LEGACY)
    results.append(_run_variant("A_phase1_legacy_ruleset", legacy, seeds, 500))

    mem_on = SimulationConfig()
    mem_on.mechanisms.social_memory = True
    mem_off = SimulationConfig()
    mem_off.mechanisms.social_memory = False
    results.append(_run_variant("B_memory_on", mem_on, seeds, 500))
    results.append(_run_variant("B_memory_off", mem_off, seeds, 500))

    learn_on = SimulationConfig()
    learn_off = SimulationConfig()
    learn_off.mechanisms.individual_learning = False
    results.append(_run_variant("C_learning_on", learn_on, seeds, 500))
    results.append(_run_variant("C_learning_off", learn_off, seeds, 500))

    cult_on = SimulationConfig()
    cult_off = SimulationConfig()
    cult_off.mechanisms.parental_instruction = False
    results.append(_run_variant("D_parental_on", cult_on, seeds, 500))
    results.append(_run_variant("D_parental_off", cult_off, seeds, 500))

    frag = SimulationConfig()
    frag.world.fragmentation = 0.75
    connected = SimulationConfig()
    connected.world.fragmentation = 0.0
    results.append(_run_variant("E_fragmented", frag, seeds, 500))
    results.append(_run_variant("E_connected", connected, seeds, 500))

    coop_off = SimulationConfig()
    coop_off.mechanisms.cooperative_gathering = False
    coop_on = SimulationConfig()
    coop_on.cooperation.base_yield_bonus = 0.0
    coop_adv = SimulationConfig()
    coop_adv.cooperation.base_yield_bonus = 0.25
    results.append(_run_variant("F_coop_disabled", coop_off, seeds, 500))
    results.append(_run_variant("F_coop_no_bonus", coop_on, seeds, 500))
    results.append(_run_variant("F_coop_with_bonus", coop_adv, seeds, 500))

    for ticks in ticks_list:
        demo = SimulationConfig()
        demo.run.ticks = ticks
        results.append(_run_variant(f"demographic_baseline_{ticks}", demo, seeds, ticks))

    (out_dir / "campaign_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()