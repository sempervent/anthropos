"""Deterministic narrative summaries from recorded simulation events."""

from __future__ import annotations

from typing import Any

from anthropos.simulation.events import EventType

_IMPORTANCE = {
    EventType.BIRTH.value: 3,
    EventType.DEATH.value: 2,
    EventType.POPULATION_CAP.value: 2,
    EventType.KNOWLEDGE_TRANSMITTED.value: 1,
    EventType.COOP_GATHER.value: 2,
}


def _describe(event: dict[str, Any]) -> str:
    et = event.get("type", "")
    ids = event.get("agent_ids", [])
    tick = event.get("tick", 0)
    data = event.get("data", {})
    if et == EventType.BIRTH.value:
        gen = data.get("generation", "?")
        return f"Tick {tick}: birth recorded for agent {ids[0]} (generation {gen})."
    if et == EventType.DEATH.value:
        return (
            f"Tick {tick}: death recorded for agent {ids[0]} "
            f"(cause: {data.get('cause', 'unknown')})."
        )
    if et == EventType.POPULATION_CAP.value:
        return f"Tick {tick}: population cap condition recorded involving agents {ids}."
    if et == EventType.COOP_GATHER.value:
        return f"Tick {tick}: cooperative gathering recorded among agents {ids}."
    if et == EventType.KNOWLEDGE_TRANSMITTED.value:
        return f"Tick {tick}: knowledge transmission recorded from {ids[0]} to {ids[1]}."
    return f"Tick {tick}: event {et} recorded for agents {ids}."


def build_natural_history(
    events: list[dict[str, Any]],
    *,
    snapshot_interval: int = 5,
    metrics: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    first_birth = True
    first_gen_above_zero: set[int] = set()
    for event in events:
        et = event.get("type", "")
        entry: dict[str, Any] = {
            "tick": event.get("tick"),
            "approx_snapshot_index": (event.get("tick", 0) // max(snapshot_interval, 1)),
            "event_type": et,
            "agent_ids": event.get("agent_ids", []),
            "importance": _IMPORTANCE.get(et, 1),
            "kind": "simulation_event",
            "source_event_seq": event.get("seq"),
            "text": _describe(event),
        }
        if et == EventType.BIRTH.value and first_birth:
            entry["importance"] = 4
            entry["tags"] = ["first_reproduction"]
            first_birth = False
        if et == EventType.BIRTH.value:
            gen = event.get("data", {}).get("generation")
            if isinstance(gen, int) and gen not in first_gen_above_zero and gen > 0:
                entry["tags"] = ["first_descendant_generation", f"generation_{gen}"]
                first_gen_above_zero.add(gen)
        entries.append(entry)

    if metrics:
        term = metrics.get("termination")
        if term == "extinction":
            entries.append(
                {
                    "tick": metrics.get("tick"),
                    "kind": "analytical_observation",
                    "importance": 5,
                    "text": f"Run ended with extinction at tick {metrics.get('tick')}.",
                    "source_event_seq": None,
                }
            )
    return entries