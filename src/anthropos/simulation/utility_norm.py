"""Normalized utility helpers (bounded expected need improvements)."""

from __future__ import annotations

from anthropos.models.config import AgentConfig
from anthropos.simulation.agents import Agent
from anthropos.simulation.world import World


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
    eu = urgency_energy(agent, agent_cfg)
    base = eu * 0.9 + (1.0 - risk_tolerance) * 0.15
    if agent.food <= agent_cfg.metabolism_food_per_tick * 2:
        base *= 0.55
    return min(1.5, base)