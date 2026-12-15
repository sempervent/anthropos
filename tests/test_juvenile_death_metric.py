"""Juvenile mortality instrumentation."""

from anthropos.models.config import SimulationConfig
from anthropos.models.vita import DemographyPreset, apply_demography_preset
from anthropos.simulation.agents import Agent, DeathCause, Dispositions
from anthropos.simulation.demographics import ExtendedDemographics


def test_juvenile_death_uses_developmental_stage() -> None:
    demo = ExtendedDemographics()
    cfg = SimulationConfig()
    cfg.demography = apply_demography_preset(
        cfg.demography, DemographyPreset.MULTIGENERATIONAL_REFERENCE
    )
    cfg.demography.development.juvenile_max_age = 19
    agent = Agent(
        id=3,
        parent_ids=(1, 2),
        generation=1,
        x=0,
        y=0,
        birth_tick=0,
        energy=0,
        food=0,
        fuel=0,
        dispositions=Dispositions(0.5, 0.5, 0.5, 0.5, 0.5),
    )
    agent.alive = False
    agent.death_cause = DeathCause.STARVATION
    demo.note_death(agent, 25, cfg.demography)
    assert demo.juvenile_deaths == 0
    demo.note_death(agent, 10, cfg.demography)
    assert demo.juvenile_deaths == 1