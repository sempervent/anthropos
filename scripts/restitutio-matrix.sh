#!/usr/bin/env bash
# Production API smoke matrix for RESTITUTIO verification.
set -euo pipefail
BASE="${ANTHROPOS_E2E_BASE_URL:-http://127.0.0.1:8080}"

post() {
  local label=$1
  local body=$2
  local out=$(mktemp)
  local code
  code=$(curl -sS -o "$out" -w '%{http_code}' -X POST "$BASE/api/v1/experiments/run" \
    -H 'Content-Type: application/json' --data-binary "$body")
  python3 - <<PY "$label" "$code" "$out"
import json,sys
label,code,path=sys.argv[1:4]
raw=open(path,'rb').read()
print(f'==> {label} HTTP {code} bytes {len(raw)}')
if code!='200':
    print(raw[:300].decode('utf-8','replace'))
    sys.exit(0)
d=json.loads(raw)
det=d['deterministic']
snaps=det.get('snapshots',[])
ticks=[s['tick'] for s in snaps]
gaps=[ticks[i+1]-ticks[i] for i in range(len(ticks)-1)] if len(ticks)>1 else []
print(' term',det.get('termination'),'final',det.get('final_tick'),'frames',len(snaps),
      'ticks', (ticks[0],ticks[-1]) if ticks else None,
      'gap_med', sorted(gaps)[len(gaps)//2] if gaps else None)
PY
}

echo "Scenarios list"
curl -fsS "$BASE/api/v1/scenarios" | python3 -c "import json,sys; print(len(json.load(sys.stdin)))"

post A '{"scenario":"interactive_demonstration","seed":7,"ticks":120,"include_events":true,"include_snapshots":true,"config":{"decision_ruleset":"normalized","run":{"seed":7,"ticks":120,"export":{"detail_level":"standard"}}}}'
post B '{"scenario":"baseline","seed":42,"ticks":120,"include_events":true,"include_snapshots":true,"config":{"decision_ruleset":"societas_legacy","run":{"seed":42,"ticks":120,"export":{"detail_level":"standard"}}}}'
post C '{"scenario":"baseline","seed":42,"ticks":1200,"include_events":true,"include_snapshots":true,"config":{"decision_ruleset":"societas_legacy","run":{"seed":42,"ticks":1200,"export":{"detail_level":"standard"}}}}'
post D '{"scenario":"multigenerational_reference","seed":102,"ticks":2000,"include_events":true,"include_snapshots":true,"config":{"decision_ruleset":"normalized","run":{"seed":102,"ticks":2000,"export":{"detail_level":"standard"}}}}'
post E '{"scenario":"baseline","seed":42,"ticks":60,"include_events":true,"include_snapshots":true,"config":{"run":{"seed":42,"ticks":60,"export":{"detail_level":"summary"}}}}'
post F '{"scenario":"baseline","seed":1,"ticks":99999,"include_events":true,"include_snapshots":true}'