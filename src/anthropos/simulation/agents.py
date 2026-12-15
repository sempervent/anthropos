"""Individual agents, dispositions, memory, and relationships."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from anthropos.models.vita import VitaDemographyConfig
from anthropos.simulation.intentions import AgentIntention
from anthropos.simulation.knowledge import KnowledgeEntry
from anthropos.simulation.learning import Skills
from anthropos.simulation.social import Relationship


class ActionType(StrEnum):
    REST = "rest"
    MOVE = "move"
    GATHER_FOOD = "gather_food"
    GATHER_FUEL = "gather_fuel"
    SHARE = "share"
    EXCHANGE = "exchange"
    REPRODUCE = "reproduce"
    COOP_GATHER = "coop_gather"
    TRANSMIT_KNOWLEDGE = "transmit_knowledge"
    NONE = "none"


class DeathCause(StrEnum):
    STARVATION = "starvation"
    COLD = "cold"
    AGING = "aging"
    EXHAUSTION = "exhaustion"
    CAPACITY = "capacity"


@dataclass
class Dispositions:
    curiosity: float
    cooperation: float
    risk_tolerance: float
    resource_conservation: float
    sociability: float

    def clamp(self) -> None:
        attrs = (
            "curiosity",
            "cooperation",
            "risk_tolerance",
            "resource_conservation",
            "sociability",
        )
        for attr in attrs:
            setattr(self, attr, max(0.0, min(1.0, getattr(self, attr))))

    def as_dict(self) -> dict[str, float]:
        return {
            "curiosity": self.curiosity,
            "cooperation": self.cooperation,
            "risk_tolerance": self.risk_tolerance,
            "resource_conservation": self.resource_conservation,
            "sociability": self.sociability,
        }


@dataclass
class MemoryEntry:
    tick: int
    kind: str
    data: dict[str, Any]


@dataclass
class Agent:
    id: int
    parent_ids: tuple[int | None, int | None]
    generation: int
    x: int
    y: int
    birth_tick: int
    energy: int
    food: int
    fuel: int
    alive: bool = True
    death_tick: int | None = None
    death_cause: DeathCause | None = None
    current_action: ActionType = ActionType.NONE
    dispositions: Dispositions = field(
        default_factory=lambda: Dispositions(0.5, 0.5, 0.5, 0.5, 0.5)
    )
    last_reproduction_tick: int = -10_000
    reciprocity: dict[int, float] = field(default_factory=dict)
    relationships: dict[int, Relationship] = field(default_factory=dict)
    knowledge: list[KnowledgeEntry] = field(default_factory=list)
    skills: Skills = field(default_factory=Skills)
    activity_counts: dict[str, int] = field(default_factory=dict)
    learned_proficiency_fraction: float = 0.0
    memory: list[MemoryEntry] = field(default_factory=list)
    recent_actions: list[str] = field(default_factory=list)
    is_founder: bool = False
    reproductive_drive: float = 0.0
    intention: AgentIntention = field(default_factory=AgentIntention)
    offspring_count: int = 0
    last_decision_utilities: list[dict[str, float | str]] = field(default_factory=list)
    last_decision_components: list[dict[str, object]] = field(default_factory=list)
    reproductive_eligibility: dict[str, bool | str] = field(default_factory=dict)

    @property
    def age(self) -> int:
        return 0  # set externally via current tick

    def remember(self, tick: int, kind: str, data: dict[str, Any], capacity: int) -> None:
        self.memory.append(MemoryEntry(tick=tick, kind=kind, data=data))
        if len(self.memory) > capacity:
            self.memory = self.memory[-capacity:]

    def decay_memory(self, current_tick: int, decay_ticks: int, capacity: int) -> None:
        self.memory = [m for m in self.memory if current_tick - m.tick <= decay_ticks]
        if len(self.memory) > capacity:
            self.memory = self.memory[-capacity:]

    def reciprocity_with(self, other_id: int, default: float, social_memory: bool = False) -> float:
        if social_memory and other_id in self.relationships:
            return self.relationships[other_id].trust
        return self.reciprocity.get(other_id, default)

    def update_reciprocity(self, other_id: int, delta: float, default: float) -> None:
        base = self.reciprocity_with(other_id, default)
        self.reciprocity[other_id] = max(0.0, min(1.0, base + delta))

    def note_activity(self, action: str) -> None:
        self.activity_counts[action] = self.activity_counts.get(action, 0) + 1

    def snapshot_dict(
        self,
        tick: int,
        detailed: bool = True,
        *,
        demography: VitaDemographyConfig | None = None,
    ) -> dict[str, Any]:
        base = {
            "id": self.id,
            "parent_ids": list(self.parent_ids),
            "generation": self.generation,
            "x": self.x,
            "y": self.y,
            "birth_tick": self.birth_tick,
            "age": tick - self.birth_tick,
            "energy": self.energy,
            "food": self.food,
            "fuel": self.fuel,
            "alive": self.alive,
            "death_tick": self.death_tick,
            "death_cause": self.death_cause.value if self.death_cause else None,
            "current_action": self.current_action.value,
            "dispositions": self.dispositions.as_dict(),
            "is_founder": self.is_founder,
            "learned_proficiency_fraction": round(self.learned_proficiency_fraction, 4),
            "reproductive_drive": round(self.reproductive_drive, 4),
            "intention": self.intention.as_dict(),
            "offspring_count": self.offspring_count,
        }
        if demography is not None:
            from anthropos.simulation.vita_demography import developmental_stage

            base["developmental_stage"] = developmental_stage(self, tick, demography).value
        if self.reproductive_eligibility:
            base["reproductive_eligibility"] = self.reproductive_eligibility
        if detailed:
            base["skills"] = self.skills.as_dict()
            base["relationships"] = [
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
                for r in sorted(self.relationships.values(), key=lambda x: x.other_id)
            ]
            base["knowledge"] = [
                {
                    "resource_type": k.resource_type,
                    "x": k.x,
                    "y": k.y,
                    "abundance_est": k.abundance_est,
                    "observation_tick": k.observation_tick,
                    "source": k.source,
                    "source_agent_id": k.source_agent_id,
                    "confidence": round(k.confidence, 4),
                }
                for k in self.knowledge
            ]
            base["activity_counts"] = dict(self.activity_counts)
            if self.last_decision_utilities:
                base["last_decision_utilities"] = self.last_decision_utilities
            if self.last_decision_components:
                base["last_decision_components"] = self.last_decision_components
        return base