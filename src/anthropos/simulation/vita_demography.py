"""VITA developmental stages, drive dynamics, and mortality."""

from __future__ import annotations

from anthropos.models.config import AgentConfig
from anthropos.models.vita import (
    DevelopmentalStage,
    MortalityModel,
    ReproductiveDriveConfig,
    VitaDemographyConfig,
)
from anthropos.simulation.agents import Agent

if True:
    from anthropos.simulation.rng import SimulationRNG


def developmental_stage(
    agent: Agent, tick: int, demography: VitaDemographyConfig
) -> DevelopmentalStage:
    age = tick - agent.birth_tick
    dev = demography.development
    if age <= dev.juvenile_max_age:
        return DevelopmentalStage.JUVENILE
    if dev.reproductive_max_age is not None and age > dev.reproductive_max_age:
        return DevelopmentalStage.ELDER
    return DevelopmentalStage.ADULT


def is_reproductive_age(agent: Agent, tick: int, agent_cfg: AgentConfig) -> bool:
    return tick - agent.birth_tick >= agent_cfg.reproduction_min_age


def drive_resource_secure(
    agent: Agent, agent_cfg: AgentConfig, drive_cfg: ReproductiveDriveConfig
) -> bool:
    return (
        agent.food >= drive_cfg.resource_security_food_ticks
        and agent.energy >= agent_cfg.max_energy * drive_cfg.resource_security_energy_fraction
    )


def update_reproductive_drive(
    agent: Agent,
    tick: int,
    agent_cfg: AgentConfig,
    demography: VitaDemographyConfig,
) -> None:
    drive_cfg = demography.drive
    if not drive_cfg.enabled:
        return
    stage = developmental_stage(agent, tick, demography)
    if stage == DevelopmentalStage.JUVENILE:
        agent.reproductive_drive = max(0.0, agent.reproductive_drive - drive_cfg.decay_rate)
        return
    if stage == DevelopmentalStage.ELDER and not demography.development.elders_reproduce:
        agent.reproductive_drive *= 0.95
        return
    if not is_reproductive_age(agent, tick, agent_cfg):
        return
    if drive_resource_secure(agent, agent_cfg, drive_cfg):
        maturity = min(1.0, (tick - agent.birth_tick - agent_cfg.reproduction_min_age) / 40.0)
        agent.reproductive_drive = min(
            drive_cfg.max_drive,
            agent.reproductive_drive
            + drive_cfg.buildup_rate * (0.5 + maturity * drive_cfg.maturity_buildup_scale),
        )
    else:
        agent.reproductive_drive = max(0.0, agent.reproductive_drive - drive_cfg.decay_rate)


def apply_post_reproduction_drive(agent: Agent, demography: VitaDemographyConfig) -> None:
    if not demography.drive.enabled:
        return
    frac = demography.drive.post_reproduction_reset_fraction
    agent.reproductive_drive = max(0.0, agent.reproductive_drive * (1.0 - frac))


def seeded_age_mortality(
    agent: Agent,
    tick: int,
    agent_cfg: AgentConfig,
    demography: VitaDemographyConfig,
    rng: SimulationRNG,
) -> bool:
    if demography.mortality_model != MortalityModel.AGE_HAZARD:
        return False
    age = tick - agent.birth_tick
    if age < agent_cfg.reproduction_min_age:
        return False
    haz_cfg = demography.age_hazard
    rel = (age / haz_cfg.age_scale) ** 2
    p = min(haz_cfg.hazard_cap, haz_cfg.base_hazard + rel * haz_cfg.hazard_cap)
    draw = rng.agents.random()
    return draw < p