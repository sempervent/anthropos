"""Funnel instrumentation for reproduction decision stages."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ReproductionPipelineDiagnostics:
    """Counts agents entering each stage; denominators are living agents per tick sample."""

    living_samples: int = 0
    alive: int = 0
    reproductive_age: int = 0
    physiological_ok: int = 0
    resource_ok: int = 0
    cooldown_ok: int = 0
    partner_in_perception: int = 0
    partner_in_interaction_range: int = 0
    partner_mutually_eligible: int = 0
    candidate_generated: int = 0
    candidate_scored: int = 0
    candidate_won: int = 0
    partner_accepted: int = 0
    birth_site_ok: int = 0
    succeeded: int = 0

    utility_reproduce: list[float] = field(default_factory=list)
    utility_winner: list[float] = field(default_factory=list)
    utility_when_reproduce_lost: list[float] = field(default_factory=list)

    eligibility_ticks: Counter[int] = field(default_factory=Counter)
    opportunity_ticks: Counter[int] = field(default_factory=Counter)
    by_generation: dict[int, dict[str, int]] = field(default_factory=dict)

    _GEN_KEYS = frozenset(
        {
            "reproductive_age",
            "physiological_ok",
            "resource_ok",
            "partner_mutually_eligible",
            "candidate_generated",
            "candidate_won",
            "succeeded",
            "deaths",
            "births",
        }
    )

    def inc_generation(self, generation: int, key: str, amount: int = 1) -> None:
        if key not in self._GEN_KEYS:
            return
        bucket = self.by_generation.setdefault(generation, {})
        bucket[key] = bucket.get(key, 0) + amount

    def note_tick_sample(self, living: int) -> None:
        self.living_samples += living

    def funnel_rates(self) -> dict[str, float | None]:
        def rate(num: int, den: int) -> float | None:
            return round(num / den, 6) if den else None

        base = self.living_samples or self.alive or 1
        return {
            "reproductive_age_rate": rate(self.reproductive_age, base),
            "physiological_rate": rate(self.physiological_ok, max(self.reproductive_age, 1)),
            "resource_rate": rate(self.resource_ok, max(self.physiological_ok, 1)),
            "mutual_partner_rate": rate(
                self.partner_mutually_eligible, max(self.partner_in_interaction_range, 1)
            ),
            "candidate_win_rate": rate(self.candidate_won, max(self.candidate_generated, 1)),
            "success_rate": rate(self.succeeded, max(self.candidate_won, 1)),
        }

    def utility_summary(self) -> dict[str, Any]:
        def stats(vals: list[float]) -> dict[str, float | int | None]:
            if not vals:
                return {"count": 0, "mean": None, "median": None}
            s = sorted(vals)
            return {
                "count": len(s),
                "mean": round(sum(s) / len(s), 4),
                "median": round(s[len(s) // 2], 4),
            }

        return {
            "reproduce": stats(self.utility_reproduce),
            "winner": stats(self.utility_winner),
            "reproduce_when_lost": stats(self.utility_when_reproduce_lost),
        }

    def summary(self) -> dict[str, Any]:
        return {
            "stages": {
                "living_agent_samples": self.living_samples,
                "alive": self.alive,
                "reproductive_age": self.reproductive_age,
                "physiological_ok": self.physiological_ok,
                "resource_ok": self.resource_ok,
                "cooldown_ok": self.cooldown_ok,
                "partner_in_perception": self.partner_in_perception,
                "partner_in_interaction_range": self.partner_in_interaction_range,
                "partner_mutually_eligible": self.partner_mutually_eligible,
                "candidate_generated": self.candidate_generated,
                "candidate_scored": self.candidate_scored,
                "candidate_won": self.candidate_won,
                "partner_accepted": self.partner_accepted,
                "birth_site_ok": self.birth_site_ok,
                "succeeded": self.succeeded,
            },
            "funnel_rates": self.funnel_rates(),
            "utility_distributions": self.utility_summary(),
            "ticks_fully_eligible_no_partner": sum(
                1 for _ in range(len(self.eligibility_ticks))
            ),
            "mean_eligibility_ticks": (
                round(sum(self.eligibility_ticks.values()) / len(self.eligibility_ticks), 2)
                if self.eligibility_ticks
                else 0.0
            ),
            "mean_opportunity_ticks": (
                round(sum(self.opportunity_ticks.values()) / len(self.opportunity_ticks), 2)
                if self.opportunity_ticks
                else 0.0
            ),
            "by_generation": dict(self.by_generation),
        }