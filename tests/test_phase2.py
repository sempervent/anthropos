"""Phase II mechanisms and hardening."""

from __future__ import annotations

import json

from anthropos.experiments.export import build_deterministic_payload, enforce_size_limit
from anthropos.experiments.runner import run_experiment
from anthropos.models.config import SimulationConfig
from anthropos.models.societas import ExportDetailLevel, ModelRuleset
from anthropos.simulation.communities import CommunityAnalyzer
from anthropos.simulation.demographics import RejectionReason
from anthropos.simulation.engine import Simulation
from anthropos.simulation.learning import LearningSystem, Skills
from anthropos.simulation.social import SocialGraph
from anthropos.models.societas import SocialConfig


def test_exclusive_occupancy_on_init() -> None:
    cfg = SimulationConfig()
    cfg.agents.initial_population = 20
    sim = Simulation(cfg)
    positions = [sim.occupancy.agent_position(a.id) for a in sim._living()]
    assert len(positions) == len(set(positions))


def test_reproduction_no_cost_on_failed_eligibility() -> None:
    cfg = SimulationConfig()
    cfg.agents.initial_population = 2
    cfg.world.width = 8
    cfg.world.height = 8
    sim = Simulation(cfg)
    p1, p2 = list(sim.agents.values())
    p1.x, p1.y, p2.x, p2.y = 1, 1, 1, 2
    food_before = p1.food
    child = sim.interactions.try_reproduce(
        5, p1, p2.id, sim.agents, sim.occupancy, 2, sim.demographics, True
    )
    assert child is None
    assert p1.food == food_before
    assert sim.demographics.reproduction_successes == 0


def test_directional_relationships() -> None:
    sg = SocialGraph(SocialConfig())
    rel_a: dict = {}
    rel_b: dict = {}
    sg.record_success(rel_a, 2, 10, 3)
    sg.record_success(rel_b, 1, 10, 1)
    assert rel_a[2].successful_interactions == 1
    assert rel_b[1].successful_interactions == 1
    assert rel_a[2].trust > SocialConfig().initial_trust


def test_skill_bounds() -> None:
    cfg = SimulationConfig().learning
    ls = LearningSystem(cfg)
    s = Skills()
    for _ in range(100):
        ls.learn_food(s)
    assert s.food_gather <= cfg.max_proficiency


def test_summary_export_smaller_than_full() -> None:
    cfg = SimulationConfig()
    cfg.run.ticks = 80
    full = run_experiment(cfg, detail_level=ExportDetailLevel.FULL)
    summary = run_experiment(cfg, detail_level=ExportDetailLevel.SUMMARY)
    assert len(json.dumps(summary)) < len(json.dumps(full))


def test_phase1_legacy_ruleset_disables_mechanisms() -> None:
    cfg = SimulationConfig(model_ruleset=ModelRuleset.PHASE1_LEGACY)
    assert cfg.mechanisms.social_memory is False
    assert cfg.mechanisms.cooperative_gathering is False


def test_determinism_with_phase2_enabled() -> None:
    def digest() -> str:
        c = SimulationConfig()
        c.run.ticks = 40
        c.run.seed = 99
        s = Simulation(c)
        s.run()
        return str(len(s._living())) + str(s.metrics_collector.cumulative_deaths)

    assert digest() == digest()


def test_community_detection_deterministic() -> None:
    ana = CommunityAnalyzer(edge_threshold=1.0, lookback_ticks=50)
    from anthropos.simulation.events import EventLog, EventType

    log = EventLog(1000)
    log.emit(1, EventType.SHARE, [1, 2])
    log.emit(2, EventType.EXCHANGE, [2, 3])
    living = {1, 2, 3}
    s1 = ana.detect(10, living, log.all())
    ana2 = CommunityAnalyzer(edge_threshold=1.0, lookback_ticks=50)
    s2 = ana2.detect(10, living, log.all())
    assert s1.communities == s2.communities


def test_mechanism_switch_independence() -> None:
    cfg = SimulationConfig()
    cfg.mechanisms.individual_learning = False
    cfg.mechanisms.social_memory = False
    cfg.run.ticks = 30
    sim = Simulation(cfg)
    sim.run()
    assert len(sim._living()) > 0