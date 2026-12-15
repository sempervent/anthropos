"""Experiment export shaping and size limits."""

from __future__ import annotations

import json
from typing import Any

from anthropos.experiments.natural_history import build_natural_history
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

    snapshots = sim.snapshots
    if exp.separate_static_world:
        payload["world_static"] = sim.world_static()
        detailed = exp.detail_level == ExportDetailLevel.FULL
        snapshots = [
            {**s, "agents": [a for a in s["agents"]]} for s in snapshots
        ]
        for s in snapshots:
            if not detailed:
                s["agents"] = [
                    {k: v for k, v in a.items() if k not in ("knowledge", "relationships")}
                    for a in s["agents"]
                ]

    if exp.include_snapshots:
        if exp.max_snapshots and len(snapshots) > exp.max_snapshots:
            step = max(1, len(snapshots) // exp.max_snapshots)
            snapshots = snapshots[::step][: exp.max_snapshots]
        payload["snapshots"] = snapshots
    else:
        payload["snapshots"] = []

    detailed = exp.detail_level == ExportDetailLevel.FULL
    payload["final_state"] = sim.snapshot(detailed_agents=detailed)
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
        if len(snaps) > 3:
            current["snapshots"] = snaps[::2]
            note("downsampled_snapshots")
            _rebuild_natural_history(current, snapshot_interval)
            continue
        evs = current.get("events", [])
        if len(evs) > 200:
            current["events"] = evs[-200:]
            note("trimmed_events_tail")
            _rebuild_natural_history(current, snapshot_interval)
            continue
        if len(snaps) > 1:
            current["snapshots"] = snaps[-1:]
            note("minimal_snapshots")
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
    return current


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
    out = {**result, "deterministic": det}
    if _payload_bytes(out) > max_bytes:
        raise ValueError("full experiment response exceeds size limit")
    return out