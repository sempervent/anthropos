"""Scenario configuration resolution."""

from anthropos.experiments.scenarios import get_scenario, resolve_config
from anthropos.models.api_override import RunConfigOverride, SimulationConfigOverride
from anthropos.models.decision import DecisionRuleset


def test_scenario_preset_not_replaced_by_partial_override() -> None:
    base = get_scenario("multigenerational_reference")
    patch = SimulationConfigOverride(
        decision_ruleset=DecisionRuleset.NORMALIZED,
        run=RunConfigOverride(ticks=500, seed=7),
    )
    resolved = resolve_config("multigenerational_reference", None, 500, patch)
    assert resolved.demography.development.juveniles_gather is True
    assert resolved.decision_ruleset == DecisionRuleset.NORMALIZED
    assert resolved.world.width == base.world.width