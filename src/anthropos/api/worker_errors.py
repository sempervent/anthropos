"""Structured errors from the experiment worker subprocess."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum


class WorkerErrorCode(StrEnum):
    CONFIG_INVALID = "config_invalid"
    SIMULATION_FAILED = "simulation_failed"
    EXPORT_BUDGET = "export_budget"
    SERIALIZATION = "serialization"
    WORKER_CRASH = "worker_crash"


@dataclass(frozen=True)
class WorkerFailure:
    code: WorkerErrorCode
    message: str
    stderr_tail: str


def classify_worker_failure(returncode: int, stderr: str) -> WorkerFailure:
    tail = stderr.strip()[-4000:]
    for line in reversed(tail.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            data = json.loads(line)
            code_raw = str(data.get("code", ""))
            code = WorkerErrorCode(code_raw)
            return WorkerFailure(
                code=code,
                message=str(data.get("message", code_raw)),
                stderr_tail=tail[-800:],
            )
        except (json.JSONDecodeError, ValueError):
            continue
    if "ValidationError" in tail or "config_invalid" in tail:
        return WorkerFailure(
            WorkerErrorCode.CONFIG_INVALID,
            "invalid experiment configuration",
            tail[-800:],
        )
    if "export exceeds max_response_bytes" in tail or "exceeds size limit" in tail:
        return WorkerFailure(
            WorkerErrorCode.EXPORT_BUDGET,
            "experiment result exceeds configured replay response budget",
            tail[-800:],
        )
    return WorkerFailure(
        WorkerErrorCode.WORKER_CRASH,
        f"worker exited with status {returncode}",
        tail[-800:],
    )


def worker_error_json(code: WorkerErrorCode, message: str) -> str:
    return json.dumps({"code": code.value, "message": message}, separators=(",", ":"))