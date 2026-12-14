"""Shared reproduction eligibility checks."""

from __future__ import annotations

from anthropos.models.config import AgentConfig
from anthropos.models.vita import VitaDemographyConfig
from anthropos.simulation.agents import Agent
from anthropos.simulation.interactions import manhattan
from anthropos.simulation.vita_demography import developmental_stage, is_reproductive_age


def food_margin_ok(agent: Agent, agent_cfg: AgentConfig, demography: VitaDemographyConfig) -> bool:
    need = agent_cfg.reproduction_food_cost + demography.min_food_margin
    return agent.food >= need


def physiological_ok(agent: Agent, agent_cfg: AgentConfig) -> bool:
    return agent.energy >= agent_cfg.reproduction_energy_threshold


def cooldown_ok(agent: Agent, tick: int, agent_cfg: AgentConfig) -> bool:
    return tick - agent.last_reproduction_tick >= agent_cfg.reproduction_cooldown


def fuel_ok(agent: Agent, agent_cfg: AgentConfig) -> bool:
    return agent.fuel >= agent_cfg.reproduction_fuel_cost


def partner_eligible(
    agent: Agent,
    partner: Agent,
    tick: int,
    agent_cfg: AgentConfig,
    demography: VitaDemographyConfig,
    repro_radius: int,
) -> bool:
    if not partner.alive or partner.id == agent.id:
        return False
    stage_p = developmental_stage(partner, tick, demography)
    if stage_p.value == "juvenile":
        return False
    if stage_p.value == "elder" and not demography.development.elders_reproduce:
        return False
    if not is_reproductive_age(partner, tick, agent_cfg):
        return False
    if manhattan(agent.x, agent.y, partner.x, partner.y) > repro_radius:
        return False
    return (
        cooldown_ok(partner, tick, agent_cfg)
        and physiological_ok(partner, agent_cfg)
        and food_margin_ok(partner, agent_cfg, demography)
        and fuel_ok(partner, agent_cfg)
    )


def agent_reproduction_eligibility(
    agent: Agent,
    tick: int,
    agent_cfg: AgentConfig,
    demography: VitaDemographyConfig,
) -> dict[str, bool | str]:
    stage = developmental_stage(agent, tick, demography)
    return {
        "stage": stage.value,
        "reproductive_age": is_reproductive_age(agent, tick, agent_cfg),
        "cooldown_ok": cooldown_ok(agent, tick, agent_cfg),
        "physiological_ok": physiological_ok(agent, agent_cfg),
        "food_ok": food_margin_ok(agent, agent_cfg, demography),
        "fuel_ok": fuel_ok(agent, agent_cfg),
    }