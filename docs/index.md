# ANTHROPOS

ANTHROPOS is an open-source, **seeded agent-based simulation** for studying emergent social behavior from local rules — not a claim about real civilizations or sentience.

## Research question (Phase I)

What population-level patterns appear when agents follow simple survival, exchange, reproduction, and mortality rules **without** hard-coded civilization outcomes?

## What is simulated

- Individual agents with local perception and decisions.
- Resources, scheduling ticks, and events recorded for replay.
- Metrics exported as JSON for analysis and the web observatory.

## What is not established

- Normative claims about cooperation, morality, or real-world societies.
- Empirical validation against field populations.
- “Sentience” or consciousness — the model is mechanistic.

## Reproduce one run (local)

```bash
./scripts/verify.sh   # quality gates for this commit
uv run anthropos run --scenario baseline --seed 42 --ticks 500 \
  --output experiments/baseline-42
```

Inspect `experiments/baseline-42/` for configuration, termination reason, and metrics. Re-running with the same seed and ruleset should match deterministic exports (see [Verification](verification.md)).

## Read next

- [Simulation model](simulation.md) — ticks, state, and invariants.
- [Limitations](limitations.md) — caps, extinction, and uncertainty.
- [Experiments](experiments.md) — scenarios and export formats.
- [Deployment](deployment.md) — local and container paths (**Pages publishing requires owner authorization**).

## Parent site

[sempervent.github.io](https://sempervent.github.io/) · [Projects](https://sempervent.github.io/projects/)