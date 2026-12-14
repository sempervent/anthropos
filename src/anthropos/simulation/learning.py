"""Experience-dependent proficiency with diminishing returns."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from anthropos.models.config import LearningConfig


@dataclass
class Skills:
    food_gather: float = 0.15
    fuel_gather: float = 0.15
    navigation: float = 0.15

    def clamp(self, minimum: float, maximum: float) -> None:
        self.food_gather = max(minimum, min(maximum, self.food_gather))
        self.fuel_gather = max(minimum, min(maximum, self.fuel_gather))
        self.navigation = max(minimum, min(maximum, self.navigation))

    def as_dict(self) -> dict[str, float]:
        return {
            "food_gather": round(self.food_gather, 4),
            "fuel_gather": round(self.fuel_gather, 4),
            "navigation": round(self.navigation, 4),
        }


class LearningSystem:
    def __init__(self, config: LearningConfig) -> None:
        self.config = config

    def decay(self, skills: Skills) -> None:
        if self.config.skill_decay_per_tick <= 0:
            return
        skills.food_gather -= self.config.skill_decay_per_tick
        skills.fuel_gather -= self.config.skill_decay_per_tick
        skills.navigation -= self.config.skill_decay_per_tick
        skills.clamp(self.config.min_proficiency, self.config.max_proficiency)

    def learn_food(self, skills: Skills) -> None:
        delta = self.config.learning_rate * (1.0 - skills.food_gather / self.config.max_proficiency)
        skills.food_gather += delta
        skills.clamp(self.config.min_proficiency, self.config.max_proficiency)

    def learn_fuel(self, skills: Skills) -> None:
        delta = self.config.learning_rate * (1.0 - skills.fuel_gather / self.config.max_proficiency)
        skills.fuel_gather += delta
        skills.clamp(self.config.min_proficiency, self.config.max_proficiency)

    def learn_navigation(self, skills: Skills) -> None:
        delta = self.config.learning_rate * (1.0 - skills.navigation / self.config.max_proficiency)
        skills.navigation += delta
        skills.clamp(self.config.min_proficiency, self.config.max_proficiency)

    def gather_multiplier(self, skills: Skills, resource: str) -> float:
        prof = skills.food_gather if resource == "food" else skills.fuel_gather
        return 1.0 + prof * self.config.gather_productivity_scale

    def move_cost_modifier(self, skills: Skills) -> float:
        return max(0.5, 1.0 - skills.navigation * self.config.navigation_cost_scale)

    def specialization_entropy(self, activity_counts: dict[str, int]) -> float | None:
        total = sum(activity_counts.values())
        if total <= 0:
            return None
        import math

        ent = 0.0
        for c in activity_counts.values():
            if c <= 0:
                continue
            p = c / total
            ent -= p * math.log(p)
        max_ent = math.log(max(len(activity_counts), 1))
        if max_ent <= 0:
            return 0.0
        return ent / max_ent