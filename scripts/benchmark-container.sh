#!/usr/bin/env bash
# Measure representative API workloads against a running production container.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIND="${ANTHROPOS_BIND:-127.0.0.1}"
PORT="${ANTHROPOS_HOST_PORT:-8080}"
BASE="http://${BIND}:${PORT}"

json_post() {
  local label=$1
  local body=$2
  local start end elapsed code
  start=$(python3 -c 'import time; print(time.time())')
  code=$(curl -sS -o /tmp/anthropos-bench.out -w '%{http_code}' -X POST "$BASE/api/v1/experiments/run" \
    -H 'Content-Type: application/json' \
    --data-binary "$body")
  end=$(python3 -c 'import time; print(time.time())')
  elapsed=$(python3 -c "print(round($end - $start, 3))")
  size=$(wc -c </tmp/anthropos-bench.out | tr -d ' ')
  echo "${label}: status=${code} seconds=${elapsed} response_bytes=${size}"
}

json_post small '{"scenario":"baseline","seed":9,"ticks":30,"include_events":true,"include_snapshots":true}'
json_post baseline_api_limit '{"scenario":"baseline","seed":1,"ticks":5000,"include_events":false,"include_snapshots":true}'
code=$(curl -sS -o /dev/null -w '%{http_code}' -X POST "${BASE}/api/v1/experiments/run" \
  -H 'Content-Type: application/json' \
  -d '{"scenario":"baseline","seed":1,"ticks":99999}')
echo "rejected_oversized_ticks: status=${code}"