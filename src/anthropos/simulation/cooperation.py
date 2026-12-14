"""Voluntary cooperative resource gathering."""

from __future__ import annotations

from collections.abc import Callable

from anthropos.models.config import AgentConfig
from anthropos.models.societas import CooperationConfig
from anthropos.simulation.agents import Agent
from anthropos.simulation.events import EventLog, EventType
from anthropos.simulation.world import World


class CooperationEngine:
    def __init__(
        self,
        coop_cfg: CooperationConfig,
        agent_cfg: AgentConfig,
        events: EventLog,
    ) -> None:
        self.coop_cfg = coop_cfg
        self.agent_cfg = agent_cfg
        self.events = events

    def try_coop_gather_food(
        self,
        tick: int,
        initiator: Agent,
        partner_ids: list[int],
        agents: dict[int, Agent],
        world: World,
        bonus: float,
        accept: Callable[[Agent, Agent], bool],
    ) -> bool:
        if not self.coop_cfg.enabled:
            return False
        participants = [initiator]
        for pid in sorted(partner_ids):
            p = agents.get(pid)
            if p is None or not p.alive:
                continue
            if abs(p.x - initiator.x) + abs(p.y - initiator.y) > self.coop_cfg.radius:
                continue
            if not accept(p, initiator):
                continue
            participants.append(p)
        if len(participants) < self.coop_cfg.min_participants:
            return False
        participants = participants[: self.coop_cfg.max_participants]
        cell = world.get_cell(initiator.x, initiator.y)
        if cell is None or cell.food <= 0:
            return False
        for p in participants:
            if p.energy < self.coop_cfg.energy_cost_per_agent:
                return False
        total_bonus = 1.0 + bonus
        per_agent = int(self.agent_cfg.gather_amount * total_bonus / len(participants))
        per_agent = max(1, per_agent)
        total_take = min(cell.food, per_agent * len(participants))
        if total_take <= 0:
            return False
        share_each = total_take // len(participants)
        for p in participants:
            p.energy -= self.coop_cfg.energy_cost_per_agent
            gain = min(share_each, self.agent_cfg.max_inventory - p.food)
            p.food += gain
        cell.food -= total_take
        self.events.emit(
            tick,
            EventType.COOP_GATHER,
            [p.id for p in participants],
            initiator.x,
            initiator.y,
            {"resource": "food", "total": total_take, "bonus": bonus},
        )
        return True