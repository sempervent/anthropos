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


def test_standard_replay_retains_reproductive_telemetry() -> None:
    snap = {
        "tick": 10,
        "agents": [
            {
                "id": 1,
                "x": 1,
                "y": 1,
                "alive": True,
                "energy": 10,
                "current_action": "rest",
                "reproductive_drive": 0.42,
                "intention": {"kind": "seek_partner", "target_agent_id": 2},
                "reproductive_eligibility": {"reproductive_age": True, "cooldown_ok": True},
                "developmental_stage": "adult",
            },
        ],
        "world_food": 1,
        "world_fuel": 0,
    }
    from anthropos.experiments.replay_delivery import slim_snapshot

    slim = slim_snapshot(
        snap,
        include_resource_grids=False,
        detailed_agents=False,
        use_catalog=True,
    )
    agent = slim["agents"][0]
    assert agent["reproductive_drive"] == 0.42
    assert agent["intention_kind"] == "seek_partner"
    assert "repro_ineligible" not in agent
    assert agent["developmental_stage"] == "adult"


def test_compact_replay_includes_agent_on_death_tick() -> None:
    from anthropos.experiments.replay_delivery import slim_snapshot

    snap = {
        "tick": 9,
        "agents": [
            {
                "id": 1,
                "x": 0,
                "y": 0,
                "alive": False,
                "death_tick": 9,
                "energy": 0,
                "current_action": "rest",
            },
        ],
        "world_food": 0,
        "world_fuel": 0,
    }
    slim = slim_snapshot(
        snap,
        include_resource_grids=False,
        detailed_agents=False,
        use_catalog=True,
    )
    assert len(slim["agents"]) == 1


def test_target_frame_count_scales_for_long_runs() -> None:
    assert target_replay_frame_count(2000) >= 100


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