"""Isolated experiment subprocess entrypoint (stdin JSON config → stdout JSON result)."""

from __future__ import annotations

import json
import sys

from anthropos.experiments.runner import run_experiment
from anthropos.models.config import SimulationConfig


def main() -> int:
    raw = sys.stdin.read()
    cfg = SimulationConfig.model_validate_json(raw)
    payload = run_experiment(cfg)
    sys.stdout.write(json.dumps(payload, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())