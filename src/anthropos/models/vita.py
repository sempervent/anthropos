"""Phase II-B (VITA) demographic configuration and experimental presets."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class DemographyConfigVersion(StrEnum):
    """Version tag for demographic mechanism bundles (independent of schema 2.0.0)."""

    SOCIETAS_BASELINE = "societas_baseline"
    VITA_2B = "vita_2b"


class DevelopmentalStage(StrEnum):
    JUVENILE = "juvenile"
    ADULT = "adult"
    ELDER = "elder"


class MortalityModel(StrEnum):
    FIXED_MAX_AGE = "fixed_max_age"
    AGE_HAZARD = "age_hazard"


class DemographyPreset(StrEnum):
    LEGACY_DEMOGRAPHY = "legacy_demography"
    REPRODUCTIVE_DRIVE = "reproductive_drive"
    PARTNER_SEEKING = "partner_seeking"
    EXTENDED_REPRODUCTIVE_WINDOW = "extended_reproductive_window"
    PARENTAL_INVESTMENT = "parental_investment"
    HIGH_FERTILITY = "high_fertility"
    LOW_FERTILITY = "low_fertility"
    MULTIGENERATIONAL_REFERENCE = "multigenerational_reference"


class ReproductiveDriveConfig(BaseModel):
    enabled: bool = False
    """Legacy SOCIETAS utility-only reproduction when disabled."""

    max_drive: float = Field(default=1.0, ge=0.0, le=2.0)
    buildup_rate: float = Field(
        default=0.012,
        ge=0.0,
        le=0.5,
        description="Drive increase per tick while adult-eligible and resources secure.",
    )
    decay_rate: float = Field(default=0.004, ge=0.0, le=0.5)
    maturity_buildup_scale: float = Field(
        default=1.0, ge=0.0, le=3.0, description="Scales buildup after reproductive_min_age."
    )
    resource_security_food_ticks: int = Field(
        default=6, ge=1, le=50, description="Min food inventory to count as resource-secure."
    )
    resource_security_energy_fraction: float = Field(default=0.55, ge=0.1, le=1.0)
    post_reproduction_reset_fraction: float = Field(
        default=0.35,
        ge=0.0,
        le=1.0,
        description="Fraction of drive removed after successful birth.",
    )
    utility_weight: float = Field(
        default=0.55, ge=0.0, le=3.0, description="Additive utility contribution from drive."
    )
    disposition_weight: float = Field(default=0.12, ge=0.0, le=1.0)
    opportunity_utility_bonus: float = Field(
        default=0.0,
        ge=0.0,
        le=2.0,
        description="Bonus when drive is high and a mutually eligible partner is adjacent.",
    )
    opportunity_drive_threshold: float = Field(default=0.25, ge=0.0, le=1.0)


class PartnerSeekingConfig(BaseModel):
    enabled: bool = False
    perception_radius: int = Field(default=5, ge=1, le=20)
    max_pursuit_ticks: int = Field(default=18, ge=1, le=200)
    cancel_energy_fraction: float = Field(
        default=0.22, ge=0.05, le=0.8, description="Cancel pursuit below this energy fraction."
    )
    cancel_food_ticks: int = Field(default=2, ge=0, le=20)
    move_priority_boost: float = Field(
        default=0.85, ge=0.0, le=3.0, description="Utility boost for moves toward intention target."
    )
    repro_radius: int = Field(default=1, ge=1, le=3, description="Manhattan distance for mating.")


class DevelopmentConfig(BaseModel):
    juvenile_max_age: int = Field(default=19, ge=0, le=500)
    reproductive_max_age: int | None = Field(
        default=None,
        description=(
            "If set, adults older than this enter elder stage (may still reproduce if enabled)."
        ),
    )
    elders_reproduce: bool = Field(default=True)
    juveniles_gather: bool = Field(
        default=False,
        description="If false, juveniles only rest/move lightly.",
    )


class AgeHazardConfig(BaseModel):
    base_hazard: float = Field(default=0.0, ge=0.0, le=1.0)
    age_scale: float = Field(
        default=400.0,
        ge=50.0,
        le=5000.0,
        description="Hazard rises as (age/age_scale)^2 after reproductive maturity.",
    )
    hazard_cap: float = Field(default=0.35, ge=0.0, le=1.0)


class ParentalInvestmentConfig(BaseModel):
    enabled: bool = False
    birth_food_transfer: int = Field(default=0, ge=0, le=30)
    birth_fuel_transfer: int = Field(default=0, ge=0, le=20)
    birth_energy_transfer: int = Field(default=0, ge=0, le=50)
    provisioning_enabled: bool = False
    provisioning_max_per_tick: int = Field(default=1, ge=0, le=10)
    provisioning_until_age: int = Field(default=12, ge=0, le=100)
    juvenile_metabolism_discount: float = Field(default=0.0, ge=0.0, le=0.5)


class VitaDemographyConfig(BaseModel):
    version: DemographyConfigVersion = DemographyConfigVersion.SOCIETAS_BASELINE
    preset: DemographyPreset | None = None
    mortality_model: MortalityModel = MortalityModel.FIXED_MAX_AGE
    age_hazard: AgeHazardConfig = Field(default_factory=AgeHazardConfig)
    drive: ReproductiveDriveConfig = Field(default_factory=ReproductiveDriveConfig)
    partner_seeking: PartnerSeekingConfig = Field(default_factory=PartnerSeekingConfig)
    development: DevelopmentConfig = Field(default_factory=DevelopmentConfig)
    parental_investment: ParentalInvestmentConfig = Field(default_factory=ParentalInvestmentConfig)
    legacy_reproduction_candidates: bool = Field(
        default=True,
        description="When true, use Phase II candidate partner radius (share/exchange); "
        "execution still requires adjacency.",
    )
    independent_partner_acceptance: bool = Field(
        default=False,
        description="Partner must accept reproduction proposals when enabled.",
    )
    partner_accept_threshold: float = Field(default=0.28, ge=0.0, le=1.0)
    min_food_margin: int = Field(
        default=1,
        ge=0,
        le=10,
        description="Extra food beyond reproduction_food_cost required per parent.",
    )
    pipeline_diagnostics: bool = Field(default=True)
    legacy_competitor_cap: bool = Field(
        default=False,
        description="VITA experimental cap on competing utilities when reproduce is eligible.",
    )


def apply_demography_preset(
    cfg: VitaDemographyConfig, preset: DemographyPreset
) -> VitaDemographyConfig:
    """Return a copy with preset overrides (does not change unrelated simulation fields)."""
    d = cfg.model_copy(deep=True)
    d.preset = preset
    d.version = DemographyConfigVersion.VITA_2B

    if preset == DemographyPreset.LEGACY_DEMOGRAPHY:
        d.drive.enabled = False
        d.partner_seeking.enabled = False
        d.parental_investment.enabled = False
        d.legacy_reproduction_candidates = True
        d.version = DemographyConfigVersion.SOCIETAS_BASELINE
        return d

    if preset == DemographyPreset.REPRODUCTIVE_DRIVE:
        d.drive.enabled = True
        d.drive.opportunity_utility_bonus = 0.45
        d.partner_seeking.enabled = False
        d.legacy_reproduction_candidates = False
        return d

    if preset == DemographyPreset.PARTNER_SEEKING:
        d.drive.enabled = False
        d.partner_seeking.enabled = True
        d.legacy_reproduction_candidates = False
        return d

    if preset == DemographyPreset.EXTENDED_REPRODUCTIVE_WINDOW:
        d.drive.enabled = True
        d.drive.opportunity_utility_bonus = 0.5
        d.partner_seeking.enabled = True
        d.legacy_reproduction_candidates = False
        return d

    if preset == DemographyPreset.PARENTAL_INVESTMENT:
        d.drive.enabled = True
        d.partner_seeking.enabled = True
        d.parental_investment.enabled = True
        d.legacy_reproduction_candidates = False
        return d

    if preset == DemographyPreset.HIGH_FERTILITY:
        d.drive.enabled = True
        d.partner_seeking.enabled = True
        d.drive.utility_weight = 1.15
        d.drive.buildup_rate = 0.024
        d.min_food_margin = 0
        d.legacy_reproduction_candidates = False
        return d

    if preset == DemographyPreset.LOW_FERTILITY:
        d.drive.enabled = True
        d.drive.utility_weight = 0.2
        d.drive.buildup_rate = 0.005
        d.min_food_margin = 2
        d.legacy_reproduction_candidates = False
        return d

    if preset == DemographyPreset.MULTIGENERATIONAL_REFERENCE:
        d.legacy_competitor_cap = True
        d.development.juveniles_gather = True
        d.parental_investment.juvenile_metabolism_discount = 0.35
        d.drive.enabled = True
        d.partner_seeking.enabled = True
        d.parental_investment.enabled = True
        d.parental_investment.birth_food_transfer = 3
        d.parental_investment.provisioning_enabled = True
        d.drive.utility_weight = 1.25
        d.drive.buildup_rate = 0.022
        d.drive.max_drive = 1.2
        d.drive.opportunity_utility_bonus = 0.55
        d.min_food_margin = 0
        d.legacy_reproduction_candidates = False
        d.independent_partner_acceptance = True
        return d

    return d


def agent_overrides_for_preset(preset: DemographyPreset) -> dict[str, int | float]:
    """Agent/world field overrides commonly paired with a demography preset."""
    if preset == DemographyPreset.MULTIGENERATIONAL_REFERENCE:
        return {
            "initial_population": 45,
            "reproduction_min_age": 12,
            "reproduction_cooldown": 15,
            "reproduction_food_cost": 2,
            "reproduction_energy_cost": 10,
            "reproduction_energy_threshold": 45,
        }
    if preset == DemographyPreset.EXTENDED_REPRODUCTIVE_WINDOW:
        return {
            "reproduction_min_age": 15,
            "age_max": 900,
            "reproduction_cooldown": 18,
        }
    if preset == DemographyPreset.HIGH_FERTILITY:
        return {
            "reproduction_min_age": 12,
            "reproduction_cooldown": 15,
            "reproduction_food_cost": 2,
            "reproduction_energy_cost": 10,
            "reproduction_energy_threshold": 45,
        }
    if preset == DemographyPreset.LOW_FERTILITY:
        return {
            "reproduction_cooldown": 40,
            "reproduction_food_cost": 6,
            "reproduction_energy_cost": 20,
        }
    return {}