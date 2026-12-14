"""Individual agents, dispositions, memory, and relationships."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ActionType(StrEnum):
    REST = "rest"
    MOVE = "move"
    GATHER_FOOD = "gather_food"
    GATHER_FUEL = "gather_fuel"
    SHARE = "share"
    EXCHANGE = "exchange"
    REPRODUCE = "reproduce"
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
    memory: list[MemoryEntry] = field(default_factory=list)
    recent_actions: list[str] = field(default_factory=list)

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

    def reciprocity_with(self, other_id: int, default: float) -> float:
        return self.reciprocity.get(other_id, default)

    def update_reciprocity(self, other_id: int, delta: float, default: float) -> None:
        base = self.reciprocity_with(other_id, default)
        self.reciprocity[other_id] = max(0.0, min(1.0, base + delta))

    def snapshot_dict(self, tick: int) -> dict[str, Any]:
        return {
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
        }