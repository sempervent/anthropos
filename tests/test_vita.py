"""Phase II-B VITA demographic mechanisms."""

from __future__ import annotations

from anthropos.experiments.natural_history import build_natural_history
from anthropos.experiments.plan import ExperimentPlan, ExperimentVariant, run_plan
from anthropos.models.config import SimulationConfig
from anthropos.models.societas import ModelRuleset
from anthropos.models.vita import DemographyPreset, apply_demography_preset
from anthropos.simulation.agents import ActionType
from anthropos.simulation.engine import Simulation
from anthropos.simulation.intentions import IntentionKind
from anthropos.simulation.reproduction_helpers import food_margin_ok, partner_eligible
from anthropos.simulation.vita_demography import update_reproductive_drive


def _two_parent_world() -> Simulation:
    cfg = SimulationConfig()
    cfg.agents.initial_population = 2
    cfg.world.width = 8
    cfg.world.height = 8
    cfg.run.ticks = 30
    cfg.demography = apply_demography_preset(cfg.demography, DemographyPreset.HIGH_FERTILITY)
    cfg.demography.partner_seeking.enabled = False
    cfg.model_ruleset = ModelRuleset.PHASE2_VITA
    sim = Simulation(cfg)
    p1, p2 = list(sim.agents.values())
    p1.x, p1.y, p2.x, p2.y = 2, 2, 2, 3
    sim.occupancy.remove(p1.x, p1.y, p1.id)
    sim.occupancy.remove(p2.x, p2.y, p2.id)
    sim.occupancy.place(p1.id, p1.x, p1.y)
    sim.occupancy.place(p2.id, p2.x, p2.y)
    for p in (p1, p2):
        p.birth_tick = -50
        p.last_reproduction_tick = -1000
        p.energy = 90
        p.food = 20
        p.fuel = 10
        p.reproductive_drive = 0.9
    return sim


def test_reproduction_under_eligible_small_world() -> None:
    sim = _two_parent_world()
    tick = 10
    p1, p2 = list(sim.agents.values())
    child = sim.interactions.try_reproduce(
        tick,
        p1,
        p2.id,
        sim.agents,
        sim.occupancy,
        2,
        sim.demographics,
        True,
        min_food_margin=sim.config.demography.min_food_margin,
    )
    assert child is not None
    assert sim.demographics.reproduction_successes == 1


def test_bounded_reproductive_drive() -> None:
    cfg = SimulationConfig()
    cfg.demography = apply_demography_preset(cfg.demography, DemographyPreset.REPRODUCTIVE_DRIVE)
    sim = Simulation(cfg)
    agent = next(iter(sim.agents.values()))
    agent.birth_tick = -40
    agent.food = 30
    agent.energy = 90
    for _ in range(200):
        update_reproductive_drive(agent, sim.tick, cfg.agents, cfg.demography)
        sim.tick += 1
    assert agent.reproductive_drive <= cfg.demography.drive.max_drive


def test_partner_seeking_intention_local() -> None:
    sim = _two_parent_world()
    sim.config.demography.partner_seeking.enabled = True
    p1, p2 = list(sim.agents.values())
    p2.x, p2.y = 5, 5
    sim.occupancy.remove(p2.x, p2.y, p2.id)
    sim.occupancy.place(p2.id, 5, 5)
    sim._update_partner_intention(p1)
    assert p1.intention.kind in (IntentionKind.NONE, IntentionKind.SEEK_PARTNER)


def test_legacy_demography_ruleset_unchanged_switches() -> None:
    cfg = SimulationConfig()
    dem = apply_demography_preset(cfg.demography, DemographyPreset.LEGACY_DEMOGRAPHY)
    assert dem.drive.enabled is False
    assert dem.legacy_reproduction_candidates is True


def test_natural_history_traceable_to_event() -> None:
    sim = _two_parent_world()
    sim.interactions.try_reproduce(
        10,
        list(sim.agents.values())[0],
        list(sim.agents.values())[1].id,
        sim.agents,
        sim.occupancy,
        2,
        sim.demographics,
        True,
        min_food_margin=0,
    )
    events = [e.model_dump(mode="json") for e in sim.events.all()]
    hist = build_natural_history(events)
    birth_rows = [h for h in hist if h.get("event_type") == "birth"]
    assert birth_rows and birth_rows[0].get("source_event_seq") is not None


def test_reproduction_candidate_wins_with_drive() -> None:
    sim = _two_parent_world()
    p1, p2 = list(sim.agents.values())
    cell = sim.world.get_cell(p1.x, p1.y)
    assert cell is not None
    cell.food = 0
    cell.fuel = 0
    p1.food = 30
    choice, _ = sim.behavior.evaluate(p1, sim.world, 15, [p2], False, True)
    repro = [c for c in p1.last_decision_utilities if c["action"] == ActionType.REPRODUCE.value]
    assert repro
    assert repro[0]["utility"] > 0.8


def test_experiment_plan_resumption(tmp_path) -> None:
    plan = ExperimentPlan(
        plan_id="test-plan",
        seeds=[1],
        tick_limits=[20],
        variants=[
            ExperimentVariant(name="legacy", demography_preset=DemographyPreset.LEGACY_DEMOGRAPHY)
        ],
        output_dir=str(tmp_path / "plan"),
        resume=True,
    )
    summary1 = run_plan(plan)
    summary2 = run_plan(plan)
    completed = [r for r in summary2["runs"] if r["status"] == "skipped"]
    assert summary1["runs"][0]["status"] == "completed"
    assert completed


def test_partner_eligibility_adjacency() -> None:
    cfg = SimulationConfig()
    dem = apply_demography_preset(cfg.demography, DemographyPreset.REPRODUCTIVE_DRIVE)
    sim = _two_parent_world()
    p1, p2 = list(sim.agents.values())
    p2.x, p2.y = 6, 6
    assert not partner_eligible(p1, p2, 10, cfg.agents, dem, 1)
    p2.x, p2.y = 2, 3
    assert partner_eligible(p1, p2, 10, cfg.agents, dem, 1)


def test_failed_reproduction_conserves_resources() -> None:
    sim = _two_parent_world()
    p1, p2 = list(sim.agents.values())
    p2.x, p2.y = 6, 6
    food = p1.food
    assert (
        sim.interactions.try_reproduce(
            10, p1, p2.id, sim.agents, sim.occupancy, 2, sim.demographics, True
        )
        is None
    )
    assert p1.food == food


def test_food_margin_configurable() -> None:
    cfg = SimulationConfig()
    dem = apply_demography_preset(cfg.demography, DemographyPreset.LOW_FERTILITY)
    agent = list(Simulation(cfg).agents.values())[0]
    agent.food = cfg.agents.reproduction_food_cost + 1
    assert not food_margin_ok(agent, cfg.agents, dem)