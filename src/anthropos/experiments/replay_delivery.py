"""Replay frame selection and compact delivery for API responses."""

from __future__ import annotations

from typing import Any

_CATALOG_KEYS = (
    "id",
    "parent_ids",
    "generation",
    "birth_tick",
    "is_founder",
    "dispositions",
)

_DYNAMIC_AGENT_KEYS = (
    "id",
    "x",
    "y",
    "age",
    "energy",
    "food",
    "fuel",
    "alive",
    "death_tick",
    "death_cause",
    "current_action",
    "learned_proficiency_fraction",
    "reproductive_drive",
    "intention",
    "reproductive_eligibility",
    "developmental_stage",
    "offspring_count",
)

_SLIM_AGENT_KEYS = (
    "id",
    "parent_ids",
    "generation",
    "x",
    "y",
    "birth_tick",
    "age",
    "energy",
    "food",
    "fuel",
    "alive",
    "death_tick",
    "death_cause",
    "current_action",
    "is_founder",
    "learned_proficiency_fraction",
    "reproductive_drive",
    "intention",
    "reproductive_eligibility",
    "developmental_stage",
    "offspring_count",
)


def target_replay_frame_count(completed_ticks: int) -> int:
    """UI replay quality targets (meaningful frames, not engine snapshots)."""
    if completed_ticks <= 0:
        return 0
    if completed_ticks <= 40:
        return max(2, min(completed_ticks + 1, 24))
    if completed_ticks <= 120:
        return 60
    if completed_ticks <= 600:
        return max(60, min(250, completed_ticks // 2 + 1))
    if completed_ticks <= 2000:
        return max(100, min(400, completed_ticks // 5 + 1))
    return max(100, min(500, completed_ticks // 10 + 1))


def _compress_standard_dynamic(row: dict[str, Any]) -> dict[str, Any]:
    """Shrink high-cardinality standard replay rows while preserving observability."""
    out: dict[str, Any] = {}
    for key in _DYNAMIC_AGENT_KEYS:
        if key in row and key not in ("intention", "reproductive_eligibility"):
            out[key] = row[key]
    intention = row.get("intention")
    if isinstance(intention, dict):
        out["intention_kind"] = intention.get("kind")
        target = intention.get("target_agent_id")
        if target is not None:
            out["intention_target"] = target
    elig = row.get("reproductive_eligibility")
    if isinstance(elig, dict):
        if elig.get("stage") and "developmental_stage" not in out:
            out["developmental_stage"] = elig["stage"]
        failing = [name for name, val in elig.items() if name != "stage" and val is False]
        if failing:
            out["repro_ineligible"] = failing
    return out


def _agent_row(agent: dict[str, Any], *, detailed: bool) -> dict[str, Any]:
    if not agent.get("alive", True) and not detailed:
        return {}
    if detailed:
        return dict(agent)
    return {k: agent[k] for k in _SLIM_AGENT_KEYS if k in agent}


def build_agent_catalog(snapshots: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    catalog: dict[int, dict[str, Any]] = {}
    for snap in snapshots:
        for agent in snap.get("agents", []):
            aid = int(agent["id"])
            if aid in catalog:
                continue
            catalog[aid] = {k: agent[k] for k in _CATALOG_KEYS if k in agent}
    return catalog


def slim_snapshot(
    snap: dict[str, Any],
    *,
    include_resource_grids: bool,
    detailed_agents: bool,
    use_catalog: bool,
) -> dict[str, Any]:
    if use_catalog and not detailed_agents:
        tick = int(snap["tick"])
        agents = [
            _compress_standard_dynamic(a)
            for a in snap.get("agents", [])
            if a.get("alive")
            or (a.get("death_tick") is not None and int(a["death_tick"]) == tick)
        ]
    else:
        agents = [
            row
            for a in snap.get("agents", [])
            if (row := _agent_row(a, detailed=detailed_agents))
        ]
    out: dict[str, Any] = {
        "tick": int(snap["tick"]),
        "agents": agents,
        "world_food": snap.get("world_food"),
        "world_fuel": snap.get("world_fuel"),
    }
    if include_resource_grids:
        if "food" in snap:
            out["food"] = snap["food"]
        if "fuel" in snap:
            out["fuel"] = snap["fuel"]
    return out


def _index_by_tick(snaps: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    for s in snaps:
        out[int(s["tick"])] = s
    return out


def select_replay_ticks(all_ticks: list[int], final_tick: int, target: int) -> list[int]:
    if target <= 0 or not all_ticks:
        return []
    uniq = sorted(set(all_ticks))
    if len(uniq) <= target:
        return uniq
    if final_tick not in uniq:
        uniq.append(final_tick)
        uniq.sort()
    first = uniq[0]
    last = final_tick if final_tick in uniq else uniq[-1]
    middle = [t for t in uniq if t not in (first, last)]
    need = max(0, target - 2)
    if need == 0:
        return [first, last]
    selected_middle: list[int] = []
    if len(middle) <= need:
        selected_middle = middle
    else:
        step = (len(middle) - 1) / max(1, need - 1)
        for i in range(need):
            selected_middle.append(middle[min(len(middle) - 1, round(i * step))])
    ordered = [first, *selected_middle, last]
    deduped: list[int] = []
    for t in ordered:
        if t not in deduped:
            deduped.append(t)
    return deduped


def refresh_replay_metadata(det: dict[str, Any]) -> None:
    """Update replay block to reflect snapshots currently present on the payload."""
    snaps = det.get("snapshots") or []
    if not snaps:
        det.pop("replay", None)
        return
    ticks = [int(s["tick"]) for s in snaps]
    gaps = [ticks[i + 1] - ticks[i] for i in range(len(ticks) - 1)]
    replay = dict(det.get("replay") or {})
    replay.update(
        {
            "delivered_frame_count": len(snaps),
            "chosen_ticks": ticks,
            "tick_gap_min": min(gaps) if gaps else None,
            "tick_gap_median": sorted(gaps)[len(gaps) // 2] if gaps else None,
            "tick_gap_max": max(gaps) if gaps else None,
            "downsampled": replay.get("engine_snapshot_count", len(snaps)) > len(snaps),
        }
    )
    det["replay"] = replay


def prepare_replay_snapshots(
    raw_snapshots: list[dict[str, Any]],
    final_snapshot: dict[str, Any],
    *,
    final_tick: int,
    detailed_agents: bool,
) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]], dict[str, Any]]:
    """Select, slim, and annotate replay frames for browser delivery."""
    by_tick = _index_by_tick(raw_snapshots)
    by_tick[int(final_snapshot["tick"])] = final_snapshot
    all_ticks = sorted(by_tick)
    target = target_replay_frame_count(final_tick)
    target = max(2, min(target, len(all_ticks))) if all_ticks else 0
    chosen_ticks = select_replay_ticks(all_ticks, final_tick, target)

    all_for_catalog = [by_tick[t] for t in all_ticks]
    catalog = build_agent_catalog(all_for_catalog)
    use_catalog = not detailed_agents and bool(catalog)

    grid_stride = max(1, len(chosen_ticks) // 8)
    shaped: list[dict[str, Any]] = []
    for i, t in enumerate(chosen_ticks):
        src = by_tick[t]
        include_grids = i == 0 or i == len(chosen_ticks) - 1 or i % grid_stride == 0
        shaped.append(
            slim_snapshot(
                src,
                include_resource_grids=include_grids,
                detailed_agents=detailed_agents,
                use_catalog=use_catalog,
            )
        )

    gaps = [chosen_ticks[i + 1] - chosen_ticks[i] for i in range(len(chosen_ticks) - 1)]
    ideal = target_replay_frame_count(final_tick)
    delivered = len(shaped)
    meta: dict[str, Any] = {
        "engine_snapshot_count": len(all_ticks),
        "delivered_frame_count": delivered,
        "completed_ticks": final_tick,
        "target_frame_count": ideal,
        "resolution_target_met": delivered >= min(ideal, len(all_ticks)),
        "first_observation_tick": chosen_ticks[0] if chosen_ticks else None,
        "last_observation_tick": chosen_ticks[-1] if chosen_ticks else None,
        "chosen_ticks": chosen_ticks,
        "tick_gap_min": min(gaps) if gaps else None,
        "tick_gap_median": sorted(gaps)[len(gaps) // 2] if gaps else None,
        "tick_gap_max": max(gaps) if gaps else None,
        "resource_grids_sparse": True,
        "downsampled": len(shaped) < len(all_ticks),
        "agent_catalog": use_catalog,
    }
    return shaped, catalog if use_catalog else {}, meta