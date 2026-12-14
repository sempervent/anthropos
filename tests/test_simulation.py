"""Simulation invariants and determinism."""

from __future__ import annotations

import json

from anthropos.experiments.runner import run_batch, run_experiment
from anthropos.experiments.scenarios import resolve_config
from anthropos.models.config import SimulationConfig, TerrainType
from anthropos.simulation.agents import ActionType
from anthropos.simulation.engine import Simulation
from anthropos.simulation.metrics import gini_coefficient
from anthropos.simulation.world import World


def _run_digest(seed: int, ticks: int = 30) -> str:
    cfg = SimulationConfig()
    cfg.run.seed = seed
    cfg.run.ticks = ticks
    cfg.run.snapshot_interval = ticks
    sim = Simulation(cfg)
    sim.run()
    snap = sim.snapshot()
    living = [a for a in snap["agents"] if a["alive"]]
    return json.dumps(
        {
            "tick": sim.tick,
            "pop": len(living),
            "food": sim.world.total_food_available(),
            "fuel": sim.world.total_fuel_available(),
        },
        sort_keys=True,
    )


def test_identical_seed_identical_output() -> None:
    assert _run_digest(42) == _run_digest(42)


def test_different_seeds_differ() -> None:
    assert _run_digest(1) != _run_digest(2)


def test_world_seed_affects_terrain() -> None:
    from anthropos.simulation.rng import SimulationRNG

    w1 = World(SimulationConfig().world, SimulationRNG(1).world)
    w2 = World(SimulationConfig().world, SimulationRNG(2).world)
    assert w1.terrain_array() != w2.terrain_array()


def test_agents_never_enter_water() -> None:
    cfg = SimulationConfig()
    cfg.run.ticks = 80
    sim = Simulation(cfg)
    sim.run()
    for a in sim.agents.values():
        cell = sim.world.get_cell(a.x, a.y)
        assert cell is not None
        assert cell.terrain != TerrainType.WATER


def test_agents_in_bounds() -> None:
    cfg = SimulationConfig()
    cfg.run.ticks = 50
    sim = Simulation(cfg)
    sim.run()
    for a in sim.agents.values():
        assert 0 <= a.x < sim.world.width
        assert 0 <= a.y < sim.world.height


def test_inventories_nonnegative() -> None:
    cfg = SimulationConfig()
    cfg.run.ticks = 100
    sim = Simulation(cfg)
    sim.run()
    for a in sim.agents.values():
        assert a.food >= 0
        assert a.fuel >= 0
        assert a.energy >= 0 or not a.alive


def test_gather_respects_availability() -> None:
    cfg = SimulationConfig()
    sim = Simulation(cfg)
    agent = next(iter(sim.agents.values()))
    cell = sim.world.get_cell(agent.x, agent.y)
    assert cell is not None
    available = cell.food
    agent.food = 0
    from anthropos.simulation.behavior import CandidateAction

    sim._apply_action(agent, CandidateAction(ActionType.GATHER_FOOD, 1.0), 0)
    assert cell.food <= available
    assert available - cell.food <= cfg.agents.gather_amount


def test_regeneration_respects_capacity() -> None:
    cfg = SimulationConfig()
    sim = Simulation(cfg)
    for row in sim.world.cells:
        for cell in row:
            cell.food = cell.food_capacity
            cell.fuel = cell.fuel_capacity
    sim.world.regenerate_resources()
    for row in sim.world.cells:
        for cell in row:
            assert cell.food <= cell.food_capacity
            assert cell.fuel <= cell.fuel_capacity


def test_exchange_conserves_resources() -> None:
    cfg = SimulationConfig()
    cfg.agents.initial_population = 2
    cfg.world.width = 8
    cfg.world.height = 8
    sim = Simulation(cfg)
    agents = list(sim.agents.values())
    a, b = agents[0], agents[1]
    a.x, a.y = 1, 1
    b.x, b.y = 1, 2
    a.food, b.food = 10, 2
    a.fuel, b.fuel = 1, 10
    total_food = a.food + b.food
    total_fuel = a.fuel + b.fuel

    def accept(partner, proposer, food_amt, fuel_amt) -> bool:  # noqa: ANN001
        return True

    sim.interactions.try_exchange(sim.tick, a, b.id, sim.agents, 3, 3, accept)
    assert a.food + b.food == total_food
    assert a.fuel + b.fuel == total_fuel


def test_share_conserves_food() -> None:
    cfg = SimulationConfig()
    sim = Simulation(cfg)
    agents = list(sim.agents.values())
    a, b = agents[0], agents[1]
    a.x, a.y, b.x, b.y = 0, 0, 0, 1
    a.food, b.food = 8, 1
    total = a.food + b.food
    sim.interactions.apply_share(0, a, b.id, sim.agents, 2)
    assert a.food + b.food == total


def test_rejected_exchange_unchanged() -> None:
    cfg = SimulationConfig()
    sim = Simulation(cfg)
    agents = list(sim.agents.values())
    a, b = agents[0], agents[1]
    a.x, a.y, b.x, b.y = 0, 0, 0, 1
    a.food, b.food = 10, 2
    a.fuel, b.fuel = 1, 8
    before = (a.food, b.food, a.fuel, b.fuel)

    def reject(*_args) -> bool:  # noqa: ANN001
        return False

    sim.interactions.try_exchange(sim.tick, a, b.id, sim.agents, 3, 3, reject)
    assert (a.food, b.food, a.fuel, b.fuel) == before


def test_deceased_cannot_act() -> None:
    cfg = SimulationConfig()
    cfg.run.ticks = 10
    sim = Simulation(cfg)
    a = next(iter(sim.agents.values()))
    a.alive = False
    cell = sim.world.get_cell(a.x, a.y)
    assert cell is not None
    food_before = cell.food
    sim._activate_agents()
    assert cell.food == food_before


def test_reproduction_costs_and_limits() -> None:
    cfg = SimulationConfig()
    cfg.agents.initial_population = 2
    cfg.agents.max_population = 3
    cfg.world.width = 8
    cfg.world.height = 8
    sim = Simulation(cfg)
    parents = list(sim.agents.values())
    p1, p2 = parents[0], parents[1]
    p1.x, p1.y, p2.x, p2.y = 2, 2, 2, 3
    p1.food = p2.food = 20
    p1.fuel = p2.fuel = 10
    p1.energy = p2.energy = 80
    p1.birth_tick = p2.birth_tick = -50
    child1 = sim.interactions.try_reproduce(
        10,
        p1,
        p2.id,
        sim.agents,
        sim.occupancy,
        len(sim._living()),
        sim.demographics,
        True,
    )
    assert child1 is not None
    child2 = sim.interactions.try_reproduce(
        11,
        p1,
        p2.id,
        sim.agents,
        sim.occupancy,
        len(sim._living()) + 1,
        sim.demographics,
        True,
    )
    assert child2 is None


def test_mutation_bounded() -> None:
    cfg = SimulationConfig()
    cfg.agents.disposition_mutation_rate = 0.2
    sim = Simulation(cfg)
    from anthropos.simulation.agents import Dispositions

    d1 = Dispositions(0.2, 0.8, 0.5, 0.5, 0.5)
    d2 = Dispositions(0.9, 0.1, 0.5, 0.5, 0.5)
    for _ in range(50):
        child = sim.interactions.inherit_dispositions(d1, d2)
        for v in child.as_dict().values():
            assert 0.0 <= v <= 1.0


def test_gini_empty_and_zero() -> None:
    assert gini_coefficient([]) is None
    assert gini_coefficient([0, 0, 0]) is None
    assert gini_coefficient([0, 10, 10]) is not None


def test_population_cap_event() -> None:
    cfg = SimulationConfig()
    cfg.agents.initial_population = 2
    cfg.agents.max_population = 2
    cfg.world.width = 8
    cfg.world.height = 8
    sim = Simulation(cfg)
    parents = list(sim.agents.values())
    p1, p2 = parents[0], parents[1]
    p1.x, p1.y, p2.x, p2.y = 1, 1, 1, 2
    p1.food = p2.food = 20
    p1.fuel = p2.fuel = 10
    p1.energy = p2.energy = 80
    child = sim.interactions.try_reproduce(
        5, p1, p2.id, sim.agents, sim.occupancy, len(sim._living()), sim.demographics, True
    )
    assert child is None


def test_resource_accounting_reconciliation() -> None:
    cfg = SimulationConfig()
    cfg.run.ticks = 40
    sim = Simulation(cfg)
    sim.run()
    acc = sim.metrics_collector_summary()["accounting"]
    assert acc["gathered_food"] >= 0
    assert acc["consumed_food"] >= 0
    assert acc["shared_food"] >= 0


def test_batch_scenario_multiple_seeds() -> None:
    from pathlib import Path

    summary = run_batch(
        "baseline",
        [1, 2, 3],
        ticks=60,
        output_root=Path("/tmp/anthropos-test-batch"),
        base_config=None,
    )
    assert summary["runs"] == 3
    assert len(summary["population"]["values"]) == 3


def test_export_contains_config_and_seed() -> None:
    payload = run_experiment(resolve_config("baseline", 99, 25, None))
    det = payload["deterministic"]
    assert det["seed"] == 99
    assert det["config"]["run"]["seed"] == 99
    assert "metrics" in det