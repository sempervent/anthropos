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


def enforce_size_limit(payload: dict[str, Any], max_bytes: int) -> dict[str, Any]:
    encoded = json.dumps(payload).encode("utf-8")
    if len(encoded) <= max_bytes:
        return payload
    trimmed = dict(payload)
    trimmed["snapshots"] = trimmed.get("snapshots", [])[-5:]
    trimmed["events"] = trimmed.get("events", [])[-500:]
    trimmed["size_warning"] = {
        "original_bytes": len(encoded),
        "max_bytes": max_bytes,
        "trimmed": True,
    }
    return trimmed