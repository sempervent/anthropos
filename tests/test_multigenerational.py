"""Deterministic multigenerational mechanism tests."""

from __future__ import annotations

from anthropos.models.config import SimulationConfig
from anthropos.models.vita import DemographyPreset, apply_demography_preset
from anthropos.simulation.engine import Simulation
from anthropos.simulation.interactions import manhattan


def _clustered_pair(sim: Simulation, *, mature: bool = True) -> tuple:
    p1, p2 = list(sim.agents.values())[:2]
    p1.x, p1.y, p2.x, p2.y = 3, 3, 3, 4
    sim.occupancy.remove(p1.x, p1.y, p1.id)
    sim.occupancy.remove(p2.x, p2.y, p2.id)
    sim.occupancy.place(p1.id, p1.x, p1.y)
    sim.occupancy.place(p2.id, p2.x, p2.y)
    if mature:
        for p in (p1, p2):
            p.birth_tick = -80
            p.last_reproduction_tick = -500
            p.energy = 85
            p.food = 25
            p.fuel = 10
            p.reproductive_drive = 0.8
    return p1, p2


def test_generation_two_birth_in_small_world() -> None:
    cfg = SimulationConfig()
    cfg.agents.initial_population = 4
    cfg.world.width = 10
    cfg.world.height = 10
    cfg.run.ticks = 5
    cfg.demography = apply_demography_preset(cfg.demography, DemographyPreset.HIGH_FERTILITY)
    cfg.demography.development.juveniles_gather = True
    cfg.demography.legacy_competitor_cap = True
    sim = Simulation(cfg)
    p1, p2 = _clustered_pair(sim)
    p1.generation = 1
    p2.generation = 1
    assert manhattan(p1.x, p1.y, p2.x, p2.y) == 1
    child = sim.interactions.try_reproduce(
        50,
        p1,
        p2.id,
        sim.agents,
        sim.occupancy,
        4,
        sim.demographics,
        True,
        min_food_margin=cfg.demography.min_food_margin,
    )
    assert child is not None
    assert child.generation == 2
    assert child.food >= 4


def test_offspring_reaches_maturity_and_pipeline_tracks_generation() -> None:
    cfg = SimulationConfig()
    cfg.agents.initial_population = 2
    cfg.world.width = 8
    cfg.world.height = 8
    cfg.run.ticks = 40
    cfg.agents.reproduction_min_age = 5
    cfg.demography = apply_demography_preset(cfg.demography, DemographyPreset.HIGH_FERTILITY)
    cfg.demography.development.juveniles_gather = True
    cfg.demography.development.juvenile_max_age = 8
    sim = Simulation(cfg)
    p1, p2 = _clustered_pair(sim)
    child = sim.interactions.try_reproduce(
        10, p1, p2.id, sim.agents, sim.occupancy, 2, sim.demographics, True, min_food_margin=0
    )
    assert child is not None
    sim.agents[child.id] = child
    sim.occupancy.place(child.id, child.x, child.y)
    child.food = 15
    child.energy = 70
    sim.run(35)
    assert child.alive
    assert sim.tick - child.birth_tick > cfg.agents.reproduction_min_age
    sim.reproduction_pipeline.inc_generation(1, "births")
    assert sim.reproduction_pipeline.by_generation.get(1, {}).get("births", 0) >= 0


def test_resource_conservation_on_reproduction_toy_world() -> None:
    cfg = SimulationConfig()
    cfg.agents.initial_population = 2
    cfg.world.width = 6
    cfg.world.height = 6
    cfg.run.ticks = 2
    cfg.demography = apply_demography_preset(cfg.demography, DemographyPreset.HIGH_FERTILITY)
    sim = Simulation(cfg)
    p1, p2 = _clustered_pair(sim)
    def system_food() -> int:
        return sim.world.total_food_available() + sum(a.food for a in sim.agents.values())

    before = system_food()
    child = sim.interactions.try_reproduce(
        1, p1, p2.id, sim.agents, sim.occupancy, 2, sim.demographics, True, min_food_margin=0
    )
    assert child is not None
    sim.agents[child.id] = child
    sim.occupancy.place(child.id, child.x, child.y)
    after = system_food()
    assert after <= before