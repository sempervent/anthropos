"""Observational social community detection (does not affect agent decisions)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from anthropos.simulation.events import EventType, SimulationEvent


@dataclass
class CommunitySnapshot:
    tick: int
    communities: list[list[int]]
    community_ids: list[int]
    persistence: dict[int, float] = field(default_factory=dict)


class CommunityAnalyzer:
    """Deterministic union-find on weighted interaction edges."""

    def __init__(self, edge_threshold: float = 1.5, lookback_ticks: int = 40) -> None:
        self.edge_threshold = edge_threshold
        self.lookback_ticks = lookback_ticks
        self._prev_members: dict[int, set[int]] = {}
        self._next_community_id = 1
        self.history: list[CommunitySnapshot] = []
        self.observational_events: list[dict[str, Any]] = []

    def _interaction_weight(self, event: SimulationEvent) -> float:
        if event.type == EventType.SHARE:
            return 1.0
        if event.type == EventType.EXCHANGE:
            return 1.2
        if event.type == EventType.KNOWLEDGE_TRANSMITTED:
            return 0.8
        if event.type == EventType.COOP_GATHER:
            return 1.0
        return 0.0

    def _build_edges(
        self, events: list[SimulationEvent], tick: int
    ) -> dict[tuple[int, int], float]:
        edges: dict[tuple[int, int], float] = {}
        for e in events:
            if e.tick < tick - self.lookback_ticks or e.tick > tick:
                continue
            w = self._interaction_weight(e)
            if w <= 0 or len(e.agent_ids) < 2:
                continue
            for i, a in enumerate(e.agent_ids):
                for b in e.agent_ids[i + 1 :]:
                    key = (min(a, b), max(a, b))
                    edges[key] = edges.get(key, 0.0) + w
        return edges

    def detect(
        self, tick: int, living_ids: set[int], events: list[SimulationEvent]
    ) -> CommunitySnapshot:
        edges = self._build_edges(events, tick)
        parent: dict[int, int] = {a: a for a in living_ids}

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a: int, b: int) -> None:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        for (a, b), w in sorted(edges.items()):
            if w >= self.edge_threshold and a in living_ids and b in living_ids:
                union(a, b)

        groups: dict[int, list[int]] = {}
        for aid in sorted(living_ids):
            root = find(aid)
            groups.setdefault(root, []).append(aid)

        communities = [sorted(g) for g in groups.values() if len(g) >= 2]
        communities.sort(key=lambda g: (-len(g), g[0]))

        ids: list[int] = []
        persistence: dict[int, float] = {}
        new_prev: dict[int, set[int]] = {}
        for comm in communities:
            cid = self._match_community(comm)
            ids.append(cid)
            new_prev[cid] = set(comm)
            if cid in self._prev_members:
                prev = self._prev_members[cid]
                overlap = len(prev & set(comm)) / max(len(prev | set(comm)), 1)
                persistence[cid] = overlap
            else:
                self.observational_events.append(
                    {
                        "tick": tick,
                        "type": "community_formed",
                        "community_id": cid,
                        "size": len(comm),
                    }
                )
                persistence[cid] = 0.0

        dissolved = set(self._prev_members) - set(new_prev)
        for cid in dissolved:
            self.observational_events.append(
                {"tick": tick, "type": "community_dissolved", "community_id": cid}
            )

        self._prev_members = new_prev
        snap = CommunitySnapshot(
            tick=tick,
            communities=communities,
            community_ids=ids,
            persistence=persistence,
        )
        self.history.append(snap)
        return snap

    def _match_community(self, members: list[int]) -> int:
        best_id: int | None = None
        best_overlap = 0.0
        mem_set = set(members)
        for cid, prev in self._prev_members.items():
            overlap = len(prev & mem_set) / max(len(prev | mem_set), 1)
            if overlap > best_overlap:
                best_overlap = overlap
                best_id = cid
        if best_id is not None and best_overlap >= 0.35:
            return best_id
        cid = self._next_community_id
        self._next_community_id += 1
        return cid

    def metrics_from_snapshot(
        self, snap: CommunitySnapshot, holdings: dict[int, tuple[int, int]]
    ) -> dict[str, Any]:
        if not snap.communities:
            return {
                "community_count": 0,
                "sizes": [],
                "mean_internal_density": 0.0,
                "mean_persistence": 0.0,
            }
        sizes = [len(c) for c in snap.communities]
        persist_vals = list(snap.persistence.values())
        return {
            "community_count": len(snap.communities),
            "sizes": sizes,
            "mean_persistence": sum(persist_vals) / len(persist_vals) if persist_vals else 0.0,
            "community_ids": snap.community_ids,
        }