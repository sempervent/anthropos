"""Persistent local intentions (partner seeking, future trade/return-to-resource)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class IntentionKind(StrEnum):
    NONE = "none"
    SEEK_PARTNER = "seek_partner"
    SEEK_RESOURCE = "seek_resource"


@dataclass
class AgentIntention:
    kind: IntentionKind = IntentionKind.NONE
    target_agent_id: int | None = None
    target_xy: tuple[int, int] | None = None
    started_tick: int = 0
    expires_tick: int = 0

    def clear(self) -> None:
        self.kind = IntentionKind.NONE
        self.target_agent_id = None
        self.target_xy = None
        self.started_tick = 0
        self.expires_tick = 0

    def is_active(self, tick: int) -> bool:
        return self.kind != IntentionKind.NONE and tick <= self.expires_tick

    def as_dict(self) -> dict[str, int | str | tuple[int, int] | None]:
        return {
            "kind": self.kind.value,
            "target_agent_id": self.target_agent_id,
            "target_xy": self.target_xy,
            "started_tick": self.started_tick,
            "expires_tick": self.expires_tick,
        }