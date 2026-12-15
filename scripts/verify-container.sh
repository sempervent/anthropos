#!/usr/bin/env bash
# Integration verification against the production container image.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PROJECT_NAME="anthropos-munitio-${RANDOM}"
export SOURCE_REVISION="${SOURCE_REVISION:-$(git rev-parse HEAD 2>/dev/null || echo unknown)}"
export ANTHROPOS_BIND="${ANTHROPOS_BIND:-127.0.0.1}"
export ANTHROPOS_HOST_PORT="${ANTHROPOS_HOST_PORT:-18080}"
IMAGE_TAG="${IMAGE_TAG:-anthropos:munitio-verify}"

cleanup() {
  if [[ "${KEEP_STACK:-}" == "1" ]]; then
    return
  fi
  docker compose -p "$PROJECT_NAME" -f compose.yaml down -v --remove-orphans 2>/dev/null || true
}
trap cleanup EXIT

fail() {
  docker compose -p "$PROJECT_NAME" -f compose.yaml logs >"${ROOT}/container-logs.txt" 2>&1 || true
  exit 1
}

echo "==> Docker Bake print"
docker buildx bake --print >/dev/null

echo "==> Compose config"
docker compose -p "$PROJECT_NAME" -f compose.yaml config >/dev/null

echo "==> Build production image"
docker buildx bake -f docker-bake.hcl --set "*.args.SOURCE_REVISION=${SOURCE_REVISION}" --load local
docker tag anthropos:local "$IMAGE_TAG"

echo "==> Start stack (project ${PROJECT_NAME})"
docker compose -p "$PROJECT_NAME" -f compose.yaml up -d --no-build --wait || fail

echo "==> Health"
curl -fsS "http://${ANTHROPOS_BIND}:${ANTHROPOS_HOST_PORT}/health" | python3 -c "import json,sys; d=json.load(sys.stdin); assert d['status']=='ok'; assert d.get('source_revision')"

echo "==> Frontend HTML + JS bundle"
python3 - <<PY
import re
import urllib.request

base = "http://${ANTHROPOS_BIND}:${ANTHROPOS_HOST_PORT}"
html = urllib.request.urlopen(base + "/", timeout=10).read().decode("utf-8")
assert 'id="root"' in html, (html[:200],)
match = re.search(r"/assets/index-[^\" ]+\\.js", html)
assert match, html
bundle = match.group(0)
urllib.request.urlopen(base + bundle, timeout=10).read(64)
PY

echo "==> API scenarios"
curl -fsS "http://${ANTHROPOS_BIND}:${ANTHROPOS_HOST_PORT}/api/v1/scenarios" | python3 -c "import json,sys; assert len(json.load(sys.stdin))>0"

echo "==> Small experiment"
curl -fsS -X POST "http://${ANTHROPOS_BIND}:${ANTHROPOS_HOST_PORT}/api/v1/experiments/run" \
  -H 'Content-Type: application/json' \
  -d '{"scenario":"baseline","seed":9,"ticks":30,"include_events":true,"include_snapshots":true}' \
  | python3 -c "import json,sys; d=json.load(sys.stdin); assert 'deterministic' in d; assert d['deterministic'].get('executed_config')"

echo "==> Reject oversized workload"
code=$(curl -sS -o /dev/null -w '%{http_code}' -X POST "http://${ANTHROPOS_BIND}:${ANTHROPOS_HOST_PORT}/api/v1/experiments/run" \
  -H 'Content-Type: application/json' \
  -d '{"scenario":"baseline","seed":1,"ticks":99999}')
test "$code" = "422"

CID=$(docker compose -p "$PROJECT_NAME" -f compose.yaml ps -q anthropos)
echo "==> Non-root runtime"
docker exec "$CID" id -u | grep -q '^10001$'

echo "==> Read-only root"
docker inspect "$CID" --format '{{.HostConfig.ReadonlyRootfs}}' | grep -q true

echo "==> Resource and capability limits"
docker inspect "$CID" --format '{{.HostConfig.PidsLimit}}' | grep -q '^128$'
docker inspect "$CID" --format '{{.HostConfig.Memory}}' | grep -q '^2147483648$'
docker inspect "$CID" --format '{{json .HostConfig.CapDrop}}' | grep -q 'ALL'

echo "==> CLI in image"
docker exec "$CID" anthropos --help >/dev/null

if [[ "${RUN_PRODUCTION_E2E:-}" == "1" ]]; then
  echo "==> Production Playwright smoke"
  cd "$ROOT/frontend"
  npm ci
  npx playwright install chromium
  ANTHROPOS_E2E_BASE_URL="http://${ANTHROPOS_BIND}:${ANTHROPOS_HOST_PORT}" \
    npx playwright test --config=playwright.production.config.ts
  cd "$ROOT"
fi

echo "Container verification passed."