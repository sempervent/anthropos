"""Validated simulation and experiment configuration."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

from anthropos import SIMULATION_SCHEMA_VERSION
from anthropos.models.decision import DecisionRuleset
from anthropos.models.societas import (
    CommunityConfig,
    CooperationConfig,
    ExportConfig,
    KnowledgeConfig,
    LearningConfig,
    MechanismSwitches,
    ModelRuleset,
    SocialConfig,
    mechanisms_for_ruleset,
)
from anthropos.models.vita import VitaDemographyConfig, apply_demography_preset


class TerrainType(StrEnum):
    GRASSLAND = "grassland"
    FOREST = "forest"
    ROCKY = "rocky"
    WATER = "water"


class TerrainParams(BaseModel):
    """Per-terrain resource baselines (0–100 scale before world modifiers)."""

    food_capacity: int = Field(ge=0, le=1000)
    food_regen: int = Field(ge=0, le=100)
    fuel_capacity: int = Field(ge=0, le=1000)
    fuel_regen: int = Field(ge=0, le=100)
    passable: bool = True
    movement_cost: int = Field(ge=1, le=10, default=1)


DEFAULT_TERRAIN: dict[TerrainType, TerrainParams] = {
    TerrainType.GRASSLAND: TerrainParams(
        food_capacity=40, food_regen=3, fuel_capacity=5, fuel_regen=0, movement_cost=1
    ),
    TerrainType.FOREST: TerrainParams(
        food_capacity=25, food_regen=2, fuel_capacity=50, fuel_regen=2, movement_cost=2
    ),
    TerrainType.ROCKY: TerrainParams(
        food_capacity=8, food_regen=1, fuel_capacity=30, fuel_regen=1, movement_cost=3
    ),
    TerrainType.WATER: TerrainParams(
        food_capacity=0,
        food_regen=0,
        fuel_capacity=0,
        fuel_regen=0,
        passable=False,
        movement_cost=10,
    ),
}


class WorldConfig(BaseModel):
    width: int = Field(default=64, ge=8, le=256)
    height: int = Field(default=48, ge=8, le=256)
    toroidal: bool = False
    resource_abundance: float = Field(default=1.15, ge=0.1, le=3.0)
    resource_regen_multiplier: float = Field(default=1.0, ge=0.0, le=3.0)
    environmental_exposure: float = Field(
        default=0.08,
        ge=0.0,
        le=1.0,
        description="Fraction of ticks where fuel is required for survival.",
    )
    fragmentation: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Increases water barrier prevalence at initialization.",
    )


class AgentConfig(BaseModel):
    initial_population: int = Field(default=100, ge=1, le=500)
    max_population: int = Field(default=500, ge=10, le=5000)
    perception_radius: int = Field(default=5, ge=1, le=20)
    memory_capacity: int = Field(default=12, ge=4, le=64)
    memory_decay_ticks: int = Field(default=50, ge=10, le=500)
    max_energy: int = Field(default=100, ge=10, le=500)
    max_inventory: int = Field(default=50, ge=5, le=500)
    age_max: int = Field(default=600, ge=50, le=2000)
    reproduction_min_age: int = Field(default=20, ge=5, le=500)
    reproduction_cooldown: int = Field(default=25, ge=5, le=500)
    reproduction_energy_threshold: int = Field(default=55, ge=10, le=500)
    reproduction_food_cost: int = Field(default=4, ge=0, le=100)
    reproduction_fuel_cost: int = Field(default=2, ge=0, le=100)
    reproduction_energy_cost: int = Field(default=15, ge=0, le=100)
    gather_amount: int = Field(default=6, ge=1, le=50)
    metabolism_food_per_tick: int = Field(default=1, ge=0, le=20)
    metabolism_fuel_per_tick: int = Field(default=1, ge=0, le=10)
    rest_recovery: int = Field(default=8, ge=0, le=50)
    movement_energy_cost: int = Field(default=1, ge=0, le=20)
    starvation_damage: int = Field(default=1, ge=0, le=50)
    cold_damage: int = Field(default=2, ge=0, le=50)
    actions_per_tick: int = Field(default=1, ge=1, le=5)
    interactions_per_tick: int = Field(default=1, ge=1, le=5)
    disposition_mutation_rate: float = Field(default=0.08, ge=0.0, le=0.5)
    initial_cooperation_mean: float = Field(default=0.35, ge=0.0, le=1.0)
    initial_cooperation_spread: float = Field(default=0.15, ge=0.0, le=0.5)

    @model_validator(mode="after")
    def population_cap(self) -> AgentConfig:
        if self.initial_population > self.max_population:
            msg = "initial_population cannot exceed max_population"
            raise ValueError(msg)
        return self


class InteractionConfig(BaseModel):
    sharing_enabled: bool = True
    exchange_enabled: bool = True
    share_radius: int = Field(default=2, ge=1, le=10)
    exchange_radius: int = Field(default=2, ge=1, le=10)
    max_share_amount: int = Field(default=3, ge=1, le=50)
    default_exchange_food: int = Field(default=3, ge=1, le=50)
    default_exchange_fuel: int = Field(default=3, ge=1, le=50)
    reciprocity_initial: float = Field(default=0.5, ge=0.0, le=1.0)
    reciprocity_gain: float = Field(default=0.1, ge=0.0, le=0.5)
    reciprocity_decay: float = Field(default=0.02, ge=0.0, le=0.5)


class RunConfig(BaseModel):
    seed: int = Field(default=42, ge=0)
    ticks: int = Field(default=500, ge=1, le=50_000)
    snapshot_interval: int = Field(default=5, ge=1, le=1000)
    metrics_interval: int = Field(default=1, ge=1, le=1000)
    event_retention: int = Field(default=10_000, ge=100, le=1_000_000)
    decision_trace_agents: list[int] = Field(default_factory=list)
    stop_on_extinction: bool = True
    export: ExportConfig = Field(default_factory=ExportConfig)


class APIConstraints(BaseModel):
    max_width: int = 128
    max_height: int = 128
    max_initial_population: int = 300
    max_population: int = 1000
    max_ticks: int = 5_000
    max_snapshot_interval: int = 50
    max_concurrent_runs: int = 2


class SimulationConfig(BaseModel):
    """Full simulation configuration."""

    schema_version: str = Field(default=SIMULATION_SCHEMA_VERSION)
    model_ruleset: ModelRuleset = Field(default=ModelRuleset.PHASE2)
    decision_ruleset: DecisionRuleset = Field(default=DecisionRuleset.SOCIETAS_LEGACY)
    demography: VitaDemographyConfig = Field(default_factory=VitaDemographyConfig)
    mechanisms: MechanismSwitches = Field(default_factory=MechanismSwitches)
    world: WorldConfig = Field(default_factory=WorldConfig)
    agents: AgentConfig = Field(default_factory=AgentConfig)
    interactions: InteractionConfig = Field(default_factory=InteractionConfig)
    social: SocialConfig = Field(default_factory=SocialConfig)
    learning: LearningConfig = Field(default_factory=LearningConfig)
    knowledge: KnowledgeConfig = Field(default_factory=KnowledgeConfig)
    cooperation: CooperationConfig = Field(default_factory=CooperationConfig)
    communities: CommunityConfig = Field(default_factory=CommunityConfig)
    run: RunConfig = Field(default_factory=RunConfig)
    scenario: str | None = None

    @model_validator(mode="after")
    def apply_ruleset_switches(self) -> SimulationConfig:
        if self.model_ruleset == ModelRuleset.PHASE1_LEGACY:
            self.mechanisms = mechanisms_for_ruleset(ModelRuleset.PHASE1_LEGACY)
        if self.model_ruleset == ModelRuleset.PHASE2_VITA:
            if self.demography.preset is not None:
                self.demography = apply_demography_preset(self.demography, self.demography.preset)
        return self

    def clamp_for_api(self, limits: APIConstraints | None = None) -> SimulationConfig:
        lim = limits or APIConstraints()
        data = self.model_dump()
        data["world"]["width"] = min(self.world.width, lim.max_width)
        data["world"]["height"] = min(self.world.height, lim.max_height)
        data["agents"]["initial_population"] = min(
            self.agents.initial_population, lim.max_initial_population
        )
        data["agents"]["max_population"] = min(self.agents.max_population, lim.max_population)
        data["run"]["ticks"] = min(self.run.ticks, lim.max_ticks)
        data["run"]["snapshot_interval"] = min(
            self.run.snapshot_interval, lim.max_snapshot_interval
        )
        return SimulationConfig.model_validate(data)


class ExperimentRunRequest(BaseModel):
    config: SimulationConfig | None = None
    scenario: str | None = None
    seed: int | None = None
    ticks: int | None = None
    include_events: bool = True
    include_snapshots: bool = True


class ScenarioMeta(BaseModel):
    id: str
    name: str
    description: str


class TerminationReason(StrEnum):
    TICK_LIMIT = "tick_limit"
    EXTINCTION = "extinction"
    POPULATION_CAP = "population_cap"
    ERROR = "error"