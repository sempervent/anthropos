"""Partial simulation configuration accepted by the HTTP API."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from anthropos.models.decision import DecisionRuleset
from anthropos.models.societas import ExportDetailLevel


class ExportConfigOverride(BaseModel):
    model_config = ConfigDict(extra="forbid")

    detail_level: ExportDetailLevel | None = None
    include_events: bool | None = None
    include_snapshots: bool | None = None
    include_decision_traces: bool | None = None
    max_snapshots: int | None = Field(default=None, ge=1, le=10_000)
    max_response_bytes: int | None = Field(default=None, ge=50_000, le=50_000_000)
    separate_static_world: bool | None = None


class RunConfigOverride(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed: int | None = Field(default=None, ge=0)
    ticks: int | None = Field(default=None, ge=1, le=50_000)
    snapshot_interval: int | None = Field(default=None, ge=1, le=1000)
    metrics_interval: int | None = Field(default=None, ge=1, le=1000)
    event_retention: int | None = Field(default=None, ge=100, le=1_000_000)
    decision_trace_agents: list[int] | None = None
    export: ExportConfigOverride | None = None


class SimulationConfigOverride(BaseModel):
    """Only explicitly set fields are merged onto a scenario or base config."""

    model_config = ConfigDict(extra="forbid")

    decision_ruleset: DecisionRuleset | None = None
    run: RunConfigOverride | None = None