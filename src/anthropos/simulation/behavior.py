"""Utility-based local decision making."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from anthropos.models.config import AgentConfig, InteractionConfig, SimulationConfig
from anthropos.simulation.agents import ActionType, Agent
from anthropos.simulation.world import World

if TYPE_CHECKING:
    from anthropos.simulation.rng import SimulationRNG


@dataclass
class CandidateAction:
    action: ActionType
    utility: float
    target: tuple[int, int] | int | None = None
    meta: dict[str, Any] | None = None


@dataclass
class DecisionRecord:
    tick: int
    agent_id: int
    position: tuple[int, int]
    observations: dict[str, Any]
    candidates: list[dict[str, Any]]
    selected: str
    outcome: dict[str, Any] | None = None


class BehaviorEngine:
    def __init__(self, config: SimulationConfig, rng: SimulationRNG) -> None:
        self.config = config
        self.agent_cfg: AgentConfig = config.agents
        self.inter_cfg: InteractionConfig = config.interactions
        self.mech = config.mechanisms
        self.social_cfg = config.social
        self.rng = rng
        self.traces: list[DecisionRecord] = []
        self._trace_ids = set(config.run.decision_trace_agents)

    def _local_observations(
        self, agent: Agent, world: World, tick: int, nearby_agents: list[Agent]
    ) -> dict[str, Any]:
        cell = world.get_cell(agent.x, agent.y)
        perceived_cells: list[dict[str, Any]] = []
        r = self.agent_cfg.perception_radius
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                c = world.get_cell(agent.x + dx, agent.y + dy)
                if c is not None:
                    perceived_cells.append(
                        {
                            "x": c.x,
                            "y": c.y,
                            "terrain": c.terrain.value,
                            "food": c.food,
                            "fuel": c.fuel,
                        }
                    )
        return {
            "tick": tick,
            "cell_food": cell.food if cell else 0,
            "cell_fuel": cell.fuel if cell else 0,
            "energy": agent.energy,
            "inventory_food": agent.food,
            "inventory_fuel": agent.fuel,
            "nearby_agent_count": len(nearby_agents),
            "perceived_cells": perceived_cells[:20],
        }

    def _urgency_energy(self, agent: Agent) -> float:
        return 1.0 - agent.energy / max(self.agent_cfg.max_energy, 1)

    def _urgency_food(self, agent: Agent) -> float:
        target = max(self.agent_cfg.metabolism_food_per_tick * 8, 8)
        return max(0.0, 1.0 - agent.food / target)

    def _urgency_fuel(self, agent: Agent, needs_fuel: bool) -> float:
        if not needs_fuel:
            return 0.0
        target = max(self.agent_cfg.metabolism_fuel_per_tick * 6, 4)
        return max(0.0, 1.0 - agent.fuel / target)

    def evaluate(
        self,
        agent: Agent,
        world: World,
        tick: int,
        nearby_agents: list[Agent],
        needs_fuel: bool,
        can_interact: bool,
    ) -> tuple[CandidateAction, dict[str, Any]]:
        d = agent.dispositions
        obs = self._local_observations(agent, world, tick, nearby_agents)
        candidates: list[CandidateAction] = []

        eu = self._urgency_energy(agent)
        fu = self._urgency_food(agent)
        fl_u = self._urgency_fuel(agent, needs_fuel)

        # Rest
        rest_u = eu * 1.1 + (1.0 - d.risk_tolerance) * 0.2
        if agent.food <= self.agent_cfg.metabolism_food_per_tick * 2:
            rest_u *= 0.55
        if agent.energy < self.agent_cfg.max_energy * 0.95:
            candidates.append(CandidateAction(ActionType.REST, rest_u))

        cell = world.get_cell(agent.x, agent.y)
        if cell and cell.food > 0:
            gather_f = 0.45 + fu * 1.5 + eu * 0.35 + (1.0 - d.resource_conservation) * 0.1
            candidates.append(CandidateAction(ActionType.GATHER_FOOD, gather_f))

        if cell and cell.fuel > 0:
            gather_fu = fl_u * 1.1 + d.resource_conservation * 0.05
            candidates.append(CandidateAction(ActionType.GATHER_FUEL, gather_fu))

        # Move toward best known resource in perception
        best_move: tuple[int, int] | None = None
        best_move_u = 0.0
        for pc in obs["perceived_cells"]:
            px, py = pc["x"], pc["y"]
            if (px, py) == (agent.x, agent.y):
                continue
            c = world.get_cell(px, py)
            if c is None or not c.passable:
                continue
            resource_score = pc["food"] * (0.5 + fu) + pc["fuel"] * (0.3 + fl_u)
            dist = abs(px - agent.x) + abs(py - agent.y)
            move_u = resource_score / max(dist, 1) * (0.4 + d.curiosity * 0.6)
            move_u -= self.agent_cfg.movement_energy_cost * 0.05
            if move_u > best_move_u:
                best_move_u = move_u
                best_move = (px, py)

        if best_move is None and eu < 0.75:
            moves = world.passable_neighbors(agent.x, agent.y)
            if moves:
                idx = int(self.rng.behavior.integers(0, len(moves)))
                best_move = moves[idx]
                best_move_u = d.curiosity * 0.35 + d.risk_tolerance * 0.15

        if best_move is not None and eu < 0.85:
            candidates.append(CandidateAction(ActionType.MOVE, best_move_u, target=best_move))

        if can_interact and self.inter_cfg.sharing_enabled and agent.food > 2:
            for other in sorted(nearby_agents, key=lambda a: a.id):
                if other.id == agent.id or not other.alive:
                    continue
                recip = agent.reciprocity_with(
                    other.id, self.inter_cfg.reciprocity_initial, self.mech.social_memory
                )
                if self.mech.kin_preference and agent.parent_ids and other.id in agent.parent_ids:
                    recip += self.social_cfg.kin_preference_weight
                share_u = (
                    d.cooperation * 0.5
                    + d.sociability * 0.3
                    + recip * 0.4
                    - fu * 0.5
                    - d.resource_conservation * 0.3
                )
                if share_u > 0.15:
                    candidates.append(
                        CandidateAction(
                            ActionType.SHARE, share_u, target=other.id, meta={"food": 1}
                        )
                    )

        if can_interact and self.inter_cfg.exchange_enabled:
            for other in sorted(nearby_agents, key=lambda a: a.id):
                if other.id == agent.id or not other.alive:
                    continue
                has_food_surplus = agent.food > self.agent_cfg.metabolism_food_per_tick * 6
                needs_fuel_self = agent.fuel < 4
                if has_food_surplus and needs_fuel_self and other.fuel > 4:
                    ex_u = d.cooperation * 0.3 + agent.reciprocity_with(
                        other.id, self.inter_cfg.reciprocity_initial, self.mech.social_memory
                    ) * 0.3
                    candidates.append(
                        CandidateAction(
                            ActionType.EXCHANGE,
                            ex_u,
                            target=other.id,
                            meta={
                                "offer_food": self.inter_cfg.default_exchange_food,
                                "want_fuel": self.inter_cfg.default_exchange_fuel,
                            },
                        )
                    )

        if can_interact:
            eligible_partners = [
                o
                for o in nearby_agents
                if o.id != agent.id
                and o.alive
                and tick - o.birth_tick >= self.agent_cfg.reproduction_min_age
                and tick - o.last_reproduction_tick >= self.agent_cfg.reproduction_cooldown
            ]
            if (
                eligible_partners
                and tick - agent.birth_tick >= self.agent_cfg.reproduction_min_age
                and tick - agent.last_reproduction_tick >= self.agent_cfg.reproduction_cooldown
                and agent.energy >= self.agent_cfg.reproduction_energy_threshold
            ):
                partner = eligible_partners[0]
                repro_u = (
                    0.25
                    + d.sociability * 0.25
                    + (1.0 - fu) * 0.45
                    + agent.energy / self.agent_cfg.max_energy * 0.35
                )
                candidates.append(
                    CandidateAction(ActionType.REPRODUCE, repro_u, target=partner.id)
                )

        if (
            can_interact
            and self.mech.cooperative_gathering
            and self.config.cooperation.enabled
            and nearby_agents
        ):
            partner = nearby_agents[0]
            coop_u = d.cooperation * 0.35 + d.sociability * 0.25
            candidates.append(CandidateAction(ActionType.COOP_GATHER, coop_u, target=partner.id))

        if (
            can_interact
            and self.mech.knowledge_sharing
            and agent.knowledge
            and nearby_agents
        ):
            partner = nearby_agents[0]
            know_u = d.sociability * 0.2 + d.cooperation * 0.15
            candidates.append(
                CandidateAction(ActionType.TRANSMIT_KNOWLEDGE, know_u, target=partner.id)
            )

        if not candidates:
            candidates.append(CandidateAction(ActionType.REST, 0.1))

        noise = self.rng.behavior.random(len(candidates)) * 0.08
        for i, c in enumerate(candidates):
            c.utility += float(noise[i])

        candidates.sort(key=lambda c: (-c.utility, c.action.value))
        chosen = candidates[0]

        if agent.id in self._trace_ids:
            self.traces.append(
                DecisionRecord(
                    tick=tick,
                    agent_id=agent.id,
                    position=(agent.x, agent.y),
                    observations=obs,
                    candidates=[
                        {
                            "action": c.action.value,
                            "utility": round(c.utility, 4),
                            "target": c.target,
                            "meta": c.meta,
                        }
                        for c in candidates
                    ],
                    selected=chosen.action.value,
                )
            )

        return chosen, obs

    def record_outcome(self, agent_id: int, tick: int, outcome: dict[str, Any]) -> None:
        for rec in reversed(self.traces):
            if rec.agent_id == agent_id and rec.tick == tick:
                rec.outcome = outcome
                break