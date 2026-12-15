"""Compact individual life-history registry for lineage and temporal resolution."""

from __future__ import annotations

from typing import Any

from anthropos.simulation.engine import Simulation

LIFE_HISTORY_SCHEMA_VERSION = "1.0"


def _minimal_record(agent: Any) -> dict[str, Any]:
    death_cause = agent.death_cause.value if agent.death_cause else None
    return {
        "id": int(agent.id),
        "parent_ids": list(agent.parent_ids),
        "generation": int(agent.generation),
        "birth_tick": int(agent.birth_tick),
        "death_tick": int(agent.death_tick) if agent.death_tick is not None else None,
        "death_cause": death_cause,
        "is_founder": bool(agent.is_founder),
        "offspring_count": int(agent.offspring_count),
    }


def validate_ancestry(individuals: dict[int, dict[str, Any]]) -> list[str]:
    """Return human-readable ancestry warnings (non-fatal)."""
    warnings: list[str] = []
    seen_ids = set(individuals.keys())
    for rec in individuals.values():
        aid = int(rec["id"])
        parents = [p for p in rec.get("parent_ids") or [] if p is not None]
        if len(parents) != len(set(parents)):
            warnings.append(f"individual_{aid}: duplicate parent reference")
        for pid in parents:
            pid = int(pid)
            if pid not in seen_ids:
                warnings.append(f"individual_{aid}: missing parent {pid}")
            if pid == aid:
                warnings.append(f"individual_{aid}: self-parent cycle")
        birth = int(rec["birth_tick"])
        for pid in parents:
            if pid in individuals:
                pb = int(individuals[pid]["birth_tick"])
                if pb > birth:
                    warnings.append(f"individual_{aid}: parent {pid} born after child")
    # cycle detection (limited depth for API exports)
    for start in individuals:
        visited: set[int] = set()
        cur: int | None = start
        steps = 0
        while cur is not None and cur in individuals and steps < len(individuals) + 2:
            if cur in visited:
                warnings.append(f"individual_{start}: ancestry cycle detected")
                break
            visited.add(cur)
            parents = [
                int(p)
                for p in individuals[cur].get("parent_ids") or []
                if p is not None and int(p) in individuals
            ]
            cur = parents[0] if parents else None
            steps += 1
    return warnings


def build_life_history_registry(sim: Simulation) -> dict[str, Any]:
    """Authoritative per-individual identity and lifetime metadata (pre-trim)."""
    individuals: dict[str, dict[str, Any]] = {}
    by_id: dict[int, dict[str, Any]] = {}
    for agent in sim.agents.values():
        rec = _minimal_record(agent)
        individuals[str(agent.id)] = rec
        by_id[int(agent.id)] = rec

    milestones: dict[str, list[dict[str, Any]]] = {}
    for ev in sim.events.all():
        if ev.type.value == "birth" and ev.agent_ids:
            aid = str(ev.agent_ids[0])
            milestones.setdefault(aid, []).append({"tick": ev.tick, "type": "birth"})
        elif ev.type.value == "death" and ev.agent_ids:
            aid = str(ev.agent_ids[0])
            milestones.setdefault(aid, []).append(
                {"tick": ev.tick, "type": "death", "cause": ev.data.get("cause")}
            )

    warnings = validate_ancestry(by_id)
    return {
        "schema_version": LIFE_HISTORY_SCHEMA_VERSION,
        "registry_complete": True,
        "final_tick": int(sim.tick),
        "individual_count": len(individuals),
        "individuals": individuals,
        "milestones": milestones,
        "ancestry_warnings": warnings,
    }


def merge_catalog_identities(
    catalog: dict[int, dict[str, Any]],
    registry: dict[str, Any],
    disposition_by_id: dict[int, dict[str, float]],
) -> dict[int, dict[str, Any]]:
    """Ensure agent_catalog contains every registered individual."""
    out = dict(catalog)
    individuals = registry.get("individuals") or {}
    for _key, rec in individuals.items():
        aid = int(rec["id"])
        if aid in out:
            continue
        entry: dict[str, Any] = {
            "id": aid,
            "parent_ids": rec.get("parent_ids"),
            "generation": rec.get("generation"),
            "birth_tick": rec.get("birth_tick"),
            "is_founder": rec.get("is_founder"),
        }
        if aid in disposition_by_id:
            entry["dispositions"] = disposition_by_id[aid]
        out[aid] = entry
    return out


def disposition_map_from_sim(sim: Simulation) -> dict[int, dict[str, float]]:
    return {int(a.id): a.dispositions.as_dict() for a in sim.agents.values()}