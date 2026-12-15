"""Normalized utility scoring."""

from __future__ import annotations

from anthropos.models.config import AgentConfig, SimulationConfig
from anthropos.models.decision import DecisionRuleset
from anthropos.simulation import utility_norm
from anthropos.simulation.agents import Agent, Dispositions
from anthropos.simulation.engine import Simulation


def test_marginal_inventory_gain_diminishes() -> None:
    g1 = utility_norm.marginal_inventory_gain(0, 5, 8.0)
    g2 = utility_norm.marginal_inventory_gain(20, 5, 8.0)
    assert g1 > g2 > 0


def test_move_utility_bounded_without_raw_food_domination() -> None:
    cfg = AgentConfig()
    cfg.max_energy = 100
    sim = Simulation(SimulationConfig())
    agent = Agent(
        id=1,
        parent_ids=(None, None),
        generation=0,
        x=2,
        y=2,
        birth_tick=0,
        energy=50,
        food=5,
        fuel=5,
        dispositions=Dispositions(0.5, 0.5, 0.5, 0.5, 0.5),
    )
    world = sim.world
    cell = world.get_cell(4, 2)
    assert cell is not None
    cell.food = 80
    u = utility_norm.expected_move_utility(agent, 4, 2, world, cfg, False, 0.5)
    assert u < 2.5


def test_legacy_ruleset_default_unchanged() -> None:
    cfg = SimulationConfig()
    assert cfg.decision_ruleset == DecisionRuleset.SOCIETAS_LEGACY


def test_rest_components_reconcile_final_utility() -> None:
    cfg = AgentConfig()
    agent = Agent(
        id=1,
        parent_ids=(None, None),
        generation=0,
        x=0,
        y=0,
        birth_tick=0,
        energy=40,
        food=20,
        fuel=5,
        dispositions=Dispositions(0.3, 0.5, 0.5, 0.5, 0.5),
    )
    comp, score = utility_norm.rest_utility_components(agent, cfg, 0.3)
    assert abs(comp.recompute_base() - comp.final_utility) < 1e-6
    assert score == comp.final_utility


def test_normalized_runs_without_competitor_cap() -> None:
    """Reproduce can beat capped move utilities when legacy cap is off."""
    cfg = SimulationConfig()
    cfg.decision_ruleset = DecisionRuleset.NORMALIZED
    cfg.demography.legacy_competitor_cap = False
    cfg.agents.initial_population = 2
    cfg.world.width = 6
    cfg.world.height = 6
    cfg.run.ticks = 3
    sim = Simulation(cfg)
    assert sim.config.decision_ruleset == DecisionRuleset.NORMALIZED
    sim.run(2)


def test_reproduce_utility_positive_when_resources_secure() -> None:
    cfg = AgentConfig()
    cfg.reproduction_food_cost = 3
    cfg.reproduction_energy_cost = 15
    cfg.reproduction_fuel_cost = 2
    cfg.max_energy = 100
    from anthropos.models.vita import VitaDemographyConfig

    dem = VitaDemographyConfig()
    dem.drive.enabled = True
    agent = Agent(
        id=1,
        parent_ids=(None, None),
        generation=0,
        x=0,
        y=0,
        birth_tick=-100,
        energy=90,
        food=22,
        fuel=8,
        reproductive_drive=0.9,
        dispositions=Dispositions(0.4, 0.6, 0.5, 0.5, 0.5),
    )
    comp, score = utility_norm.reproduce_utility_components(
        agent, cfg, dem, agent.dispositions, dem.drive
    )
    assert comp.eligible
    assert score > 0.35


def test_decision_trace_agents_do_not_change_population() -> None:
    seed = 99
    ticks = 25
    base = SimulationConfig()
    base.run.seed = seed
    base.run.ticks = ticks
    base.agents.initial_population = 8
    traced = SimulationConfig.model_validate(base.model_dump())
    traced.run.decision_trace_agents = [1, 2, 3]
    sim_a = Simulation(base)
    sim_b = Simulation(traced)
    sim_a.run()
    sim_b.run()
    assert len(sim_a.agents) == len(sim_b.agents)
    assert sum(1 for a in sim_a.agents.values() if a.alive) == sum(
        1 for a in sim_b.agents.values() if a.alive
    )