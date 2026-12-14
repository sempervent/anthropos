"""Sharing, exchange, and reproduction mechanics."""

from __future__ import annotations

from typing import TYPE_CHECKING

from anthropos.models.config import AgentConfig, InteractionConfig
from anthropos.simulation.agents import Agent, Dispositions
from anthropos.simulation.events import EventLog, EventType

if TYPE_CHECKING:
    from anthropos.simulation.rng import SimulationRNG


def manhattan(ax: int, ay: int, bx: int, by: int) -> int:
    return abs(ax - bx) + abs(ay - by)


class InteractionEngine:
    def __init__(
        self,
        agent_cfg: AgentConfig,
        inter_cfg: InteractionConfig,
        rng: SimulationRNG,
        events: EventLog,
    ) -> None:
        self.agent_cfg = agent_cfg
        self.inter_cfg = inter_cfg
        self.rng = rng
        self.events = events
        self._next_agent_id = 1

    def set_next_id(self, start: int) -> None:
        self._next_agent_id = start

    def nearby(
        self, agents: dict[int, Agent], agent: Agent, radius: int
    ) -> list[Agent]:
        out: list[Agent] = []
        for other in agents.values():
            if not other.alive:
                continue
            if manhattan(agent.x, agent.y, other.x, other.y) <= radius:
                out.append(other)
        return sorted(out, key=lambda a: a.id)

    def apply_share(
        self, tick: int, donor: Agent, recipient_id: int, agents: dict[int, Agent], amount: int
    ) -> bool:
        if not self.inter_cfg.sharing_enabled:
            return False
        recipient = agents.get(recipient_id)
        if recipient is None or not recipient.alive:
            return False
        if manhattan(donor.x, donor.y, recipient.x, recipient.y) > self.inter_cfg.share_radius:
            return False
        amt = min(amount, self.inter_cfg.max_share_amount, donor.food)
        if amt <= 0:
            return False
        cap = self.agent_cfg.max_inventory
        transfer = min(amt, cap - recipient.food)
        if transfer <= 0:
            return False
        donor.food -= transfer
        recipient.food += transfer
        donor.update_reciprocity(
            recipient.id, self.inter_cfg.reciprocity_gain, self.inter_cfg.reciprocity_initial
        )
        recipient.update_reciprocity(
            donor.id, self.inter_cfg.reciprocity_gain, self.inter_cfg.reciprocity_initial
        )
        self.events.emit(
            tick,
            EventType.SHARE,
            [donor.id, recipient.id],
            donor.x,
            donor.y,
            {"resource": "food", "amount": transfer},
        )
        return True

    def try_exchange(
        self,
        tick: int,
        proposer: Agent,
        partner_id: int,
        agents: dict[int, Agent],
        offer_food: int,
        want_fuel: int,
        evaluate_partner_accept,
    ) -> bool:
        if not self.inter_cfg.exchange_enabled:
            return False
        partner = agents.get(partner_id)
        if partner is None or not partner.alive:
            return False
        if manhattan(proposer.x, proposer.y, partner.x, partner.y) > self.inter_cfg.exchange_radius:
            return False
        food_amt = min(offer_food, proposer.food)
        fuel_amt = min(want_fuel, partner.fuel)
        if food_amt <= 0 or fuel_amt <= 0:
            self.events.emit(
                tick,
                EventType.EXCHANGE_REJECTED,
                [proposer.id, partner.id],
                proposer.x,
                proposer.y,
                {"reason": "insufficient_inventory"},
            )
            return False
        if partner.food + food_amt > self.agent_cfg.max_inventory:
            self.events.emit(
                tick,
                EventType.EXCHANGE_REJECTED,
                [proposer.id, partner.id],
                proposer.x,
                proposer.y,
                {"reason": "partner_food_capacity"},
            )
            return False
        if proposer.fuel + fuel_amt > self.agent_cfg.max_inventory:
            self.events.emit(
                tick,
                EventType.EXCHANGE_REJECTED,
                [proposer.id, partner.id],
                proposer.x,
                proposer.y,
                {"reason": "proposer_fuel_capacity"},
            )
            return False
        if not evaluate_partner_accept(partner, proposer, food_amt, fuel_amt):
            self.events.emit(
                tick,
                EventType.EXCHANGE_REJECTED,
                [proposer.id, partner.id],
                proposer.x,
                proposer.y,
                {"reason": "partner_declined"},
            )
            return False
        proposer.food -= food_amt
        partner.food += food_amt
        partner.fuel -= fuel_amt
        proposer.fuel += fuel_amt
        proposer.update_reciprocity(
            partner.id, self.inter_cfg.reciprocity_gain, self.inter_cfg.reciprocity_initial
        )
        partner.update_reciprocity(
            proposer.id, self.inter_cfg.reciprocity_gain, self.inter_cfg.reciprocity_initial
        )
        self.events.emit(
            tick,
            EventType.EXCHANGE,
            [proposer.id, partner.id],
            proposer.x,
            proposer.y,
            {"food": food_amt, "fuel": fuel_amt},
        )
        return True

    def inherit_dispositions(self, p1: Dispositions, p2: Dispositions) -> Dispositions:
        rate = self.agent_cfg.disposition_mutation_rate
        child = Dispositions(
            curiosity=(p1.curiosity + p2.curiosity) / 2,
            cooperation=(p1.cooperation + p2.cooperation) / 2,
            risk_tolerance=(p1.risk_tolerance + p2.risk_tolerance) / 2,
            resource_conservation=(p1.resource_conservation + p2.resource_conservation) / 2,
            sociability=(p1.sociability + p2.sociability) / 2,
        )
        for attr in child.as_dict():
            delta = float(self.rng.mutation.uniform(-rate, rate))
            setattr(child, attr, getattr(child, attr) + delta)
        child.clamp()
        return child

    def try_reproduce(
        self,
        tick: int,
        parent_a: Agent,
        parent_b_id: int,
        agents: dict[int, Agent],
        occupied: set[tuple[int, int]],
        living_count: int,
    ) -> Agent | None:
        parent_b = agents.get(parent_b_id)
        if parent_b is None or not parent_b.alive:
            return None
        if manhattan(parent_a.x, parent_a.y, parent_b.x, parent_b.y) > 1:
            return None
        if living_count >= self.agent_cfg.max_population:
            self.events.emit(
                tick,
                EventType.POPULATION_CAP,
                [parent_a.id, parent_b.id],
                parent_a.x,
                parent_a.y,
                {"living": living_count, "cap": self.agent_cfg.max_population},
            )
            return None
        if parent_a.food < self.agent_cfg.reproduction_food_cost + 1:
            return None
        if parent_a.fuel < self.agent_cfg.reproduction_fuel_cost:
            return None
        if parent_b.food < self.agent_cfg.reproduction_food_cost + 1:
            return None
        if parent_b.fuel < self.agent_cfg.reproduction_fuel_cost:
            return None
        if parent_a.energy < self.agent_cfg.reproduction_energy_threshold:
            return None
        if parent_b.energy < self.agent_cfg.reproduction_energy_threshold:
            return None

        parent_a.food -= self.agent_cfg.reproduction_food_cost
        parent_a.fuel -= self.agent_cfg.reproduction_fuel_cost
        parent_a.energy -= self.agent_cfg.reproduction_energy_cost
        parent_b.food -= self.agent_cfg.reproduction_food_cost
        parent_b.fuel -= self.agent_cfg.reproduction_fuel_cost
        parent_b.energy -= self.agent_cfg.reproduction_energy_cost
        parent_a.last_reproduction_tick = tick
        parent_b.last_reproduction_tick = tick

        spawn = (parent_a.x, parent_a.y)
        for pos in [(parent_a.x, parent_a.y), (parent_b.x, parent_b.y)]:
            for n in [pos]:
                if n not in occupied:
                    spawn = n
                    break

        child_id = self._next_agent_id
        self._next_agent_id += 1
        gen = max(parent_a.generation, parent_b.generation) + 1
        child = Agent(
            id=child_id,
            parent_ids=(parent_a.id, parent_b.id),
            generation=gen,
            x=spawn[0],
            y=spawn[1],
            birth_tick=tick + 1,
            energy=max(40, self.agent_cfg.max_energy // 2),
            food=2,
            fuel=1,
            dispositions=self.inherit_dispositions(parent_a.dispositions, parent_b.dispositions),
            last_reproduction_tick=tick,
        )
        self.events.emit(
            tick,
            EventType.BIRTH,
            [child_id, parent_a.id, parent_b.id],
            spawn[0],
            spawn[1],
            {"generation": gen, "birth_tick": tick + 1},
        )
        return child