# Phase II (SOCIETAS)

## Model version

- Schema `2.0.0` introduces optional social, learning, knowledge, cooperation and observational community analytics.
- `model_ruleset: phase1_legacy` disables Phase II mechanisms for comparison (hardening still applies).
- Identical seeds do not guarantee identical trajectories when mechanisms differ after initialization.

## Relationships

Directional sparse relationships per agent. Trust and familiarity update on encounters:

- Success (share/exchange/coop): `trust += trust_gain_success`, familiarity gain.
- Failed exchange (partner declined): `trust -= trust_loss_preference` (not dishonesty).
- Decay toward 0.5 trust when idle beyond `relationship_decay_ticks`.

## Learning

Proficiency in food gather, fuel gather, navigation ∈ [min, max]. Learning rate scales as `(1 - skill/max)` (diminishing returns). Gathering multiplier: `1 + skill * gather_productivity_scale`.

## Knowledge

Observations store resource type, location, estimated abundance, confidence, and source (`observed` | `received`). Staleness and capacity bounds apply. Transmission costs energy; parental instruction transfers capped entries at birth.

## Cooperation

Voluntary `coop_gather` among adjacent agents. Yield split equally from existing cell inventory. `base_yield_bonus` is an explicit rule parameter when enabled.

## Communities

Union-find on interaction edges (share, exchange, knowledge, coop) over a lookback window. Analytical IDs only — agents do not perceive communities.