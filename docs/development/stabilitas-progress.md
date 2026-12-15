# STABILITAS progress

**Iteration 3 (OBSERVATIO):** Stage D — scientific observatory  
**Iteration 3-B (MUNITIO):** pre-merge production hardening  
**Branch:** `stabilitas-iteration-3`  
**Baseline revision:** `c92243c2a134df6b66b0e55757b903bb54d10a93`  
**OBSERVATIO tip:** `fa4f191`  
**MUNITIO tip:** `b1d4b20`  
**USABILITAS:** in progress (canvas interaction + replay delivery)  
**PR:** https://github.com/sempervent/anthropos/pull/2  

## MUNITIO checkpoints

| Stage | Status |
|-------|--------|
| H1 — reproducible production image (lockfiles, multi-stage, non-root, OCI labels) | done locally |
| H2 — hardened `compose.yaml` (read-only, caps, limits, loopback) | done |
| H3 — `docker-bake.hcl` targets (local / amd64 / arm64 / release) | done |
| H4 — API limits, work budget, admission, subprocess deadline | done |
| H5 — export size + config overrides + natural history trim | done |
| H6 — security headers, production CORS off, threat model docs | done (no auth) |
| H7 — CI Trivy + CycloneDX SBOM + pip-audit + npm audit | in CI |
| H8 — `scripts/verify-container.sh` + production Playwright | passed locally (linux/arm64) |
| H9 — CI container + security jobs | **success** — https://github.com/sempervent/anthropos/actions/runs/49449759599 |
| H10 — benchmarks | partial — `experiments/munitio-benchmarks/measurements-host-arm64.json` |

### Deterministic digests (instrumentation baseline)

Recorded under `experiments/digest-baseline/simulation_digests.json` via `scripts/record_simulation_digests.py`.

### Local verification

```bash
./scripts/verify.sh
./scripts/verify-container.sh
RUN_PRODUCTION_E2E=1 ./scripts/verify-container.sh
```

### Next executable action

1. User review of PR #2 (do not merge from agent).
2. Optional: run `docker buildx bake arm64` / `amd64` release targets and record cross-arch image sizes.

## OBSERVATIO (D1–D7)

See prior table in git history; observatory perspectives and playback fixes landed in `5ad364e`.

## Frozen validation reference

`experiments/stabilitas-validation/summary.json` — seeds 101–110 @ 2000 ticks (historical only).

## Demo commands

`docs/development/observatio-demos.md`