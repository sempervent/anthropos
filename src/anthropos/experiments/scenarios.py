"""Built-in experiment scenarios."""

from __future__ import annotations

from typing import Any

from anthropos.models.api_override import SimulationConfigOverride
from anthropos.models.config import ScenarioMeta, SimulationConfig
from anthropos.models.decision import DecisionRuleset
from anthropos.models.societas import ModelRuleset
from anthropos.models.vita import (
    DemographyPreset,
    agent_overrides_for_preset,
    apply_demography_preset,
)


def _base() -> SimulationConfig:
    return SimulationConfig()


def _vita_preset(preset: DemographyPreset) -> SimulationConfig:
    cfg = SimulationConfig(
        model_ruleset=ModelRuleset.PHASE2_VITA,
        decision_ruleset=DecisionRuleset.VITA_EXPERIMENTAL,
    )
    cfg.demography = apply_demography_preset(cfg.demography, preset)
    overrides = agent_overrides_for_preset(preset)
    if overrides:
        cfg.agents = cfg.agents.model_copy(update=overrides)
    world_update: dict[str, float | int] = {
        "resource_abundance": 1.35,
        "fragmentation": 0.1,
    }
    if preset == DemographyPreset.MULTIGENERATIONAL_REFERENCE:
        world_update.update(
            {
                "width": 28,
                "height": 22,
                "resource_abundance": 1.5,
                "fragmentation": 0.05,
            }
        )
        cfg.demography.partner_seeking.move_priority_boost = 1.15
        cfg.demography.partner_seeking.max_pursuit_ticks = 28
    cfg.world = cfg.world.model_copy(update=world_update)
    return cfg


SCENARIOS: dict[str, tuple[ScenarioMeta, SimulationConfig]] = {
    "baseline": (
        ScenarioMeta(
            id="baseline",
            name="Baseline",
            description="Balanced resource availability and default dispositions.",
        ),
        _base(),
    ),
    "scarcity": (
        ScenarioMeta(
            id="scarcity",
            name="Scarcity",
            description="Reduced resource abundance and slower regeneration.",
        ),
        SimulationConfig(
            world=_base().world.model_copy(
                update={"resource_abundance": 0.55, "resource_regen_multiplier": 0.5}
            )
        ),
    ),
    "abundance": (
        ScenarioMeta(
            id="abundance",
            name="Abundance",
            description="Increased resource availability and regeneration.",
        ),
        SimulationConfig(
            world=_base().world.model_copy(
                update={"resource_abundance": 1.6, "resource_regen_multiplier": 1.8}
            )
        ),
    ),
    "fragmentation": (
        ScenarioMeta(
            id="fragmentation",
            name="Fragmentation",
            description="Greater geographical separation via water barriers.",
        ),
        SimulationConfig(world=_base().world.model_copy(update={"fragmentation": 0.65})),
    ),
    "cooperative": (
        ScenarioMeta(
            id="cooperative",
            name="Cooperative dispositions",
            description="Higher initial cooperation distribution.",
        ),
        SimulationConfig(
            agents=_base().agents.model_copy(
                update={"initial_cooperation_mean": 0.72, "initial_cooperation_spread": 0.08}
            )
        ),
    ),
    "null": (
        ScenarioMeta(
            id="null",
            name="Null comparison",
            description="Voluntary sharing and exchange disabled.",
        ),
        SimulationConfig(
            interactions=_base().interactions.model_copy(
                update={"sharing_enabled": False, "exchange_enabled": False}
            )
        ),
    ),
    "multigenerational_reference": (
        ScenarioMeta(
            id="multigenerational_reference",
            name="Multigenerational reference",
            description="VITA preset tuned for observable intergenerational dynamics.",
        ),
        _vita_preset(DemographyPreset.MULTIGENERATIONAL_REFERENCE),
    ),
    "interactive_demonstration": (
        ScenarioMeta(
            id="interactive_demonstration",
            name="Interactive demonstration",
            description=(
                "Normalized ruleset, moderate resources, and compact world sized for "
                "responsive observatory replay in the browser."
            ),
        ),
        SimulationConfig(
            decision_ruleset=DecisionRuleset.NORMALIZED,
            model_ruleset=ModelRuleset.PHASE2,
            world=_base().world.model_copy(
                update={
                    "width": 40,
                    "height": 30,
                    "resource_abundance": 1.45,
                    "fragmentation": 0.12,
                }
            ),
            agents=_base().agents.model_copy(update={"initial_population": 48}),
            demography=apply_demography_preset(
                _base().demography, DemographyPreset.MULTIGENERATIONAL_REFERENCE
            ),
            run=_base().run.model_copy(
                update={"ticks": 120, "snapshot_interval": 2, "stop_on_extinction": True}
            ),
        ),
    ),
}


def list_scenarios() -> list[ScenarioMeta]:
    return [meta for meta, _ in SCENARIOS.values()]


def get_scenario(scenario_id: str) -> SimulationConfig:
    if scenario_id not in SCENARIOS:
        msg = f"Unknown scenario: {scenario_id}"
        raise KeyError(msg)
    _, cfg = SCENARIOS[scenario_id]
    return cfg.model_copy(deep=True)


def resolve_config(
    scenario: str | None,
    seed: int | None,
    ticks: int | None,
    overrides: SimulationConfigOverride | SimulationConfig | None = None,
) -> SimulationConfig:
    if scenario is not None:
        cfg = get_scenario(scenario)
        cfg.scenario = scenario
        if overrides is not None:
            if isinstance(overrides, SimulationConfig):
                patch = overrides.model_dump()
                cfg = SimulationConfig.model_validate(_deep_merge(cfg.model_dump(), patch))
            else:
                patch = overrides.model_dump(exclude_unset=True, exclude_none=True)
                if patch:
                    cfg = SimulationConfig.model_validate(_deep_merge(cfg.model_dump(), patch))
    elif overrides is not None:
        if isinstance(overrides, SimulationConfig):
            cfg = overrides.model_copy(deep=True)
        else:
            patch = overrides.model_dump(exclude_unset=True, exclude_none=True)
            cfg = SimulationConfig.model_validate(_deep_merge(_base().model_dump(), patch))
    else:
        cfg = _base()
    if seed is not None:
        cfg.run.seed = seed
    if ticks is not None:
        cfg.run.ticks = ticks
    return cfg


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = dict(base)
    for key, value in patch.items():
        child = out.get(key)
        if isinstance(child, dict) and isinstance(value, dict):
            out[key] = _deep_merge(child, value)
        else:
            out[key] = value
    return out