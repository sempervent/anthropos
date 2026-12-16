# CELERITAS — simulation performance

Performance engineering iteration on the deterministic engine and export path. **Modeled behavior is unchanged** on verified workloads; optimizations target spatial queries, metrics clustering, living-agent indexing, incremental event consumption, and summary-mode snapshot elision.

## Reproducible benchmarks

```bash
uv run python scripts/benchmark_simulation.py --workloads A,B,C,D,E,F
uv run python scripts/profile_simulation.py --scenario multigenerational_reference --seed 102 --ticks 2000
```

Committed summaries live under `experiments/celeritas-benchmark/` (compact JSON, not raw profiler dumps).

### Workloads

| Key | Scenario | Seed | Ticks | Export | Snapshot interval |
|-----|----------|-----:|------:|--------|-------------------|
| A | interactive_demonstration | 7 | 120 | standard | scenario default (2) |
| B | baseline | 42 | 500 | standard | auto |
| C | multigenerational_reference | 102 | 2000 | standard | 20 |
| D | multigenerational_reference | 102 | 2000 | summary | 20 |
| E | baseline | 17 | 320 | full | auto |
| F | baseline | 88 | 1200 | summary | auto |

## Implemented optimizations (P1–P4, partial P5, P8)

1. **Indexed Manhattan neighborhoods** — `OccupancyGrid.living_ids_in_manhattan_radius` + cached offset disks; `InteractionEngine.nearby` uses the occupancy index (reference scan retained for tests).
2. **Spatial cluster components** — union-find over grid buckets (reference quadratic DFS retained as `spatial_clusters_reference`).
3. **Living-agent index** — sorted `_living_ids` maintained on birth/death (invariant tests vs agent dictionary).
4. **Incremental events** — `MetricsCollector.note_new_events` consumes `EventLog.since_seq` instead of rescanning the full retained list each tick.
5. **Summary exports** — engine skips per-tick replay snapshots when `detail_level` is `summary`; standard snapshots use `detailed_agents=False` until export requests full fields.
6. **Parallel batch** — `anthropos batch --workers N` for independent seeds (process pool, stable seed ordering in summary).

## GENEALOGIA timing reconciliation

- **~10 minute** GENEALOGIA capture workflows measure **browser + HTTP + full multigen run + screenshot steps**, not in-process engine time alone.
- In-process reference workload **C** on Apple M2 (post-optimization sample): **~101 s** wall for engine+export with budget enforcement; workload **A** **~1.2 s**.
- Historical **stabilitas** digest scripts used **120 ticks** for seed 102 (`record_simulation_digests.py`); GENEALOGIA reference uses **2000 ticks** → **846** life-history individuals (complete registry). Count semantics align; trajectory length differs.

## Parallel batch

```bash
uv run anthropos batch --scenario multigenerational_reference --seeds 101:104 --ticks 500 --workers 2 --output experiments/parallel-smoke
```

Default `--workers 1`. Increase only when host/container memory permits (each worker holds a full simulation).

## Remaining costs

Profiling still shows heavy time in **behavior evaluation**, **snapshot serialization**, and **export compaction** on long standard replay runs. Native compilation (Rust/Numba) is **not** introduced until simpler optimizations are exhausted.

## Verification

```bash
./scripts/verify.sh
RUN_PRODUCTION_E2E=1 ANTHROPOS_HOST_PORT=18085 ./scripts/verify-container.sh
```

Regression tests: `tests/test_celeritas.py` (spatial equivalence, living index, digest stability).