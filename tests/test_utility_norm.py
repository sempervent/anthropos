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