"""Scenario configuration resolution."""

from anthropos.experiments.scenarios import get_scenario, resolve_config
from anthropos.models.config import SimulationConfig
from anthropos.models.decision import DecisionRuleset
from anthropos.models.vita import DemographyPreset


def test_scenario_preset_not_replaced_by_partial_override() -> None:
    base = get_scenario("multigenerational_reference")
    patch = SimulationConfig(
        decision_ruleset=DecisionRuleset.NORMALIZED,
        run=base.run.model_copy(update={"ticks": 500, "seed": 7}),
    )
    resolved = resolve_config("multigenerational_reference", None, 500, patch)
    assert resolved.demography.preset == DemographyPreset.MULTIGENERATIONAL_REFERENCE
    assert resolved.decision_ruleset == DecisionRuleset.NORMALIZED
    assert resolved.world.width == base.world.width