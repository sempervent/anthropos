"""Directional persistent social relationships (sparse, bounded)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from anthropos.models.societas import SocialConfig


@dataclass
class Relationship:
    other_id: int
    familiarity: float = 0.0
    trust: float = 0.5
    successful_interactions: int = 0
    failed_interactions: int = 0
    resources_given: int = 0
    resources_received: int = 0
    last_encounter_tick: int = 0
    last_meaningful_tick: int = 0
    created_tick: int = 0

    def clamp(self) -> None:
        self.familiarity = max(0.0, min(1.0, self.familiarity))
        self.trust = max(0.0, min(1.0, self.trust))


class SocialGraph:
    """Per-agent sparse outgoing relationships."""

    def __init__(self, config: SocialConfig) -> None:
        self.config = config

    def get(
        self, agent_relationships: dict[int, Relationship], other_id: int, tick: int
    ) -> Relationship | None:
        rel = agent_relationships.get(other_id)
        if rel is None:
            return None
        if tick - rel.last_meaningful_tick > self.config.relationship_decay_ticks:
            rel.familiarity *= max(0.0, 1.0 - self.config.familiarity_decay_rate)
            rel.trust += (0.5 - rel.trust) * self.config.trust_decay_rate
            rel.clamp()
        return rel

    def trust_with(
        self,
        agent_relationships: dict[int, Relationship],
        other_id: int,
        tick: int,
        default: float,
    ) -> float:
        rel = self.get(agent_relationships, other_id, tick)
        return rel.trust if rel else default

    def encounter(
        self,
        agent_relationships: dict[int, Relationship],
        other_id: int,
        tick: int,
        meaningful: bool = False,
    ) -> Relationship:
        rel = agent_relationships.get(other_id)
        if rel is None:
            if len(agent_relationships) >= self.config.max_relationships:
                # evict weakest familiarity
                weakest = min(agent_relationships.values(), key=lambda r: r.familiarity)
                del agent_relationships[weakest.other_id]
            rel = Relationship(
                other_id=other_id,
                created_tick=tick,
                trust=self.config.initial_trust,
            )
            agent_relationships[other_id] = rel
        rel.last_encounter_tick = tick
        rel.familiarity = min(1.0, rel.familiarity + self.config.familiarity_gain_encounter)
        if meaningful:
            rel.last_meaningful_tick = tick
        rel.clamp()
        return rel

    def record_success(
        self,
        agent_relationships: dict[int, Relationship],
        other_id: int,
        tick: int,
        amount: int = 0,
    ) -> None:
        rel = self.encounter(agent_relationships, other_id, tick, meaningful=True)
        rel.successful_interactions += 1
        rel.trust = min(1.0, rel.trust + self.config.trust_gain_success)
        if amount:
            rel.resources_received += amount
        rel.clamp()

    def record_failure(
        self,
        agent_relationships: dict[int, Relationship],
        other_id: int,
        tick: int,
        dishonesty: bool = False,
    ) -> None:
        rel = self.encounter(agent_relationships, other_id, tick, meaningful=True)
        rel.failed_interactions += 1
        if dishonesty:
            rel.trust = max(0.0, rel.trust - self.config.trust_loss_dishonesty)
        else:
            rel.trust = max(0.0, rel.trust - self.config.trust_loss_preference)
        rel.clamp()

    def record_giving(
        self, agent_relationships: dict[int, Relationship], other_id: int, tick: int, amount: int
    ) -> None:
        rel = self.encounter(agent_relationships, other_id, tick, meaningful=True)
        rel.resources_given += amount
        rel.clamp()

    def as_list(self, agent_relationships: dict[int, Relationship]) -> list[dict[str, Any]]:
        return [
            {
                "other_id": r.other_id,
                "familiarity": round(r.familiarity, 4),
                "trust": round(r.trust, 4),
                "successful_interactions": r.successful_interactions,
                "failed_interactions": r.failed_interactions,
                "resources_given": r.resources_given,
                "resources_received": r.resources_received,
                "last_encounter_tick": r.last_encounter_tick,
                "last_meaningful_tick": r.last_meaningful_tick,
                "created_tick": r.created_tick,
            }
            for r in sorted(agent_relationships.values(), key=lambda x: x.other_id)
        ]