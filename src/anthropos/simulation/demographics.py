"""Structured demographic and reproduction instrumentation."""

from __future__ import annotations

from collections import Counter, defaultdict
from enum import StrEnum
from typing import Any

from anthropos.simulation.agents import Agent, DeathCause


class RejectionReason(StrEnum):
    NOT_ADJACENT = "not_adjacent"
    PARTNER_MISSING = "partner_missing"
    PARTNER_DEAD = "partner_dead"
    COOLDOWN = "cooldown"
    TOO_YOUNG = "too_young"
    LOW_ENERGY = "low_energy"
    LOW_FOOD = "low_food"
    LOW_FUEL = "low_fuel"
    POPULATION_CAP = "population_cap"
    NO_BIRTH_SITE = "no_birth_site"
    PARTNER_INELIGIBLE = "partner_ineligible"


class DemographicsCollector:
    def __init__(self) -> None:
        self.births_by_generation: Counter[int] = Counter()
        self.deaths_by_cause: Counter[str] = Counter()
        self.deaths_by_generation: Counter[int] = Counter()
        self.ages_at_death: list[int] = []
        self.reproduction_attempts = 0
        self.reproduction_successes = 0
        self.rejection_reasons: Counter[str] = Counter()
        self.birth_placement_failures = 0
        self.ticks_low_energy: Counter[int] = Counter()
        self.ticks_low_food: Counter[int] = Counter()
        self.founder_deaths = 0
        self.descendant_deaths = 0
        self.gathered_food_total = 0
        self.consumed_food_total = 0
        self._eligible_at_tick: dict[int, int] = {}
        self._partners_nearby_sum = 0
        self._partners_nearby_samples = 0

    def note_reproduction_failure(self, reason: RejectionReason) -> None:
        self.reproduction_attempts += 1
        self.rejection_reasons[reason.value] += 1

    def note_reproduction_success(self, generation: int) -> None:
        self.reproduction_attempts += 1
        self.reproduction_successes += 1
        self.births_by_generation[generation] += 1

    def note_birth_placement_failure(self) -> None:
        self.birth_placement_failures += 1

    def note_death(self, agent: Agent, tick: int) -> None:
        cause = agent.death_cause.value if agent.death_cause else "unknown"
        self.deaths_by_cause[cause] += 1
        self.deaths_by_generation[agent.generation] += 1
        self.ages_at_death.append(tick - agent.birth_tick)
        if agent.generation == 0:
            self.founder_deaths += 1
        else:
            self.descendant_deaths += 1

    def note_physiology(self, agent: Agent, energy_threshold: int, food_threshold: int) -> None:
        if agent.energy < energy_threshold:
            self.ticks_low_energy[agent.id] += 1
        if agent.food < food_threshold:
            self.ticks_low_food[agent.id] += 1

    def note_partner_availability(self, count: int) -> None:
        self._partners_nearby_sum += count
        self._partners_nearby_samples += 1

    def sample_eligible(self, tick: int, count: int) -> None:
        self._eligible_at_tick[tick] = count

    def summary(self) -> dict[str, Any]:
        mean_partners = (
            self._partners_nearby_sum / self._partners_nearby_samples
            if self._partners_nearby_samples
            else 0.0
        )
        age_at_death_stats: dict[str, float | None] = {}
        if self.ages_at_death:
            sorted_ages = sorted(self.ages_at_death)
            mid = len(sorted_ages) // 2
            age_at_death_stats = {
                "mean": sum(sorted_ages) / len(sorted_ages),
                "median": float(sorted_ages[mid]),
                "count": len(sorted_ages),
            }
        return {
            "births_by_generation": dict(self.births_by_generation),
            "deaths_by_cause": dict(self.deaths_by_cause),
            "deaths_by_generation": dict(self.deaths_by_generation),
            "ages_at_death": age_at_death_stats,
            "reproduction_attempts": self.reproduction_attempts,
            "reproduction_successes": self.reproduction_successes,
            "rejection_reasons": dict(self.rejection_reasons),
            "birth_placement_failures": self.birth_placement_failures,
            "ticks_below_critical_energy": sum(self.ticks_low_energy.values()),
            "ticks_below_critical_food": sum(self.ticks_low_food.values()),
            "founder_deaths": self.founder_deaths,
            "descendant_deaths": self.descendant_deaths,
            "mean_partners_nearby_when_repro_considered": round(mean_partners, 4),
            "food_acquired": self.gathered_food_total,
            "food_consumed": self.consumed_food_total,
        }