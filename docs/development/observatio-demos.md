# OBSERVATIO demonstration runs

Commands generate replay-capable exports locally. Do not commit large JSON outputs.

## 1. Legacy founder extinction

```bash
uv run anthropos run --scenario baseline --seed 42 --ticks 120 --output experiments/demo-legacy-42
```

## 2. Normalized multigenerational reference

Use the observatory **Load normalized multigen reference** control, or:

```bash
uv run python scripts/stabilitas_validation.py
```

Historical validation summaries (no replay snapshots): `experiments/stabilitas-validation/summary.json`.

## 3. Social / lineage fixture (deterministic test world)

```bash
uv run pytest tests/test_multigenerational.py -q
```

## 4. Seed 110 extinction (normalized reference)

```bash
uv run python -c "
from scripts.stabilitas_validation import frozen_candidate
from anthropos.experiments.runner import run_experiment
cfg = frozen_candidate()
cfg.run.seed = 110
cfg.run.ticks = 2000
print(run_experiment(cfg)['deterministic']['termination'])
"
```

## 5. Large visual exploration (seed 102 replay)

```bash
uv run anthropos run --scenario multigenerational_reference --seed 102 --ticks 2000 \
  --output experiments/demo-norm-102
```

For detailed decision traces, set `run.decision_trace_agents` in a custom config export (FULL detail recommended).

## Reference observations (frozen validation seeds 101–110)

Committed summary only: `experiments/stabilitas-validation/summary.json` at merge revision `c92243c`.