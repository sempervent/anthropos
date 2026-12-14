# STABILITAS progress

**Iteration:** 2 — behavioral integrity and generational continuity  
**Branch:** `stabilitas-iteration-2`  
**Starting revision:** `ca25954` (engineering checkpoint from “phase III” on `main`)  
**Ending revision:** `d20c1619adf00781dc56e7ffa1aa6b50a171484e`  
**PR / remote CI:** https://github.com/sempervent/anthropos/pull/1 — workflow run https://github.com/sempervent/anthropos/actions/runs/49201403271 (**success**)

## Objectives (iteration 2)

| Objective | Status |
|-----------|--------|
| Verified engineering checkpoint + remote CI | local `./scripts/verify.sh` pass; push for CI |
| Normalized utility architecture | **complete** |
| Descendant / multigenerational diagnostics | **complete** (defects fixed + validation) |

Stages D–F and Phase III OECONOMIA are **out of scope** this iteration.

## Milestone — engineering integrity (Stage A)

| Gate | Result |
|------|--------|
| `./scripts/verify.sh` | **pass** (52 pytest, frontend, Playwright, MkDocs strict) |
| Remote CI (pre-iteration on `main`) | run `49198795370` **success** after E501 + Playwright `uv` fixes |

## Milestone — normalized utilities (Stage B)

- Full action coverage in `behavior.py` when `decision_ruleset=normalized` (move, gather, rest, share, exchange, coop, knowledge, reproduce).
- `UtilityComponents` decomposition (`decision_components.py`); optional `last_decision_components` in inspector.
- No `legacy_competitor_cap` or VITA opportunity bonus under normalized ruleset.
- Partner-seeking move boost scaled to normalized bounds; reproduce costs use marginal inventory loss.
- Inventory: `docs/decision-utilities.md`
- Audit script: `scripts/stabilitas_utility_audit.py` → `experiments/stabilitas-screening/utility_audit_seed8.json`

**Tests:** `tests/test_utility_norm.py` (reconciliation, reproduce when secure, trace independence, move bounded)

## Milestone — generational viability (Stage C)

**Root cause (generation-2 bottleneck):**

1. **Juvenile gathering off** in default development config — juveniles could not replenish food while metabolism ran (`juveniles_gather=False`).
2. **Newborn endowment** too low for clustered multigen worlds (raised in `interactions.py`).
3. **Normalized reproduce scoring** initially dominated by unscaled partner-seeking move utility and overstated flat reproduction costs (fixed in `utility_norm.py` / `behavior.py`).

**Fixes:**

- `MULTIGENERATIONAL_REFERENCE` preset: `juveniles_gather=True`, `juvenile_metabolism_discount=0.35`
- Pipeline `by_generation` funnel keys in `reproduction_pipeline.py` + `inc_generation` hooks
- Deterministic tests: `tests/test_multigenerational.py` (gen-2 birth, maturity, resource conservation)

**Experiments (summary-only, committed JSON):**

| Path | Description |
|------|-------------|
| `experiments/stabilitas-screening/summary.json` | Seeds 1, 8, 20 @ 1000 ticks — legacy / VITA / normalized |
| `experiments/stabilitas-screening/utility_audit_seed8.json` | Utility score distributions @ 120 ticks |
| `experiments/stabilitas-validation/summary.json` | Frozen candidate seeds 101–110 @ 2000 ticks |

**Frozen reference candidate:** `multigenerational_reference` + `decision_ruleset=normalized`, `legacy_competitor_cap=false`, `opportunity_utility_bonus=0`.

## Screening highlights (1000 ticks)

| Seed | VITA max gen | Normalized max gen |
|------|--------------|-------------------|
| 1 | 1 (extinction) | 3 |
| 8 | 1 (extinction) | (see summary.json) |
| 20 | 4 | 17 |

## Validation (2000 ticks, seeds 101–110)

Nine runs reached `tick_limit` with `max_generation` ≥ 10; seed **110** ended in extinction at generation 4. All non-extinct runs exceeded engineering targets for generation 2+ and 3+.

## Outstanding / limitations

- Normalized multigen candidate is **fecund** vs VITA cap-driven runs; not empirically calibrated preference measurement.
- Utility audit “selection” counts are heuristic (snapshot utilities), not full tick-wide action telemetry.
- Life-history narratives: derive from pipeline + experiment exports on demand (`scripts/stabilitas_screening.py`).

## Next executable action

1. Merge `stabilitas-iteration-2` after green CI; optionally tune normalized fecundity without re-using validation seeds 101–110.
2. Resume STABILITAS Stage D (observatory charts for `by_generation` funnel) when authorized.