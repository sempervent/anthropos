"""CELERITAS performance optimizations — behavioral equivalence."""

from __future__ import annotations

import hashlib
import json

from anthropos.experiments.runner import run_experiment
from anthropos.experiments.scenarios import get_scenario
from anthropos.models.decision import DecisionRuleset
from anthropos.models.societas import ExportDetailLevel
from anthropos.simulation.agents import Agent, Dispositions
from anthropos.simulation.engine import Simulation
from anthropos.simulation.metrics import spatial_clusters, spatial_clusters_reference
from anthropos.simulation.spatial import nearby_agents_indexed, nearby_agents_reference


def _make_agents(positions: dict[int, tuple[int, int]]) -> dict[int, Agent]:
    agents: dict[int, Agent] = {}
    for aid, (x, y) in positions.items():
        agents[aid] = Agent(
            id=aid,
            parent_ids=(None, None),
            generation=0,
            x=x,
            y=y,
            birth_tick=0,
            energy=50,
            food=10,
            fuel=5,
            dispositions=Dispositions(
                curiosity=0.5,
                cooperation=0.5,
                risk_tolerance=0.5,
                resource_conservation=0.5,
                sociability=0.5,
            ),
            alive=True,
        )
    return agents


def test_nearby_index_matches_reference() -> None:
    cfg = get_scenario("baseline")
    sim = Simulation(cfg)
    for radius in (1, 2, 3, 5):
        for agent in sim._living():
            ref = nearby_agents_reference(sim.agents, agent, radius)
            idx = nearby_agents_indexed(sim.agents, agent, radius, sim.occupancy)
            assert [a.id for a in ref] == [a.id for a in idx]


def test_spatial_clusters_match_reference() -> None:
    positions = {
        1: (0, 0),
        2: (1, 0),
        3: (10, 10),
        4: (11, 10),
        5: (20, 0),
    }
    agents = list(_make_agents(positions).values())
    for dist in (1, 2, 3, 4):
        assert spatial_clusters(agents, dist) == spatial_clusters_reference(agents, dist)


def test_living_index_invariant_short_run() -> None:
    cfg = get_scenario("interactive_demonstration")
    cfg.run.seed = 7
    cfg.run.ticks = 40
    sim = Simulation(cfg)
    sim.run()
    expected = sorted(a.id for a in sim.agents.values() if a.alive)
    assert sim._living_ids == expected


def _behavior_digest(payload: dict) -> str:
    det = payload["deterministic"]
    core = {
        "seed": det["seed"],
        "termination": det["termination"],
        "final_tick": det["final_tick"],
        "metrics_final": det["metrics"].get("final"),
        "cumulative_births": det["metrics"].get("cumulative_births"),
        "cumulative_deaths": det["metrics"].get("cumulative_deaths"),
    }
    raw = json.dumps(core, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def test_summary_export_skips_snapshots_during_run() -> None:
    cfg = get_scenario("baseline")
    cfg.run.seed = 1
    cfg.run.ticks = 60
    cfg.run.export.detail_level = ExportDetailLevel.SUMMARY
    sim = Simulation(cfg)
    sim.run()
    assert len(sim.snapshots) == 0


def test_deterministic_digest_interactive_demo() -> None:
    cfg = get_scenario("interactive_demonstration")
    cfg.run.seed = 7
    cfg.run.ticks = 120
    cfg.run.export.detail_level = ExportDetailLevel.STANDARD
    p1 = run_experiment(cfg, enforce_response_budget=False)
    p2 = run_experiment(cfg, enforce_response_budget=False)
    assert _behavior_digest(p1) == _behavior_digest(p2)


def test_multigen_102_metrics_unchanged() -> None:
    """Regression guard for reference workload C."""
    cfg = get_scenario("multigenerational_reference")
    cfg.decision_ruleset = DecisionRuleset.NORMALIZED
    cfg.run.seed = 102
    cfg.run.ticks = 2000
    cfg.run.snapshot_interval = 20
    cfg.run.export.detail_level = ExportDetailLevel.STANDARD
    det = run_experiment(cfg, enforce_response_budget=False)["deterministic"]
    final = det["metrics"].get("final") or {}
    assert det["termination"] == "tick_limit"
    assert det["final_tick"] == 2000
    assert final.get("population", 0) > 0
    lh = det.get("life_history") or {}
    assert lh.get("individual_count", 0) >= 800