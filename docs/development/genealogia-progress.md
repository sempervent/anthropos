# GENEALOGIA progress

## Objective

Explore ancestry, descendants, and recorded life histories across generations without altering simulation mechanics.

## Life-history registry

HTTP standard/full exports include `deterministic.life_history` (schema `1.0`): authoritative identity, parentage, birth/death ticks, and per-individual milestones from the engine before event/replay trimming. `agent_catalog` is completed from this registry.

## Historical presence

`resolveAgentAtTick` uses the registry for death resolution when compact replay omits deceased agents between snapshots. Genealogia never falls back to future appearances.

## Verification

```bash
./scripts/verify.sh
RUN_PRODUCTION_E2E=1 ANTHROPOS_HOST_PORT=18081 ./scripts/verify-container.sh
```

Screenshots: capture multigenerational graph manually after reference run (seed 102, 2000 ticks, interval 20).