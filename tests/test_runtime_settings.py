"""Runtime-configurable API limits."""

from __future__ import annotations

import pytest

from anthropos.runtime_settings import DEFAULT_MAX_RESPONSE_BYTES, configured_max_response_bytes


def test_default_response_budget() -> None:
    assert DEFAULT_MAX_RESPONSE_BYTES == 10_000_000


def test_configured_max_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPOS_MAX_RESPONSE_BYTES", "8000000")
    assert configured_max_response_bytes() == 8_000_000


def test_invalid_env_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPOS_MAX_RESPONSE_BYTES", "1000")
    with pytest.raises(ValueError):
        configured_max_response_bytes()