# STABILITAS progress

**Current stage:** B — Utility architecture (in progress); Stage A complete locally

**Starting revision:** `6aa2cdc09f1a0e590bd7ad29eca3a2a8b0a4d212`

**Working revision:** run `git rev-parse HEAD` after local commits

## Stage checklist

| Stage | Status |
|-------|--------|
| A Engineering integrity | **complete (local)** |
| B Utility architecture | in progress |
| C Generational investigation | pending (script stub added) |
| D Observatory | pending |
| E Experiment workbench | pending |
| F Bounded campaign | pending |

## Stage A — completed (local)

| Gate | Result |
|------|--------|
| `uv run ruff check src tests` | pass |
| `uv run mypy src/anthropos` | pass |
| `uv run pytest -q` | 45 passed |
| `npm run lint` | pass |
| `npm run typecheck` | pass |
| `npm run build` | pass |
| `npm test` | pass |
| `npm run test:e2e` | pass |
| `docker compose up` + `/health` + `/api/v1/scenarios` | pass |
| `uv run mkdocs build --strict` | pass |

### CI fixes

- **Python:** wrapped 17× E501 lines (no config weakening).
- **Frontend job:** installs `uv`, `uv sync --locked --extra dev`, Playwright `--with-deps chromium`, uploads report artifact on failure.
- **Docs job:** MkDocs strict (added `mkdocs` to dev deps, updated `uv.lock`).
- **Playwright:** terrain hydration in `frontend/src/api.ts` for `world_static` exports (fixed WorldCanvas crash).
- **Unified local gates:** `./scripts/verify.sh`

**Remote CI:** not re-run from this session (no push authorized).

## Stage B — in progress

- Added `DecisionRuleset` (`societas_legacy`, `vita_experimental`, `normalized`).
- Added `simulation/utility_norm.py` (diminishing marginal inventory, bounded move/gather/rest).
- `behavior.py` uses normalized scoring when `decision_ruleset == normalized`.
- VITA competitor cap gated by `demography.legacy_competitor_cap` (multigen preset).
- Tests: `tests/test_utility_norm.py`

**Outstanding:** full utility inventory doc, trace decomposition in inspector, score distribution experiments.

## Stage C — next

```bash
uv run python scripts/stabilitas_reference.py
# -> experiments/stabilitas-reference/reference_runs.json
```

## Files substantially modified (session)

- `.github/workflows/ci.yml`, `scripts/verify.sh`, `pyproject.toml`, `uv.lock`
- `frontend/src/api.ts`, `frontend/src/App.tsx`, `frontend/src/components/WorldCanvas.tsx`
- `src/anthropos/models/decision.py`, `utility_norm.py`, `config.py`, `vita.py`, `behavior.py`
- `tests/test_utility_norm.py`, `docs/development/stabilitas-progress.md`

## Experiment outputs

- `experiments/stabilitas-reference/` (after running `scripts/stabilitas_reference.py`)

## Next executable action

1. Run `uv run python scripts/stabilitas_reference.py` and record generation-specific metrics.
2. Complete utility trace payloads for inspector (Stage B4 / D5).
3. Begin demographic observatory charts (Stage D1).