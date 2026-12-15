"""Export size enforcement and natural history integrity."""

from __future__ import annotations

from anthropos.experiments.export import enforce_size_limit


def test_enforce_size_iterates_until_under_limit() -> None:
    payload = {
        "schema_version": "2.0.0",
        "metrics": {"final": {"population": 1}},
        "snapshots": [
            {"tick": i, "agents": [{"id": j, "food": 1} for j in range(80)]}
            for i in range(200)
        ],
        "events": [
            {"tick": i, "seq": i, "type": "birth", "agent_ids": [1], "data": {}}
            for i in range(2000)
        ],
        "decision_traces": [{"tick": 0, "agent_id": 1}],
    }
    trimmed = enforce_size_limit(payload, max_bytes=80_000, snapshot_interval=5)
    import json

    assert len(json.dumps(trimmed).encode()) <= 80_000
    assert trimmed.get("events")
    if trimmed.get("natural_history") and trimmed.get("snapshots"):
        ticks = [s["tick"] for s in trimmed["snapshots"]]
        for row in trimmed["natural_history"]:
            if row.get("observation_tick") is not None:
                assert row["observation_tick"] in ticks