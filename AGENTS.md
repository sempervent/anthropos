# AGENTS.md

## Architecture

- `src/anthropos/simulation/`: deterministic engine (no FastAPI, no frontend).
- `src/anthropos/experiments/`: scenarios, runner, export.
- `src/anthropos/api/`: thin HTTP layer.
- `frontend/`: React observatory and replay.

## Commands

```bash
uv sync --extra dev
uv run pytest -q
uv run ruff check src tests
uv run anthropos run --scenario baseline --seed 42 --ticks 500 --output experiments/baseline-42
cd frontend && npm install && npm run dev
```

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