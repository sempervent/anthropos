"""Bounded resource-location knowledge and voluntary transmission."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from anthropos.models.societas import KnowledgeConfig

SourceKind = Literal["observed", "received"]


@dataclass
class KnowledgeEntry:
    resource_type: str
    x: int
    y: int
    abundance_est: int
    observation_tick: int
    source: SourceKind
    source_agent_id: int | None
    confidence: float

    def clamp_confidence(self) -> None:
        self.confidence = max(0.0, min(1.0, self.confidence))


class KnowledgeStore:
    def __init__(self, config: KnowledgeConfig) -> None:
        self.config = config

    def _key(self, resource_type: str, x: int, y: int) -> tuple[str, int, int]:
        return (resource_type, x, y)

    def observe(
        self,
        entries: list[KnowledgeEntry],
        resource_type: str,
        x: int,
        y: int,
        abundance: int,
        tick: int,
    ) -> KnowledgeEntry:
        key = self._key(resource_type, x, y)
        for e in entries:
            if (e.resource_type, e.x, e.y) == key:
                entries.remove(e)
                break
        entry = KnowledgeEntry(
            resource_type=resource_type,
            x=x,
            y=y,
            abundance_est=abundance,
            observation_tick=tick,
            source="observed",
            source_agent_id=None,
            confidence=0.95,
        )
        entries.append(entry)
        self._trim(entries)
        return entry

    def receive(
        self,
        entries: list[KnowledgeEntry],
        resource_type: str,
        x: int,
        y: int,
        abundance: int,
        tick: int,
        from_agent: int,
        parent_confidence: float,
    ) -> KnowledgeEntry | None:
        conf = parent_confidence * self.config.transmission_fidelity
        if conf < self.config.min_usable_confidence:
            return None
        entry = KnowledgeEntry(
            resource_type=resource_type,
            x=x,
            y=y,
            abundance_est=abundance,
            observation_tick=tick,
            source="received",
            source_agent_id=from_agent,
            confidence=conf,
        )
        entry.clamp_confidence()
        key = self._key(resource_type, x, y)
        for i, e in enumerate(entries):
            if (e.resource_type, e.x, e.y) == key:
                if e.confidence >= entry.confidence:
                    return None
                entries.pop(i)
                break
        entries.append(entry)
        self._trim(entries)
        return entry

    def decay(self, entries: list[KnowledgeEntry], tick: int) -> None:
        fresh: list[KnowledgeEntry] = []
        for e in entries:
            age = tick - e.observation_tick
            if age > self.config.staleness_ticks:
                continue
            e.confidence *= max(0.0, 1.0 - self.config.confidence_decay_per_tick * age)
            if e.confidence >= self.config.min_usable_confidence:
                fresh.append(e)
        entries[:] = fresh
        self._trim(entries)

    def _trim(self, entries: list[KnowledgeEntry]) -> None:
        if len(entries) <= self.config.memory_capacity:
            return
        entries.sort(key=lambda e: (e.confidence, e.observation_tick), reverse=True)
        del entries[self.config.memory_capacity :]

    def as_list(self, entries: list[KnowledgeEntry]) -> list[dict[str, Any]]:
        return [
            {
                "resource_type": e.resource_type,
                "x": e.x,
                "y": e.y,
                "abundance_est": e.abundance_est,
                "observation_tick": e.observation_tick,
                "source": e.source,
                "source_agent_id": e.source_agent_id,
                "confidence": round(e.confidence, 4),
            }
            for e in sorted(entries, key=lambda k: (-k.confidence, k.x, k.y))
        ]