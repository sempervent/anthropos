"""API workload validation and computational budgets."""

from __future__ import annotations

from anthropos.models.config import APIConstraints, SimulationConfig
from anthropos.models.societas import ExportDetailLevel


class APIValidationError(ValueError):
    """Client configuration violates server API limits."""


def estimate_work_units(cfg: SimulationConfig) -> int:
    """Conservative scalar estimate of simulation + export cost."""
    cells = cfg.world.width * cfg.world.height
    ticks = cfg.run.ticks
    pop = max(cfg.agents.initial_population, cfg.agents.max_population // 4)
    interval = max(1, cfg.run.snapshot_interval)
    snapshot_count = ticks // interval + 1
    detail = cfg.run.export.detail_level
    if detail == ExportDetailLevel.FULL:
        detail_factor = 4
    elif detail == ExportDetailLevel.STANDARD:
        detail_factor = 2
    else:
        detail_factor = 1
    trace_agents = len(cfg.run.decision_trace_agents)
    trace_factor = 1 + trace_agents // 4
    units = (cells * ticks) + (pop * ticks * 2)
    units += snapshot_count * pop * detail_factor * trace_factor
    return int(units)


def validate_for_api(cfg: SimulationConfig, limits: APIConstraints) -> None:
    """Reject configs that exceed hard API limits (no silent clamping)."""
    if cfg.world.width > limits.max_width or cfg.world.height > limits.max_height:
        raise APIValidationError(
            f"world dimensions {cfg.world.width}x{cfg.world.height} exceed API maximum "
            f"{limits.max_width}x{limits.max_height}"
        )
    cells = cfg.world.width * cfg.world.height
    if cells > limits.max_world_cells:
        raise APIValidationError(
            f"world cell count {cells} exceeds API maximum {limits.max_world_cells}"
        )
    if cfg.agents.initial_population > limits.max_initial_population:
        raise APIValidationError(
            f"initial_population {cfg.agents.initial_population} exceeds "
            f"{limits.max_initial_population}"
        )
    if cfg.agents.max_population > limits.max_population:
        raise APIValidationError(
            f"max_population {cfg.agents.max_population} exceeds {limits.max_population}"
        )
    if cfg.run.ticks > limits.max_ticks:
        raise APIValidationError(f"ticks {cfg.run.ticks} exceeds {limits.max_ticks}")
    if cfg.run.snapshot_interval > limits.max_snapshot_interval:
        raise APIValidationError(
            f"snapshot_interval {cfg.run.snapshot_interval} exceeds "
            f"{limits.max_snapshot_interval}"
        )
    if len(cfg.run.decision_trace_agents) > limits.max_decision_trace_agents:
        raise APIValidationError(
            f"decision_trace_agents count {len(cfg.run.decision_trace_agents)} exceeds "
            f"{limits.max_decision_trace_agents}"
        )
    expected_snaps = cfg.run.ticks // max(1, cfg.run.snapshot_interval) + 1
    if expected_snaps > limits.max_snapshot_count:
        raise APIValidationError(
            f"estimated snapshot count {expected_snaps} exceeds {limits.max_snapshot_count}"
        )
    if cfg.run.event_retention > limits.max_event_retention:
        raise APIValidationError(
            f"event_retention {cfg.run.event_retention} exceeds {limits.max_event_retention}"
        )
    if cfg.run.export.max_response_bytes > limits.max_response_bytes:
        cfg.run.export.max_response_bytes = limits.max_response_bytes
    units = estimate_work_units(cfg)
    if units > limits.max_work_units:
        raise APIValidationError(
            f"estimated work units {units} exceed API budget {limits.max_work_units}"
        )