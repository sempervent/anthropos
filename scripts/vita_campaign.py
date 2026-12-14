#!/usr/bin/env python3
"""Representative VITA experiment campaigns (A–F subsets)."""

from __future__ import annotations

from anthropos.experiments.plan import ExperimentPlan, ExperimentVariant, run_plan
from anthropos.models.societas import ModelRuleset
from anthropos.models.vita import DemographyPreset


def main() -> None:
    seeds = list(range(42, 52))
    plan = ExperimentPlan(
        plan_id="vita-phase2b-campaign",
        base_scenario="baseline",
        seeds=seeds,
        tick_limits=[500],
        variants=[
            ExperimentVariant(
                name="exp_a_societas_legacy",
                demography_preset=DemographyPreset.LEGACY_DEMOGRAPHY,
                model_ruleset=ModelRuleset.PHASE2,
            ),
            ExperimentVariant(
                name="exp_a_drive_only",
                demography_preset=DemographyPreset.REPRODUCTIVE_DRIVE,
                model_ruleset=ModelRuleset.PHASE2_VITA,
            ),
            ExperimentVariant(
                name="exp_a_partner_seeking",
                demography_preset=DemographyPreset.PARTNER_SEEKING,
                model_ruleset=ModelRuleset.PHASE2_VITA,
            ),
            ExperimentVariant(
                name="exp_a_drive_and_seeking",
                demography_preset=DemographyPreset.EXTENDED_REPRODUCTIVE_WINDOW,
                model_ruleset=ModelRuleset.PHASE2_VITA,
            ),
            ExperimentVariant(
                name="exp_d_parental_investment",
                demography_preset=DemographyPreset.PARENTAL_INVESTMENT,
                model_ruleset=ModelRuleset.PHASE2_VITA,
            ),
            ExperimentVariant(
                name="multigenerational_reference",
                demography_preset=DemographyPreset.MULTIGENERATIONAL_REFERENCE,
                model_ruleset=ModelRuleset.PHASE2_VITA,
                config_overrides={"world.resource_abundance": 1.35},
            ),
        ],
        output_dir="experiments/vita-campaign",
    )
    summary = run_plan(plan)
    print(f"Completed {len(summary['runs'])} run records -> experiments/vita-campaign/campaign_summary.json")


if __name__ == "__main__":
    main()