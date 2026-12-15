"""Normalized utility helpers (bounded expected need improvements)."""

from __future__ import annotations

from anthropos.models.config import AgentConfig, InteractionConfig
from anthropos.models.vita import ReproductiveDriveConfig, VitaDemographyConfig
from anthropos.simulation.agents import Agent, Dispositions
from anthropos.simulation.decision_components import UtilityComponents
from anthropos.simulation.world import World

STOCHASTIC_SCALE = 0.06


def _food_target(agent_cfg: AgentConfig) -> float:
    return float(max(agent_cfg.metabolism_food_per_tick * 8, 8))


def _fuel_target(agent_cfg: AgentConfig) -> float:
    return float(max(agent_cfg.metabolism_fuel_per_tick * 6, 4))


def saturation(value: float, target: float) -> float:
    """Diminishing marginal utility in [0, 1)."""
    if target <= 0:
        return 0.0
    v = max(0.0, value)
    return v / (v + target)


def marginal_inventory_gain(current: int, delta: int, target: float) -> float:
    if delta <= 0:
        return 0.0
    before = saturation(float(current), target)
    after = saturation(float(current + delta), target)
    return max(0.0, after - before)


def marginal_inventory_loss(current: int, spend: int, target: float) -> float:
    if spend <= 0:
        return 0.0
    before = saturation(float(current), target)
    after = saturation(float(max(0, current - spend)), target)
    return max(0.0, before - after)


def urgency_energy(agent: Agent, agent_cfg: AgentConfig) -> float:
    return 1.0 - agent.energy / max(agent_cfg.max_energy, 1)


def urgency_food(agent: Agent, agent_cfg: AgentConfig) -> float:
    return max(0.0, 1.0 - agent.food / _food_target(agent_cfg))


def urgency_fuel(agent: Agent, agent_cfg: AgentConfig, needs_fuel: bool) -> float:
    if not needs_fuel:
        return 0.0
    return max(0.0, 1.0 - agent.fuel / _fuel_target(agent_cfg))


def expected_gather_food_utility(
    agent: Agent, cell_food: int, agent_cfg: AgentConfig, skill_mult: float = 1.0
) -> float:
    cap = agent_cfg.max_inventory - agent.food
    amt = int(min(agent_cfg.gather_amount * skill_mult, cell_food, cap))
    gain = marginal_inventory_gain(agent.food, amt, _food_target(agent_cfg))
    eu = urgency_energy(agent, agent_cfg)
    fu = urgency_food(agent, agent_cfg)
    return gain * (0.35 + fu * 0.45 + eu * 0.2)


def expected_gather_fuel_utility(
    agent: Agent, cell_fuel: int, agent_cfg: AgentConfig, needs_fuel: bool, skill_mult: float = 1.0
) -> float:
    if not needs_fuel:
        return 0.0
    cap = agent_cfg.max_inventory - agent.fuel
    amt = int(min(agent_cfg.gather_amount * skill_mult, cell_fuel, cap))
    gain = marginal_inventory_gain(agent.fuel, amt, _fuel_target(agent_cfg))
    fl = urgency_fuel(agent, agent_cfg, needs_fuel)
    return gain * (0.25 + fl * 0.55)


def expected_move_utility(
    agent: Agent,
    dest_x: int,
    dest_y: int,
    world: World,
    agent_cfg: AgentConfig,
    needs_fuel: bool,
    curiosity: float,
) -> float:
    dist = abs(dest_x - agent.x) + abs(dest_y - agent.y)
    if dist <= 0:
        return 0.0
    dest = world.get_cell(dest_x, dest_y)
    if dest is None or not dest.passable:
        return 0.0
    f_gain = expected_gather_food_utility(agent, dest.food, agent_cfg)
    fl_gain = expected_gather_fuel_utility(agent, dest.fuel, agent_cfg, needs_fuel)
    benefit = (f_gain + fl_gain) / max(dist, 1)
    move_cost = (dest.movement_cost + agent_cfg.movement_energy_cost) / max(
        agent_cfg.max_energy, 1
    )
    return benefit + curiosity * 0.12 - move_cost * 0.35


def rest_utility(agent: Agent, agent_cfg: AgentConfig, risk_tolerance: float) -> float:
    comp, score = rest_utility_components(agent, agent_cfg, risk_tolerance)
    return score


def rest_utility_components(
    agent: Agent, agent_cfg: AgentConfig, risk_tolerance: float
) -> tuple[UtilityComponents, float]:
    eu = urgency_energy(agent, agent_cfg)
    comp = UtilityComponents(action="rest")
    comp.need_improvements = {"energy": eu}
    comp.need_weights = {"energy": 1.0}
    comp.disposition_modifier = (1.0 - risk_tolerance) * 0.12
    if agent.food <= agent_cfg.metabolism_food_per_tick * 2:
        comp.need_weights["energy"] *= 0.55
    score = min(1.2, comp.recompute_base())
    comp.final_utility = score
    return comp, score


def share_utility_components(
    agent: Agent,
    recipient: Agent,
    amount: int,
    agent_cfg: AgentConfig,
    inter_cfg: InteractionConfig,
    reciprocity: float,
    dispositions: Dispositions,
) -> tuple[UtilityComponents, float]:
    fu = urgency_food(agent, agent_cfg)
    comp = UtilityComponents(action="share")
    if agent.food <= amount + 1:
        comp.eligible = False
        comp.exclusion_reason = "insufficient_food"
        return comp, 0.0
    transfer_gain = marginal_inventory_gain(recipient.food, amount, _food_target(agent_cfg))
    comp.need_improvements = {"partner_food": transfer_gain}
    comp.need_weights = {"partner_food": 0.35 + dispositions.sociability * 0.2}
    comp.resource_costs = {"food": amount / max(_food_target(agent_cfg), 1)}
    comp.disposition_modifier = (
        dispositions.cooperation * 0.12 + reciprocity * 0.15 - fu * 0.25
    )
    score = max(0.0, min(1.1, comp.recompute_base()))
    comp.final_utility = score
    return comp, score


def exchange_utility_components(
    agent: Agent,
    agent_cfg: AgentConfig,
    reciprocity: float,
    dispositions: Dispositions,
    offer_food: int,
    want_fuel: int,
) -> tuple[UtilityComponents, float]:
    comp = UtilityComponents(action="exchange")
    food_gain = marginal_inventory_gain(agent.fuel, want_fuel, _fuel_target(agent_cfg))
    food_loss = offer_food / max(_food_target(agent_cfg), 1)
    comp.need_improvements = {"fuel": food_gain}
    comp.need_weights = {"fuel": 0.5}
    comp.resource_costs = {"food": food_loss}
    comp.disposition_modifier = dispositions.cooperation * 0.1 + reciprocity * 0.12
    score = max(0.0, min(1.0, comp.recompute_base()))
    comp.final_utility = score
    return comp, score


def coop_gather_components(dispositions: Dispositions) -> tuple[UtilityComponents, float]:
    comp = UtilityComponents(action="coop_gather")
    comp.need_improvements = {"yield_bonus": 0.15}
    comp.need_weights = {"yield_bonus": 1.0}
    comp.disposition_modifier = dispositions.cooperation * 0.18 + dispositions.sociability * 0.1
    score = max(0.0, min(0.85, comp.recompute_base()))
    comp.final_utility = score
    return comp, score


def knowledge_transmit_components(
    agent: Agent,
    dispositions: Dispositions,
    knowledge_energy_cost: int,
    agent_cfg: AgentConfig,
) -> tuple[UtilityComponents, float]:
    comp = UtilityComponents(action="transmit_knowledge")
    comp.need_improvements = {"social": 0.08}
    comp.need_weights = {"social": 1.0}
    comp.energy_costs = knowledge_energy_cost / max(agent_cfg.max_energy, 1)
    comp.disposition_modifier = dispositions.sociability * 0.12 + dispositions.cooperation * 0.08
    score = max(0.0, min(0.7, comp.recompute_base()))
    comp.final_utility = score
    return comp, score


def reproduce_utility_components(
    agent: Agent,
    agent_cfg: AgentConfig,
    demography: VitaDemographyConfig,
    dispositions: Dispositions,
    drive_cfg: ReproductiveDriveConfig,
) -> tuple[UtilityComponents, float]:
    comp = UtilityComponents(action="reproduce")
    fu = urgency_food(agent, agent_cfg)
    eu = urgency_energy(agent, agent_cfg)
    security = max(0.0, 1.0 - fu - eu * 0.5)
    food_spend = agent_cfg.reproduction_food_cost + demography.min_food_margin
    if security < 0.35 or agent.food < food_spend + 2:
        comp.eligible = False
        comp.exclusion_reason = "resource_margin_insufficient"
        comp.final_utility = 0.0
        return comp, 0.0
    comp.need_improvements = {
        "lineage_continuation": marginal_inventory_gain(
            int(agent.offspring_count), 1, 4.0
        ),
        "resource_security": security,
    }
    comp.need_weights = {"lineage_continuation": 0.35, "resource_security": 0.4}
    food_cost = marginal_inventory_loss(agent.food, food_spend, _food_target(agent_cfg))
    fuel_spend = max(0, agent_cfg.reproduction_fuel_cost)
    fuel_cost = marginal_inventory_loss(agent.fuel, fuel_spend, _fuel_target(agent_cfg))
    energy_spend = agent_cfg.reproduction_energy_cost
    energy_cost = marginal_inventory_loss(
        int(agent.energy), energy_spend, float(agent_cfg.max_energy)
    )
    comp.resource_costs = {"food": food_cost, "fuel": fuel_cost}
    comp.energy_costs = energy_cost
    drive_term = 0.0
    if demography.drive.enabled:
        drive_term = min(0.22, agent.reproductive_drive * drive_cfg.utility_weight * 0.12)
    comp.disposition_modifier = dispositions.sociability * 0.1 + drive_term
    score = max(0.0, min(1.15, comp.recompute_base()))
    comp.final_utility = score
    return comp, score