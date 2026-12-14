"""Decision / utility ruleset identifiers (independent of demographic presets)."""

from __future__ import annotations

from enum import StrEnum


class DecisionRuleset(StrEnum):
    """Selectable action-scoring semantics."""

    SOCIETAS_LEGACY = "societas_legacy"
    """Phase II raw resource-weighted utilities (includes legacy move scaling)."""

    VITA_EXPERIMENTAL = "vita_experimental"
    """VITA drive, opportunity bonus, optional legacy competitor cap."""

    NORMALIZED = "normalized"
    """Comparable bounded utilities from expected need improvements minus costs."""