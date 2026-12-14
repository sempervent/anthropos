# Experiments

```bash
uv run anthropos run --scenario baseline --seed 42 --ticks 500 --output experiments/baseline-42
uv run anthropos batch --scenario scarcity --seeds 1:10 --ticks 500 --output experiments/scarcity
```

Seeds: single integer, comma list, or inclusive `start:end`.

Exports separate deterministic payload from nondeterministic metadata (host, export time).