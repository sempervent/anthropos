"""Structured simulation events."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class EventType(StrEnum):
    BIRTH = "birth"
    DEATH = "death"
    SHARE = "share"
    EXCHANGE = "exchange"
    EXCHANGE_REJECTED = "exchange_rejected"
    POPULATION_CAP = "population_cap"
    GATHER = "gather"
    MOVE = "move"
    KNOWLEDGE_TRANSMITTED = "knowledge_transmitted"
    KNOWLEDGE_RECEIVED = "knowledge_received"
    KNOWLEDGE_USED = "knowledge_used"
    COOP_GATHER = "coop_gather"
    REPRODUCTION_REJECTED = "reproduction_rejected"


class SimulationEvent(BaseModel):
    tick: int
    seq: int
    type: EventType
    agent_ids: list[int] = Field(default_factory=list)
    x: int | None = None
    y: int | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class EventLog:
    def __init__(self, retention: int) -> None:
        self._retention = retention
        self._events: list[SimulationEvent] = []
        self._seq = 0

    def emit(
        self,
        tick: int,
        event_type: EventType,
        agent_ids: list[int] | None = None,
        x: int | None = None,
        y: int | None = None,
        data: dict[str, Any] | None = None,
    ) -> SimulationEvent:
        self._seq += 1
        ev = SimulationEvent(
            tick=tick,
            seq=self._seq,
            type=event_type,
            agent_ids=agent_ids or [],
            x=x,
            y=y,
            data=data or {},
        )
        self._events.append(ev)
        if len(self._events) > self._retention:
            self._events = self._events[-self._retention :]
        return ev

    def all(self) -> list[SimulationEvent]:
        return list(self._events)

    def since_seq(self, seq: int) -> list[SimulationEvent]:
        return [e for e in self._events if e.seq > seq]

    def clear(self) -> None:
        self._events.clear()