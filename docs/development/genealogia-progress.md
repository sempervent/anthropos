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

Reference run (normalized multigenerational_reference, seed **102**, **2000** ticks, snapshot interval **20**, standard export): ~**9.0 MB** JSON envelope, **101** replay frames, **846** life-history records, `registry_complete: true` (within the 10 MB budget).

Production E2E: `e2e/genealogia.spec.ts` (canvas pointer selection → inspector → GENEALOGIA graph relative).

Artifact capture (optional):

```bash
mkdir -p docs/artifacts/genealogia
ANTHROPOS_E2E_BASE_URL=http://127.0.0.1:8080 \
  npx playwright test e2e/genealogia-capture.spec.ts --config=playwright.production.config.ts
```

Screenshots land under `docs/artifacts/genealogia/` (`multigen-ancestry-graph.png`, selected relative, life timeline, founder table).