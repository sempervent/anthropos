"""Structured utility decomposition for optional decision tracing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class UtilityComponents:
    action: str
    eligible: bool = True
    exclusion_reason: str | None = None
    need_improvements: dict[str, float] = field(default_factory=dict)
    need_weights: dict[str, float] = field(default_factory=dict)
    resource_costs: dict[str, float] = field(default_factory=dict)
    energy_costs: float = 0.0
    disposition_modifier: float = 0.0
    skill_modifier: float = 0.0
    stochastic_modifier: float = 0.0
    base_score: float = 0.0
    final_utility: float = 0.0

    def recompute_base(self) -> float:
        need_sum = sum(
            self.need_improvements.get(k, 0.0) * self.need_weights.get(k, 1.0)
            for k in self.need_improvements
        )
        cost_sum = sum(self.resource_costs.values()) + self.energy_costs
        self.base_score = (
            need_sum
            - cost_sum
            + self.disposition_modifier
            + self.skill_modifier
        )
        return self.base_score

    def as_dict(self) -> dict[str, Any]:
        self.recompute_base()
        return {
            "action": self.action,
            "eligible": self.eligible,
            "exclusion_reason": self.exclusion_reason,
            "need_improvements": dict(self.need_improvements),
            "need_weights": dict(self.need_weights),
            "resource_costs": dict(self.resource_costs),
            "energy_costs": round(self.energy_costs, 6),
            "disposition_modifier": round(self.disposition_modifier, 6),
            "skill_modifier": round(self.skill_modifier, 6),
            "stochastic_modifier": round(self.stochastic_modifier, 6),
            "base_score": round(self.base_score, 6),
            "final_utility": round(self.final_utility, 6),
        }