#!/usr/bin/env bash
# Local quality gates synchronized with CI (fail on first error).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "==> Python: uv sync"
uv sync --locked --extra dev

echo "==> Python: ruff"
uv run ruff check src tests

echo "==> Python: mypy"
uv run mypy src/anthropos

echo "==> Python: pytest"
uv run pytest -q

echo "==> Frontend: npm ci"
cd frontend
npm ci

echo "==> Frontend: lint + typecheck + build"
npm run lint
npm run typecheck
npm run build
npm test

echo "==> Frontend: Playwright (chromium)"
npx playwright install chromium
npm run test:e2e

cd "$ROOT"
echo "==> Docker compose config"
docker compose config >/dev/null

echo "==> MkDocs (strict)"
uv run mkdocs build --strict

echo "All local quality gates passed."