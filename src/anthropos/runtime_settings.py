"""Process-wide runtime limits (environment-configurable)."""

from __future__ import annotations

import os

DEFAULT_MAX_RESPONSE_BYTES = 10_000_000


def configured_max_response_bytes() -> int:
    raw = os.environ.get("ANTHROPOS_MAX_RESPONSE_BYTES", "").strip()
    if not raw:
        return DEFAULT_MAX_RESPONSE_BYTES
    value = int(raw)
    if value < 50_000 or value > 50_000_000:
        msg = "ANTHROPOS_MAX_RESPONSE_BYTES must be between 50_000 and 50_000_000"
        raise ValueError(msg)
    return value