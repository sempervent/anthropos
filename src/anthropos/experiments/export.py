"""Experiment export shaping and size limits."""

from __future__ import annotations

import json
from typing import Any

from anthropos.experiments.life_history import (
    build_life_history_registry,
    disposition_map_from_sim,
    merge_catalog_identities,
)
from anthropos.experiments.natural_history import build_natural_history
from anthropos.experiments.replay_delivery import (
    prepare_replay_snapshots,
    refresh_replay_metadata,
    select_replay_ticks,
    target_replay_frame_count,
)
from anthropos.models.societas import ExportDetailLevel
from anthropos.simulation.engine import Simulation


def build_deterministic_payload(
    sim: Simulation,
    config_dump: dict[str, Any],
    schema_version: str,
    app_version: str,
    revision: str | None,
    export_events: bool,
    include_traces: bool,
) -> dict[str, Any]:
    exp = sim.config.run.export
    metrics = sim.metrics_collector_summary()
    payload: dict[str, Any] = {
        "schema_version": schema_version,
        "application_version": app_version,
        "source_revision": revision,
        "config": config_dump,
        "seed": sim.config.run.seed,
        "termination": sim.termination.value if sim.termination else "tick_limit",
        "final_tick": sim.tick,
        "metrics": metrics,
        "model_ruleset": sim.config.model_ruleset.value,
    }

    if exp.detail_level == ExportDetailLevel.SUMMARY:
        payload["final_state"] = {
            "tick": sim.tick,
            "population": len(sim._living()),
            "world_food": sim.world.total_food_available(),
        }
        if export_events and exp.include_events:
            evs = [e.model_dump(mode="json") for e in sim.events.all()]
            payload["events"] = evs
            payload["natural_history"] = build_natural_history(
                evs,
                snapshot_interval=sim.config.run.snapshot_interval,
                snapshot_ticks=[],
                metrics=metrics,
            )
        return payload

    detailed = exp.detail_level == ExportDetailLevel.FULL
    raw_snapshots = list(sim.snapshots)
    final_snapshot = sim.snapshot(detailed_agents=detailed)
    if not detailed:
        for s in raw_snapshots:
            s["agents"] = [
                {k: v for k, v in a.items() if k not in ("knowledge", "relationships")}
                for a in s["agents"]
            ]
        final_snapshot["agents"] = [
            {k: v for k, v in a.items() if k not in ("knowledge", "relationships")}
            for a in final_snapshot["agents"]
        ]

    if exp.separate_static_world:
        payload["world_static"] = sim.world_static()

    life_history = build_life_history_registry(sim)
    payload["life_history"] = life_history

    if exp.include_snapshots:
        snapshots, agent_catalog, replay_meta = prepare_replay_snapshots(
            raw_snapshots,
            final_snapshot,
            final_tick=sim.tick,
            detailed_agents=detailed,
        )
        payload["agent_catalog"] = merge_catalog_identities(
            agent_catalog or {},
            life_history,
            disposition_map_from_sim(sim),
        )
        if exp.max_snapshots and len(snapshots) > exp.max_snapshots:
            step = max(1, len(snapshots) // exp.max_snapshots)
            snapshots = snapshots[::step][: exp.max_snapshots]
            replay_meta["capped_by_max_snapshots"] = exp.max_snapshots
        payload["snapshots"] = snapshots
        payload["replay"] = replay_meta
        _trim_metrics_for_delivery(metrics, [int(s["tick"]) for s in snapshots])
    else:
        payload["snapshots"] = []

    payload["final_state"] = final_snapshot
    if exp.separate_static_world:
        payload["final_state"].pop("terrain", None)

    if export_events and exp.include_events:
        evs = [e.model_dump(mode="json") for e in sim.events.all()]
        if (
            exp.detail_level == ExportDetailLevel.STANDARD
            and sim.tick >= 1000
            and len(evs) > 2500
        ):
            evs = evs[-2500:]
        payload["events"] = evs
        snap_ticks = [int(s["tick"]) for s in payload.get("snapshots", [])]
        if exp.detail_level == ExportDetailLevel.STANDARD and sim.tick >= 1000:
            payload["natural_history"] = []
        else:
            payload["natural_history"] = build_natural_history(
                evs,
                snapshot_interval=sim.config.run.snapshot_interval,
                snapshot_ticks=snap_ticks,
                metrics=metrics,
            )
    else:
        payload["events"] = []

    if include_traces:
        payload["decision_traces"] = [
            {
                "tick": t.tick,
                "agent_id": t.agent_id,
                "position": t.position,
                "observations": t.observations,
                "candidates": t.candidates,
                "selected": t.selected,
                "outcome": t.outcome,
            }
            for t in sim.behavior.traces
        ]
    return payload


def _payload_bytes(payload: dict[str, Any]) -> int:
    return len(json.dumps(payload, separators=(",", ":")).encode("utf-8"))


def strip_resource_grids(snaps: list[dict[str, Any]]) -> bool:
    """Remove per-frame food/fuel grids; returns True if anything was removed."""
    stripped = False
    for snap in snaps:
        had_food = snap.pop("food", None) is not None
        had_fuel = snap.pop("fuel", None) is not None
        stripped = stripped or had_food or had_fuel
    return stripped


def _trim_metrics_for_delivery(metrics: dict[str, Any], snap_ticks: list[int]) -> bool:
    points = metrics.get("points")
    if not isinstance(points, list) or not snap_ticks:
        return False
    allowed = {int(t) for t in snap_ticks}
    if len(points) <= len(snap_ticks) * 2:
        return False
    metrics["points"] = [p for p in points if int(p.get("tick", -1)) in allowed]
    return True


def _replay_quality_floor(completed_ticks: int, snap_count: int) -> int:
    ideal = target_replay_frame_count(completed_ticks)
    if completed_ticks >= 1500:
        return max(2, min(snap_count, ideal, 100))
    return max(2, min(snap_count, ideal))


def _rebuild_natural_history(trimmed: dict[str, Any], snapshot_interval: int) -> None:
    events = trimmed.get("events", [])
    if not events:
        trimmed.pop("natural_history", None)
        return
    snap_ticks = [int(s["tick"]) for s in trimmed.get("snapshots", [])]
    metrics = trimmed.get("metrics") or {}
    trimmed["natural_history"] = build_natural_history(
        events,
        snapshot_interval=snapshot_interval,
        snapshot_ticks=snap_ticks,
        metrics=metrics if isinstance(metrics, dict) else None,
    )


def enforce_size_limit(
    payload: dict[str, Any],
    max_bytes: int,
    *,
    snapshot_interval: int = 5,
) -> dict[str, Any]:
    """Trim export payload until encoded size fits; recompute dependent fields."""
    current = dict(payload)
    if _payload_bytes(current) <= max_bytes:
        return current

    meta: dict[str, Any] = {"max_bytes": max_bytes, "trimmed": True, "steps": []}

    def note(step: str) -> None:
        meta["steps"].append(step)

    if current.get("decision_traces"):
        current["decision_traces"] = []
        note("removed_decision_traces")

    shrink_target = 0

    def _thin_snapshots(snaps: list[dict[str, Any]], target: int) -> list[dict[str, Any]]:
        if target <= 0 or len(snaps) <= target:
            return snaps
        ticks = [int(s["tick"]) for s in snaps]
        final = ticks[-1]
        chosen = select_replay_ticks(ticks, final, target)
        by_tick = {int(s["tick"]): s for s in snaps}
        return [by_tick[t] for t in chosen if t in by_tick]

    for _ in range(32):
        if _payload_bytes(current) <= max_bytes:
            current["export_size"] = meta
            refresh_replay_metadata(current)
            return current
        snaps = current.get("snapshots", [])
        snap_ticks = [int(s["tick"]) for s in snaps]
        completed = int(current.get("final_tick") or 0)
        quality_floor = _replay_quality_floor(completed, len(snaps))
        if shrink_target == 0:
            shrink_target = quality_floor
        metrics = current.get("metrics")
        if isinstance(metrics, dict) and _trim_metrics_for_delivery(metrics, snap_ticks):
            note("trimmed_metrics_points")
            continue
        if current.get("natural_history"):
            current.pop("natural_history", None)
            note("dropped_natural_history")
            continue
        evs = current.get("events", [])
        if len(evs) > 2000:
            current["events"] = evs[-2000:]
            note("trimmed_events_tail")
            continue
        if len(snaps) > shrink_target:
            current["snapshots"] = _thin_snapshots(snaps, shrink_target)
            note("downsampled_snapshots")
            refresh_replay_metadata(current)
            _rebuild_natural_history(current, snapshot_interval)
            continue
        if shrink_target > quality_floor and len(snaps) == shrink_target:
            shrink_target = max(quality_floor, (shrink_target * 3) // 4)
            if shrink_target < len(snaps):
                current["snapshots"] = _thin_snapshots(snaps, shrink_target)
                note("downsampled_snapshots_aggressive")
                refresh_replay_metadata(current)
                _rebuild_natural_history(current, snapshot_interval)
                continue
        if len(evs) > 500:
            current["events"] = evs[-500:]
            note("trimmed_events_tail")
            _rebuild_natural_history(current, snapshot_interval)
            continue
        if len(evs) > 200:
            current["events"] = evs[-200:]
            note("trimmed_events_tail")
            _rebuild_natural_history(current, snapshot_interval)
            continue
        if len(evs) > 80:
            current["events"] = evs[-80:]
            note("trimmed_events_minimal")
            _rebuild_natural_history(current, snapshot_interval)
            continue
        if strip_resource_grids(snaps):
            note("stripped_resource_grids")
            refresh_replay_metadata(current)
            _rebuild_natural_history(current, snapshot_interval)
            continue
        if evs:
            current["events"] = evs[-50:]
            note("minimal_events")
            _rebuild_natural_history(current, snapshot_interval)
            continue
        break

    if _payload_bytes(current) > max_bytes:
        msg = f"export exceeds max_response_bytes ({max_bytes}) after trimming"
        raise ValueError(msg)

    current["export_size"] = meta
    refresh_replay_metadata(current)
    return current


def envelope_bytes(envelope: dict[str, Any]) -> int:
    return len(json.dumps(envelope, separators=(",", ":")).encode("utf-8"))


def enforce_http_experiment_envelope(
    envelope: dict[str, Any],
    max_bytes: int,
    *,
    snapshot_interval: int,
) -> dict[str, Any]:
    """Enforce byte budget on the complete HTTP experiment response envelope."""
    det = envelope.get("deterministic", {})
    trimmed = enforce_size_limit(
        dict(det),
        max_bytes,
        snapshot_interval=snapshot_interval,
    )
    out = {**envelope, "deterministic": trimmed}
    if envelope_bytes(out) > max_bytes:
        msg = f"HTTP experiment response exceeds max_response_bytes ({max_bytes})"
        raise ValueError(msg)
    return out


def enforce_result_size_limit(
    result: dict[str, Any],
    max_bytes: int,
    snapshot_interval: int,
) -> dict[str, Any]:
    det = enforce_size_limit(
        result["deterministic"],
        max_bytes,
        snapshot_interval=snapshot_interval,
    )
    return enforce_http_experiment_envelope(
        {**result, "deterministic": det},
        max_bytes,
        snapshot_interval=snapshot_interval,
    )