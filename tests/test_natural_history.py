"""Natural history attribution."""

from anthropos.experiments.natural_history import build_natural_history, snapshot_frame_for_tick


def test_first_birth_tag_preserved_with_generation_tag() -> None:
    events = [
        {
            "tick": 10,
            "seq": 1,
            "type": "birth",
            "agent_ids": [2],
            "data": {"generation": 1},
        },
    ]
    hist = build_natural_history(events, snapshot_ticks=[0, 5, 10, 15])
    assert hist[0]["tags"] == ["first_birth", "first_descendant_generation", "generation_1"]


def test_snapshot_seek_uses_actual_ticks() -> None:
    frame, obs = snapshot_frame_for_tick([0, 7, 14, 21], 16)
    assert frame == 2
    assert obs == 14