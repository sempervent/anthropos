# AGENTS.md

## Architecture

- `src/anthropos/simulation/`: deterministic engine (no FastAPI, no frontend).
- `src/anthropos/experiments/`: scenarios, runner, export.
- `src/anthropos/api/`: thin HTTP layer.
- `frontend/`: React observatory and replay.

## Commands

```bash
./scripts/verify.sh
uv run anthropos run --scenario baseline --seed 42 --ticks 500 --output experiments/baseline-42
cd frontend && npm install && npm run dev
```

`./scripts/verify.sh` runs locked Python checks, frontend lint/typecheck/build/tests/e2e, compose config validation, and MkDocs strict build.

Before declaring production or container readiness, also run `./scripts/verify-container.sh` (builds the production image and exercises health, API, hardening, and CLI checks).

## Testing expectations

Add invariant tests for determinism, conservation laws, and API validation. Do not assert normative claims about cooperation.

## Scientific integrity

- Never fabricate metrics, events, or experiment outputs.
- Distinguish modeled mechanisms from emergent observations.
- Do not hardcode civilization outcomes or present them as discoveries.
- Report population-cap and extinction as operational conditions, not ecological laws.

## Phase II

- Schema `2.0.0`; use `model_ruleset: phase1_legacy` for mechanism-off comparisons.
- Prefer `ExportDetailLevel.SUMMARY` for batch campaigns.
- Run `uv run python scripts/phase2_campaign.py` and `scripts/demographic_investigation.py`.

## Phase II-B (VITA)

- Demographic presets live in `anthropos.models.vita`; use `model_ruleset: phase2_vita` with `demography.preset`.
- Reproduction funnel metrics: `metrics.reproduction_pipeline` in experiment exports.
- Experiment plans: `uv run anthropos plan --plan experiments/plans/vita-exp-a.json`.
- Representative campaign: `uv run python scripts/vita_campaign.py`.
- See `docs/vita.md` for drive equations, legacy compatibility, and campaign methodology.

## Performance (CELERITAS)

- Benchmarks: `uv run python scripts/benchmark_simulation.py`
- Profiling: `uv run python scripts/profile_simulation.py`
- Parallel batches: `uv run anthropos batch --workers N` (independent seeds only)
- See `docs/development/celeritas.md`

## Lineage (GENEALOGIA)

- `deterministic.life_history` registry (schema `1.0`) is authoritative for identity, birth/death, and genealogy when replay frames omit deceased agents.
- Genealogia uses historical vs full-history modes; never surface future dynamic observations in historical mode.

## Observatory export (PERSPICUITAS)

- Default HTTP response budget: **10_000_000** bytes (`ANTHROPOS_MAX_RESPONSE_BYTES`, mirrored in `APIConstraints` and `ExportConfig`).
- **Standard** replay includes per-frame reproductive drive, intention, eligibility, developmental stage, and compact skills; **full** adds relationships, knowledge, and optional decision traces (`run.decision_trace_agents`, max 8).
- Preset buttons must not reset a deliberate export-detail selection.

## Phase II-C (STABILITAS)

- Progress log: `docs/development/stabilitas-progress.md`
- Local quality gates: `./scripts/verify.sh`
- Reference diagnostics: `uv run python scripts/stabilitas_reference.py`
- Decision rulesets: `decision_ruleset` in config (`societas_legacy`, `vita_experimental`, `normalized`).