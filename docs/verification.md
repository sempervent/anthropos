# Verification

## Local development

```bash
./scripts/verify.sh
```

Runs Python, frontend, Playwright (Vite dev proxy), Compose config validation, and MkDocs strict build.

## Production container

```bash
./scripts/verify-container.sh
```

Builds the production image, starts an isolated Compose project, exercises health/API/CLI/hardening checks, and tears down resources.

Optional production UI smoke (when stack is up on port 18080):

```bash
RUN_PRODUCTION_E2E=1 ./scripts/verify-container.sh
# or:
cd frontend && ANTHROPOS_E2E_BASE_URL=http://127.0.0.1:18080 npx playwright test -c playwright.production.config.ts
```

API acceptance matrix after stack is running:

```bash
./scripts/perspicuitas-matrix.sh
```

## Simulation digests

```bash
uv run python scripts/record_simulation_digests.py
```

Writes `experiments/digest-baseline/simulation_digests.json` (metrics-focused hashes, not export wrapper bytes).