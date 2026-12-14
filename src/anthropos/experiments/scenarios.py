"""Built-in experiment scenarios."""

from __future__ import annotations

from anthropos.models.config import ScenarioMeta, SimulationConfig


def _base() -> SimulationConfig:
    return SimulationConfig()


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
    overrides: SimulationConfig | None = None,
) -> SimulationConfig:
    if overrides is not None:
        cfg = overrides.model_copy(deep=True)
    elif scenario is not None:
        cfg = get_scenario(scenario)
        cfg.scenario = scenario
    else:
        cfg = _base()
    if seed is not None:
        cfg.run.seed = seed
    if ticks is not None:
        cfg.run.ticks = ticks
    return cfg