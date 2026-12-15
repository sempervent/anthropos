"""Isolated experiment subprocess entrypoint (stdin JSON config → stdout JSON result)."""

from __future__ import annotations

import json
import sys
import traceback

from pydantic import ValidationError

from anthropos.api.worker_errors import WorkerErrorCode, worker_error_json
from anthropos.experiments.runner import run_experiment
from anthropos.models.config import SimulationConfig


def main() -> int:
    try:
        raw = sys.stdin.read()
        cfg = SimulationConfig.model_validate_json(raw)
        payload = run_experiment(cfg, enforce_response_budget=False)
        sys.stdout.write(json.dumps(payload, separators=(",", ":")))
        return 0
    except ValidationError as exc:
        sys.stderr.write(
            worker_error_json(WorkerErrorCode.CONFIG_INVALID, str(exc.errors())[:500]) + "\n"
        )
        return 2
    except ValueError as exc:
        sys.stderr.write(
            worker_error_json(WorkerErrorCode.EXPORT_BUDGET, str(exc)[:500]) + "\n"
        )
        return 3
    except Exception as exc:
        sys.stderr.write(
            worker_error_json(WorkerErrorCode.WORKER_CRASH, f"{type(exc).__name__}: {exc}"[:500])
            + "\n"
        )
        traceback.print_exc(file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())