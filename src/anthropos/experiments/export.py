"""Experiment export shaping and size limits."""

from __future__ import annotations

import json
from typing import Any

from anthropos.experiments.natural_history import build_natural_history
from anthropos.experiments.replay_delivery import (
    prepare_replay_snapshots,
    refresh_replay_metadata,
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

    if exp.include_snapshots:
        snapshots, agent_catalog, replay_meta = prepare_replay_snapshots(
            raw_snapshots,
            final_snapshot,
            final_tick=sim.tick,
            detailed_agents=detailed,
        )
        if agent_catalog:
            payload["agent_catalog"] = agent_catalog
        if exp.max_snapshots and len(snapshots) > exp.max_snapshots:
            step = max(1, len(snapshots) // exp.max_snapshots)
            snapshots = snapshots[::step][: exp.max_snapshots]
            replay_meta["capped_by_max_snapshots"] = exp.max_snapshots
        payload["snapshots"] = snapshots
        payload["replay"] = replay_meta
    else:
        payload["snapshots"] = []

    payload["final_state"] = final_snapshot
    if exp.separate_static_world:
        payload["final_state"].pop("terrain", None)

    if export_events and exp.include_events:
        evs = [e.model_dump(mode="json") for e in sim.events.all()]
        payload["events"] = evs
        snap_ticks = [int(s["tick"]) for s in payload.get("snapshots", [])]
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

    for _ in range(20):
        if _payload_bytes(current) <= max_bytes:
            current["export_size"] = meta
            return current
        snaps = current.get("snapshots", [])
        completed = int(current.get("final_tick") or 0)
        floor = max(2, min(len(snaps), target_replay_frame_count(completed)))
        if len(snaps) > floor:
            step = max(2, len(snaps) // floor)
            thinned = snaps[::step]
            if thinned[0] != snaps[0]:
                thinned = [snaps[0], *thinned]
            if thinned[-1] != snaps[-1]:
                thinned = [*thinned, snaps[-1]]
            current["snapshots"] = thinned[: max(floor, len(thinned))]
            note("downsampled_snapshots")
            _rebuild_natural_history(current, snapshot_interval)
            continue
        evs = current.get("events", [])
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