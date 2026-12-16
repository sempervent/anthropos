"""Scientific metrics and observational summaries."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from anthropos.simulation.agents import Agent, DeathCause
from anthropos.simulation.events import EventType, SimulationEvent
from anthropos.simulation.world import World

if TYPE_CHECKING:
    from anthropos.simulation.events import EventLog


def gini_coefficient(values: list[int]) -> float | None:
    """Gini for nonnegative holdings. Returns None if total is zero."""
    if not values:
        return None
    arr = np.array(values, dtype=np.float64)
    if arr.sum() <= 0:
        return None
    arr = np.sort(arr)
    n = len(arr)
    index = np.arange(1, n + 1)
    return float((2 * np.sum(index * arr) - (n + 1) * np.sum(arr)) / (n * np.sum(arr)))


def spatial_clusters_reference(agents: list[Agent], distance: int = 3) -> list[list[int]]:
    """Original quadratic neighbor scan (correctness reference)."""
    living = [a for a in agents if a.alive]
    if not living:
        return []
    ids = {a.id for a in living}
    positions = {a.id: (a.x, a.y) for a in living}
    visited: set[int] = set()
    clusters: list[list[int]] = []

    def neighbors(aid: int) -> list[int]:
        ax, ay = positions[aid]
        out: list[int] = []
        for oid, (ox, oy) in positions.items():
            if oid == aid:
                continue
            if abs(ax - ox) + abs(ay - oy) <= distance:
                out.append(oid)
        return out

    for aid in sorted(ids):
        if aid in visited:
            continue
        stack = [aid]
        component: list[int] = []
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            component.append(cur)
            for nb in neighbors(cur):
                if nb not in visited:
                    stack.append(nb)
        clusters.append(sorted(component))
    return clusters


def spatial_clusters(agents: list[Agent], distance: int = 3) -> list[list[int]]:
    """Connected components among living agents within Manhattan distance."""
    living = [a for a in agents if a.alive]
    if not living:
        return []
    from anthropos.simulation.spatial import manhattan_offsets

    positions = {a.id: (a.x, a.y) for a in living}
    ids = sorted(positions.keys())
    cell_to_ids: dict[tuple[int, int], list[int]] = {}
    for aid in ids:
        cell_to_ids.setdefault(positions[aid], []).append(aid)

    parent = {aid: aid for aid in ids}

    def find(aid: int) -> int:
        while parent[aid] != aid:
            parent[aid] = parent[parent[aid]]
            aid = parent[aid]
        return aid

    def unite(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    offsets = manhattan_offsets(distance)
    for aid in ids:
        ax, ay = positions[aid]
        for dx, dy in offsets:
            if dx == 0 and dy == 0:
                continue
            for nb in cell_to_ids.get((ax + dx, ay + dy), ()):
                if nb != aid:
                    unite(aid, nb)

    groups: dict[int, list[int]] = {}
    for aid in ids:
        groups.setdefault(find(aid), []).append(aid)
    return [sorted(g) for g in sorted(groups.values(), key=lambda g: g[0])]


class MetricsCollector:
    def __init__(self, metrics_interval: int) -> None:
        self.metrics_interval = metrics_interval
        self.series: list[dict[str, Any]] = []
        self.cumulative_births = 0
        self.cumulative_deaths = 0
        self.death_causes: dict[str, int] = {c.value: 0 for c in DeathCause}
        self.exchange_success = 0
        self.share_events = 0
        self._last_event_seq = 0

    def note_events(self, events: list[SimulationEvent]) -> None:
        for e in events:
            if e.seq <= self._last_event_seq:
                continue
            self._last_event_seq = max(self._last_event_seq, e.seq)
            if e.type == EventType.BIRTH:
                self.cumulative_births += 1
            elif e.type == EventType.DEATH:
                self.cumulative_deaths += 1
                cause = e.data.get("cause", "unknown")
                self.death_causes[cause] = self.death_causes.get(cause, 0) + 1
            elif e.type == EventType.EXCHANGE:
                self.exchange_success += 1
            elif e.type == EventType.SHARE:
                self.share_events += 1

    def note_new_events(self, log: EventLog) -> None:
        self.note_events(log.since_seq(self._last_event_seq))

    def sample(self, tick: int, world: World, agents: dict[int, Agent]) -> dict[str, Any] | None:
        if tick % self.metrics_interval != 0 and tick != 0:
            return None
        living = [a for a in agents.values() if a.alive]
        pop = len(living)
        mean_energy = float(np.mean([a.energy for a in living])) if living else 0.0
        food_holdings = [a.food for a in living]
        fuel_holdings = [a.fuel for a in living]
        generations: dict[int, int] = {}
        for a in living:
            generations[a.generation] = generations.get(a.generation, 0) + 1

        disp_means = {}
        if living:
            for key in living[0].dispositions.as_dict():
                disp_means[key] = float(np.mean([getattr(a.dispositions, key) for a in living]))

        density = np.zeros((world.height, world.width), dtype=np.int32)
        for a in living:
            density[a.y, a.x] += 1

        clusters = spatial_clusters(living)
        cluster_sizes = [len(c) for c in clusters]

        point: dict[str, Any] = {
            "tick": tick,
            "population": pop,
            "births_cumulative": self.cumulative_births,
            "deaths_cumulative": self.cumulative_deaths,
            "death_causes": dict(self.death_causes),
            "mean_energy": round(mean_energy, 4),
            "world_food_available": world.total_food_available(),
            "world_fuel_available": world.total_fuel_available(),
            "mean_food_holding": float(np.mean(food_holdings)) if food_holdings else 0.0,
            "mean_fuel_holding": float(np.mean(fuel_holdings)) if fuel_holdings else 0.0,
            "gini_food_holdings": gini_coefficient(food_holdings),
            "gini_fuel_holdings": gini_coefficient(fuel_holdings),
            "exchange_success_cumulative": self.exchange_success,
            "share_events_cumulative": self.share_events,
            "mean_dispositions": disp_means,
            "generation_distribution": generations,
            "cluster_count": len(clusters),
            "cluster_sizes": cluster_sizes,
            "max_density": int(density.max()) if pop else 0,
        }
        self.series.append(point)
        return point

    def summary(self, **context: Any) -> dict[str, Any]:
        social_stats: dict[str, Any] = {}
        agents: dict[int, Agent] | None = context.get("agents")
        mechanisms = context.get("mechanisms")
        learning = context.get("learning")
        if agents and mechanisms and getattr(mechanisms, "social_memory", False):
            living = [a for a in agents.values() if a.alive]
            rel_counts = [len(a.relationships) for a in living]
            trusts: list[float] = []
            for a in living:
                trusts.extend(r.trust for r in a.relationships.values())
            social_stats = {
                "mean_relationship_count": float(np.mean(rel_counts)) if rel_counts else 0.0,
                "mean_trust": float(np.mean(trusts)) if trusts else None,
            }
        skill_stats: dict[str, Any] = {}
        if agents and mechanisms and getattr(mechanisms, "individual_learning", False) and learning:
            living = [a for a in agents.values() if a.alive]
            if living:
                skill_stats = {
                    "mean_food_gather_skill": float(
                        np.mean([a.skills.food_gather for a in living])
                    ),
                    "mean_specialization_entropy": float(
                        np.mean(
                            [
                                learning.specialization_entropy(a.activity_counts) or 0.0
                                for a in living
                            ]
                        )
                    ),
                }
        return {
            "points": self.series,
            "final": self.series[-1] if self.series else {},
            "cumulative_births": self.cumulative_births,
            "cumulative_deaths": self.cumulative_deaths,
            "death_causes": self.death_causes,
            "exchange_success": self.exchange_success,
            "share_events": self.share_events,
            "social": social_stats,
            "skills": skill_stats,
        }