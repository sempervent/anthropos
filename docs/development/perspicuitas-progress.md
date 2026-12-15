# PERSPICUITAS progress

## Goals

- Raise default experiment response budget to 10 MB (`ANTHROPOS_MAX_RESPONSE_BYTES`).
- Restore standard replay telemetry (reproductive drive, intention, eligibility, developmental stage).
- Improve replay frame targets for long runs and observatory UX.

## Telemetry contract (standard replay)

Per observation frame, living agents include dynamic fields: position, physiology, `reproductive_drive`, `intention`, `reproductive_eligibility`, `developmental_stage`, `skills`, `offspring_count`, and `current_action`. Static lineage/dispositions remain in `agent_catalog` when compaction is enabled.

## Verification

```bash
./scripts/verify.sh
RUN_PRODUCTION_E2E=1 ./scripts/verify-container.sh
```

Production matrix script: extend `scripts/restitutio-matrix.sh` or run cases A–G manually against rebuilt compose.