# Phase II-B: VITA — Continuity of Life

## Reproductive bottleneck (SOCIETAS baseline)

Seed-42 baseline runs reproduced in `scripts/demographic_investigation.py` show **zero reproduction attempts** through tick 500: founders die from fixed `age_max` without births. Pipeline instrumentation identifies dominant suppressors:

1. **Adjacency mismatch (legacy)**: Phase II utility may add `reproduce` when a partner is within share/exchange radius (2), while `try_reproduce` requires Manhattan distance ≤ 1. Attempts fail with `not_adjacent` when reproduction is selected.
2. **Resource margins**: Parents need `reproduction_food_cost + min_food_margin` food (default margin 1), plus fuel and energy thresholds, while metabolism and gathering compete for the same inventory.
3. **Utility competition**: Long-distance `move` toward high-abundance cells can reach utilities an order of magnitude above reproduction (~1). When drive is enabled and urgency is moderate (`energy`/`food` not critical), competing non-rest actions are capped near the reproduce utility so local opportunities are not automatically dominated by travel scoring alone.
4. **Partner co-location**: Sparse adjacency of mutually eligible adults limits `partner_mutually_eligible` counts.

Legacy behavior is preserved via `DemographyPreset.LEGACY_DEMOGRAPHY` and `legacy_reproduction_candidates: true`.

## Reproductive drive

Per-agent state `reproductive_drive ∈ [0, max_drive]` updates each tick when drive is enabled:

- Buildup when adult, resource-secure (food ≥ `resource_security_food_ticks`, energy ≥ fraction of max), scaled by maturity.
- Decay when insecure or juvenile.
- Post-birth reduction: `drive *= (1 - post_reproduction_reset_fraction)`.

Utility contribution (when drive enabled):

`repro_u += reproductive_drive * utility_weight + sociability * disposition_weight`

When drive exceeds `opportunity_drive_threshold` and a mutually eligible partner is present,
`opportunity_utility_bonus` is added (documented incentive for rare co-located opportunities; not
population-level feedback).

No population-level fertility feedback is used.

## Partner seeking

Persistent `AgentIntention` (`seek_partner`) with timeout `max_pursuit_ticks`, canceled on low energy/food. Movement toward `target_xy` receives `move_priority_boost`. Targets are perceived locally within `perception_radius`; no global mate map.

## Developmental stages

Configurable juvenile / adult / elder boundaries (`DevelopmentConfig`). Juveniles may be restricted from gathering when `juveniles_gather` is false.

## Mortality

- `fixed_max_age` (default): death at `age_max`.
- `age_hazard`: seeded hazard ∝ `(age/age_scale)²` after reproductive maturity, capped by `hazard_cap`.

## Parental investment

Optional birth transfers (`birth_food_transfer`, etc.) deducted from parents; optional provisioning flags for future ticks. Disabled independently of `parental_instruction` knowledge transfer.

## Experimental presets

| Preset | Purpose |
|--------|---------|
| `legacy_demography` | Phase II SOCIETAS reproduction candidate rules |
| `reproductive_drive` | Drive only |
| `partner_seeking` | Local pursuit only |
| `extended_reproductive_window` | Drive + seeking + wider age/cooldown overrides |
| `parental_investment` | Adds bounded birth provisioning |
| `high_fertility` / `low_fertility` | Parameter extremes for sweeps |
| `multigenerational_reference` | Campaign reference; not empirical calibration |

## Experiment plans

```bash
uv run anthropos plan --plan experiments/plans/vita-exp-a.json
uv run python scripts/vita_campaign.py
```

Plans support resumption via `plan_manifest.json` (skips completed config hashes).

## Compatibility

- `model_ruleset: phase1_legacy` — Phase I mechanisms off.
- `model_ruleset: phase2` — unchanged default demography block (`societas_baseline`).
- `model_ruleset: phase2_vita` — applies selected `demography.preset`.

Exact byte-identical Phase II trajectories are **not** guaranteed when pipeline diagnostics or `ExtendedDemographics` sampling run; compare deterministic digests within documented boundaries.