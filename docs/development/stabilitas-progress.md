# STABILITAS / OBSERVATIO progress

**Iteration 3 (OBSERVATIO):** Stage D — scientific observatory  
**Branch:** `stabilitas-iteration-3`  
**Baseline revision:** `c92243c2a134df6b66b0e55757b903bb54d10a93`  
**Working revision:** `5ad364ee05eb1a859acd3252f792f5d5eed279f9`  
**PR:** https://github.com/sempervent/anthropos/pull/2  
**Post-merge CI:** https://github.com/sempervent/anthropos/actions/runs/49445472811 (**success**)

## Checkpoint D1 — Playback & configuration

| Item | Status |
|------|--------|
| Temporal agent resolution (no future snapshots) | done — `frontend/src/observatory/agentAtTick.ts` |
| No auto-select final population at tick 0 | done |
| Scenario preset respect (`respectScenarioPreset`) | done |
| Normalized multigen reference shortcut | done |
| Experiment JSON import + summary-only detection | done |
| API `GET /scenarios/{id}/config` | done |
| `resolve_config` scenario + partial override merge | done |
| Local `./scripts/verify.sh` | run after commits |

## Checkpoints D2–D7 (initial)

| Perspective | Status |
|-------------|--------|
| MUNDUS — layers, follow, trails | partial (multi-layer, trails) |
| VITA — charts + by_generation funnel table | partial |
| GENEALOGIA — historical ancestry panel | partial |
| SOCIETAS — relationships + recent events | partial |
| HISTORIA — seek using snapshot frames | partial |
| Decision inspector decomposition table | partial |

## Instrumentation fixes (non-behavioral)

- Juvenile deaths: count uses `developmental_stage == juvenile` at death tick.
- Natural history: preserve `first_birth` + generation tags; snapshot seek via actual snapshot ticks.

## Frozen validation reference

`experiments/stabilitas-validation/summary.json` — seeds 101–110 @ 2000 ticks (historical; do not reinterpret as empirical realism).

## Next executable action

1. Push branch, open PR, confirm CI.
2. Expand Playwright + vitest coverage for import/lineage edge cases.
3. Add community overlay when telemetry exists; deepen GENEALOGIA DAG without duplicate nodes.

## Demo commands

`docs/development/observatio-demos.md`