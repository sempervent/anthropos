# RESTITUTIO recovery log

**P0 regression:** HTTP 500 `experiment execution failed` on default and scenario runs.

## Root cause (verified)

1. Frontend `buildRunRequestBody` always sent `snapshot_interval: max(1, floor(ticks/100))` when respecting scenario presets, overriding scenario cadence (e.g. `interactive_demonstration` interval **2** replaced by **1** for 120 ticks).
2. Interval **1** produced ~121 full snapshots → `enforce_result_size_limit` raised `ValueError: export exceeds max_response_bytes (2000000)` inside the worker subprocess → exit code 1 → generic API 500.

## Fixes (`RESTITUTIO` commit)

- Frontend: omit `snapshot_interval` from preset requests unless user sets it explicitly.
- Worker: structured stderr JSON errors; budget enforcement deferred to HTTP envelope (`enforce_response_budget=False` in worker).
- API: `enforce_http_experiment_envelope` after `executed_config`; structured 422/500 with `request_id`.
- Export: independent food/fuel grid removal (`strip_resource_grids`); refresh replay metadata after trims.

## Rebuild for users on stale images

```bash
git pull
SOURCE_REVISION=$(git rev-parse HEAD) docker compose build --no-cache anthropos
docker compose down
SOURCE_REVISION=$(git rev-parse HEAD) docker compose up -d --wait
curl -fsS http://127.0.0.1:8080/health
```

Verify: `./scripts/restitutio-matrix.sh` with `ANTHROPOS_E2E_BASE_URL` pointing at the production bind address.

## CELERITAS (branch `celeritas`)

- Indexed spatial neighborhoods, union-find spatial clusters, living-agent index, incremental event metrics consumption.
- Summary export skips in-run replay snapshots; `anthropos batch --workers N` for parallel independent seeds.
- Benchmarks: `scripts/benchmark_simulation.py`, `experiments/celeritas-benchmark/`.

## GENEALOGIA (PR #4, merged)

- **Life-history registry** in exports; compact replay includes death-tick frames for deceased agents.
- **Observatory** historical vs full-history modes, bounded lineage graph, founder overlap semantics documented.
- **Production E2E** `genealogia.spec.ts`: end-frame playback, canvas hit-test selection, GENEALOGIA relative navigation.
- Reference envelope multigen seed 102 @ 2000 / interval 20 ≈ 9.0 MB (101 frames, 846 registry records).