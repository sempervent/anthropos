"""Matched-seed experiment comparison statistics."""

from __future__ import annotations

import math
import statistics
from typing import Any


def paired_differences(a_values: list[float], b_values: list[float]) -> dict[str, Any]:
    if len(a_values) != len(b_values) or not a_values:
        return {"pairs": 0}
    diffs = [b - a for a, b in zip(a_values, b_values, strict=True)]
    n = len(diffs)
    mean = statistics.mean(diffs)
    stdev = statistics.pstdev(diffs) if n > 1 else 0.0
    se = stdev / math.sqrt(n) if n else 0.0
    return {
        "pairs": n,
        "mean_difference": mean,
        "median_difference": statistics.median(diffs),
        "stdev_difference": stdev,
        "approx_95ci_halfwidth": 1.96 * se if n > 1 else None,
        "differences": diffs,
    }


def summarize_runs(runs: list[dict[str, Any]], key: str) -> dict[str, Any]:
    values = [float(r[key]) for r in runs]
    return {
        "n": len(values),
        "mean": statistics.mean(values) if values else None,
        "median": statistics.median(values) if values else None,
        "stdev": statistics.pstdev(values) if len(values) > 1 else 0.0,
        "q10": sorted(values)[int(0.1 * (len(values) - 1))] if values else None,
        "q90": sorted(values)[int(0.9 * (len(values) - 1))] if values else None,
        "values": values,
    }