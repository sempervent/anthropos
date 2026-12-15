"""Bounded experiment execution in an isolated subprocess."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any

from anthropos.api.worker_errors import WorkerFailure, classify_worker_failure
from anthropos.models.config import SimulationConfig


class ExperimentExecutionError(RuntimeError):
    def __init__(self, message: str, *, failure: WorkerFailure | None = None) -> None:
        super().__init__(message)
        self.failure = failure


class ExperimentTimeoutError(ExperimentExecutionError):
    pass


def run_experiment_isolated(
    cfg: SimulationConfig,
    *,
    timeout_seconds: float,
    include_events: bool,
    include_snapshots: bool,
) -> dict[str, Any]:
    """Run experiment in a child process; kill on deadline expiry."""
    cfg = cfg.model_copy(deep=True)
    if not include_snapshots:
        cfg.run.export.include_snapshots = False
    if not include_events:
        cfg.run.export.include_events = False

    env = os.environ.copy()
    proc = subprocess.Popen(
        [sys.executable, "-m", "anthropos.api.experiment_worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    try:
        stdout, stderr = proc.communicate(
            input=cfg.model_dump_json().encode("utf-8"),
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        proc.communicate()
        raise ExperimentTimeoutError("experiment execution deadline exceeded") from exc

    if proc.returncode != 0:
        failure = classify_worker_failure(
            proc.returncode,
            stderr.decode("utf-8", errors="replace"),
        )
        raise ExperimentExecutionError(failure.message, failure=failure)

    try:
        data: dict[str, Any] = json.loads(stdout.decode("utf-8"))
        return data
    except json.JSONDecodeError as exc:
        raise ExperimentExecutionError("invalid worker output") from exc