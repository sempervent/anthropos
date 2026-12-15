"""Replay delivery quality contract."""

from __future__ import annotations

from anthropos.experiments.replay_delivery import (
    prepare_replay_snapshots,
    select_replay_ticks,
    target_replay_frame_count,
)


def _snap(tick: int) -> dict:
    return {
        "tick": tick,
        "agents": [
            {"id": 1, "x": 1, "y": 1, "alive": True, "energy": 10, "current_action": "rest"},
        ],
        "food": [[1]],
        "fuel": [[0]],
        "world_food": 1,
        "world_fuel": 0,
    }


def test_target_frame_count_for_120_ticks() -> None:
    assert target_replay_frame_count(120) == 60


def test_select_replay_preserves_endpoints() -> None:
    ticks = list(range(0, 121, 5))
    chosen = select_replay_ticks(ticks, final_tick=120, target=60)
    assert chosen[0] == 0
    assert chosen[-1] == 120


def test_prepare_replay_delivers_minimum_frames() -> None:
    raw = [_snap(tick) for tick in range(0, 601, 5)]
    final = _snap(601)
    shaped, _catalog, meta = prepare_replay_snapshots(
        raw,
        final,
        final_tick=601,
        detailed_agents=False,
    )
    assert len(shaped) >= 60
    assert shaped[0]["tick"] == 0
    assert shaped[-1]["tick"] == 601
    assert meta["downsampled"] is True