"""Phase II (SOCIETAS) configuration blocks."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from anthropos.runtime_settings import DEFAULT_MAX_RESPONSE_BYTES


class ModelRuleset(StrEnum):
    PHASE1_LEGACY = "phase1_legacy"
    PHASE2 = "phase2"
    PHASE2_VITA = "phase2_vita"


class ExportDetailLevel(StrEnum):
    SUMMARY = "summary"
    STANDARD = "standard"
    FULL = "full"


class MechanismSwitches(BaseModel):
    social_memory: bool = True
    individual_learning: bool = True
    knowledge_sharing: bool = True
    parental_instruction: bool = True
    kin_preference: bool = False
    cooperative_gathering: bool = True
    genetic_disposition_inheritance: bool = True


class SocialConfig(BaseModel):
    max_relationships: int = Field(default=24, ge=4, le=128)
    initial_trust: float = Field(default=0.5, ge=0.0, le=1.0)
    familiarity_gain_encounter: float = Field(default=0.05, ge=0.0, le=0.3)
    familiarity_decay_rate: float = Field(default=0.02, ge=0.0, le=0.3)
    trust_gain_success: float = Field(default=0.08, ge=0.0, le=0.3)
    trust_loss_preference: float = Field(default=0.03, ge=0.0, le=0.3)
    trust_loss_dishonesty: float = Field(default=0.12, ge=0.0, le=0.5)
    relationship_decay_ticks: int = Field(default=120, ge=10, le=2000)
    trust_decay_rate: float = Field(default=0.01, ge=0.0, le=0.2)
    kin_preference_weight: float = Field(default=0.15, ge=0.0, le=0.5)


class LearningConfig(BaseModel):
    min_proficiency: float = Field(default=0.05, ge=0.0, le=1.0)
    max_proficiency: float = Field(default=0.95, ge=0.1, le=1.0)
    learning_rate: float = Field(default=0.04, ge=0.0, le=0.2)
    skill_decay_per_tick: float = Field(default=0.0, ge=0.0, le=0.01)
    gather_productivity_scale: float = Field(default=0.35, ge=0.0, le=1.0)
    navigation_cost_scale: float = Field(default=0.25, ge=0.0, le=1.0)


class KnowledgeConfig(BaseModel):
    memory_capacity: int = Field(default=16, ge=4, le=64)
    staleness_ticks: int = Field(default=80, ge=10, le=500)
    confidence_decay_per_tick: float = Field(default=0.002, ge=0.0, le=0.05)
    min_usable_confidence: float = Field(default=0.2, ge=0.0, le=1.0)
    transmission_fidelity: float = Field(default=0.85, ge=0.0, le=1.0)
    transmission_energy_cost: int = Field(default=1, ge=0, le=10)
    parental_transmit_cap: int = Field(default=3, ge=0, le=16)
    parental_familiarity_cap: int = Field(default=2, ge=0, le=16)
    parental_skill_fraction: float = Field(default=0.15, ge=0.0, le=0.5)


class CooperationConfig(BaseModel):
    enabled: bool = True
    radius: int = Field(default=1, ge=1, le=3)
    min_participants: int = Field(default=2, ge=2, le=4)
    max_participants: int = Field(default=2, ge=2, le=4)
    energy_cost_per_agent: int = Field(default=2, ge=0, le=20)
    base_yield_bonus: float = Field(default=0.25, ge=0.0, le=1.0)
    split_rule: str = Field(default="equal", description="equal split of yield")


class ExportConfig(BaseModel):
    detail_level: ExportDetailLevel = ExportDetailLevel.STANDARD
    include_events: bool = True
    include_decision_traces: bool = False
    include_snapshots: bool = True
    max_snapshots: int = Field(default=200, ge=0, le=2000)
    separate_static_world: bool = True
    max_response_bytes: int = Field(
        default=DEFAULT_MAX_RESPONSE_BYTES, ge=50_000, le=50_000_000
    )


class CommunityConfig(BaseModel):
    enabled: bool = True
    edge_threshold: float = Field(default=1.5, ge=0.5, le=10.0)
    lookback_ticks: int = Field(default=40, ge=5, le=500)
    sample_interval: int = Field(default=5, ge=1, le=100)


def mechanisms_for_ruleset(ruleset: ModelRuleset) -> MechanismSwitches:
    if ruleset == ModelRuleset.PHASE1_LEGACY:
        return MechanismSwitches(
            social_memory=False,
            individual_learning=False,
            knowledge_sharing=False,
            parental_instruction=False,
            kin_preference=False,
            cooperative_gathering=False,
            genetic_disposition_inheritance=True,
        )
    return MechanismSwitches()