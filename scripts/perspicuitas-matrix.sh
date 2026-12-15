#!/usr/bin/env bash
# Production API matrix for PERSPICUITAS (requires running container).
set -euo pipefail
BASE="${ANTHROPOS_E2E_BASE_URL:-http://127.0.0.1:8080}"

post() {
  local label=$1
  local body=$2
  local out
  out=$(mktemp)
  local code start end elapsed
  start=$(date +%s)
  code=$(curl -sS -o "$out" -w '%{http_code}' -X POST "$BASE/api/v1/experiments/run" \
    -H 'Content-Type: application/json' --data-binary "$body")
  end=$(date +%s)
  elapsed=$((end - start))
  python3 - <<PY "$label" "$code" "$out" "$elapsed"
import json,sys
label,code,path,elapsed=sys.argv[1:5]
raw=open(path,'rb').read()
print(f'==> {label} HTTP {code} wall {elapsed}s bytes {len(raw)}')
if code not in ('200','422'):
    print(raw[:400].decode('utf-8','replace'))
    sys.exit(1 if code not in ('200','422') else 0)
d=json.loads(raw)
if code=='422':
    print(' detail', d.get('detail'))
    sys.exit(0)
det=d['deterministic']
snaps=det.get('snapshots',[])
ticks=[s['tick'] for s in snaps]
gaps=[ticks[i+1]-ticks[i] for i in range(len(ticks)-1)] if len(ticks)>1 else []
m=det.get('metrics',{}).get('final',{})
agents=snaps[0]['agents'][0] if snaps and snaps[0].get('agents') else {}
drive=agents.get('reproductive_drive')
print(' term',det.get('termination'),'final',det.get('final_tick'),'frames',len(snaps),
      'ticks', (ticks[0],ticks[-1]) if ticks else None,
      'gap_med', sorted(gaps)[len(gaps)//2] if gaps else None,
      'pop',m.get('population'),'births',m.get('births'),'max_gen',m.get('max_generation'),
      'drive_sample',drive)
exec_cfg=det.get('executed_config',{}).get('run',{}).get('export',{})
print(' export', exec_cfg)
PY
}

echo "Limits: $(curl -fsS "$BASE/api/v1/limits" | python3 -c 'import json,sys; print(json.load(sys.stdin)["max_response_bytes"])')"

post A '{"scenario":"interactive_demonstration","seed":7,"ticks":120,"include_events":true,"include_snapshots":true,"config":{"decision_ruleset":"normalized","run":{"seed":7,"ticks":120,"export":{"detail_level":"standard"}}}}'
post B '{"scenario":"baseline","seed":42,"ticks":120,"include_events":true,"include_snapshots":true,"config":{"decision_ruleset":"societas_legacy","run":{"seed":42,"ticks":120,"export":{"detail_level":"standard"}}}}'
post C '{"scenario":"baseline","seed":42,"ticks":1200,"include_events":true,"include_snapshots":true,"config":{"decision_ruleset":"societas_legacy","run":{"seed":42,"ticks":1200,"export":{"detail_level":"standard"}}}}'
post D '{"scenario":"multigenerational_reference","seed":102,"ticks":2000,"include_events":true,"include_snapshots":true,"config":{"decision_ruleset":"normalized","run":{"seed":102,"ticks":2000,"snapshot_interval":20,"export":{"detail_level":"standard"}}}}'
post E '{"scenario":"baseline","seed":42,"ticks":80,"include_events":true,"include_snapshots":true,"config":{"decision_ruleset":"normalized","run":{"seed":42,"ticks":80,"export":{"detail_level":"full"},"decision_trace_agents":[1,2]}}}'
post F '{"scenario":"baseline","seed":42,"ticks":60,"include_events":true,"include_snapshots":true,"config":{"run":{"seed":42,"ticks":60,"export":{"detail_level":"summary"}}}}'
post G '{"scenario":"baseline","seed":1,"ticks":500,"include_events":true,"include_snapshots":true,"config":{"run":{"seed":1,"ticks":500,"export":{"detail_level":"standard","max_response_bytes":50000}}}}'